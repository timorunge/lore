#!/usr/bin/env python3
"""KIT-SHADOW: no product file is its own copy of a kit hook or tool.

A product file outside the kit copy that has the name of a hook or tool the copy holds is a
shadow: it was copied once and drifts, so a kit fix never reaches it (a product's own
author-guard.sh, stale-index.sh or build-lock.sh). A shim passes: at most five code lines that
name the copy (`schwarzwald/kit/`), as `exec .../vendor/schwarzwald/kit/hooks/pre-commit "$@"`.
lint.toml `[kit] shadow_allowed` lists product paths that only share a name.

  kit-shadow.py [--repo DIR]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path, PurePosixPath

sys.dont_write_bytecode = True  # the copy in a product stays equal to its manifest
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import config  # noqa: E402

RULE = "KIT-SHADOW"
COPIES = ("vendor/schwarzwald/kit", "schwarzwald/kit")
PARTS = ("hooks/", "tools/")
SHIM_LINES = 5


def is_shim(text: str) -> bool:
    code = [x for x in text.splitlines() if x.strip() and not x.lstrip().startswith("#")]
    return len(code) <= SHIM_LINES and "schwarzwald/kit/" in text


def shadow_problems(kit_files: list[str], product: dict[str, str], allowed: list[str]) -> list[str]:
    """kit_files: the copy's paths. product: path -> text for files outside the copy."""
    names = {PurePosixPath(f).name: f for f in kit_files
             if f.startswith(PARTS) and "_test." not in f and "/red-cases/" not in f}
    return [f"{rel} shadows the kit's {names[PurePosixPath(rel).name]}: run the copy, or a shim that execs it"
            for rel, text in sorted(product.items())
            if PurePosixPath(rel).name in names and rel not in allowed and not is_shim(text)]


def self_test() -> bool:
    kit = ["hooks/author-guard.sh", "tools/land.sh", "tools/land_test.sh", "lint/run.sh"]
    shim = '#!/usr/bin/env bash\nexec "$(dirname "$0")/../vendor/schwarzwald/kit/tools/land.sh" "$@"\n'
    ok = (shadow_problems(kit, {"scripts/hooks/author-guard.sh": "echo own\n"}, [])
          and not shadow_problems(kit, {"scripts/land.sh": shim}, [])
          and not shadow_problems(kit, {"scripts/land_test.sh": "x\n", "scripts/run.sh": "x\n"}, [])
          and not shadow_problems(kit, {"scripts/land.sh": "own\n"}, ["scripts/land.sh"]))
    return config.self_check(RULE, ok, "a copied hook must fail, a shim and an allowed path pass")


def main(argv: list[str]) -> int:
    root, _ = config.take_repo(argv)
    cfg = config.load(root)
    if not self_test():
        return 2
    copy = next((c for c in COPIES if (root / c / "manifest.json").is_file()), None)
    if copy is None:
        print(f"SKIP [{RULE}] no kit copy (manifest.json) in {' or '.join(COPIES)}: nothing compared")
        return 0
    kit_files = list(json.loads((root / copy / "manifest.json").read_text(encoding="utf-8")).get("files", {}))
    product = {}
    for rel in config.tracked(root, cfg["scope"]["exclude"] + [f"{c}/*" for c in COPIES], untracked=False):
        try:
            product[rel] = (root / rel).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
    bad = shadow_problems(kit_files, product, cfg["kit"]["shadow_allowed"])
    return config.report(RULE, bad, f"{len(bad)} product files shadow a kit hook or tool",
                         f"no product file shadows the {len(kit_files)} copied files",
                         "a file that only shares a name: lint.toml [kit] shadow_allowed")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

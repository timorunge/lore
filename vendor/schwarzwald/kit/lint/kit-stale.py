#!/usr/bin/env python3
"""KIT-STALE: the product's copy of the kit is what the kit's dist/ gives today.

The copy's manifest.json is its lock: the items it added and a sha256 per file. This lint reads
the kit checkout beside the product, and names each item whose copy differs from dist/: a file
that changed, a file the kit added to the item, a file the kit dropped. A stale item is a kit fix
the product does not have yet, so a fix made once reaches every product. The kit is lint.toml
`[kit] source`, else $SCHWARZWALD_KIT, else a sibling checkout `../schwarzwald`. Without one
(CI) it prints SKIP and passes: nothing was compared. The fix is `sync.py <repo>` in the kit.

  kit-stale.py [--repo DIR]
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # the copy in a product stays equal to its manifest
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import config  # noqa: E402

RULE = "KIT-STALE"
COPIES = ("vendor/schwarzwald/kit", "schwarzwald/kit")
# sync.py writes these into every copy from its own text, not from dist/.
WRITTEN = {"README.md", "check.py"}
THEME_FILE = "tokens/theme-tokens.json"


def closure(items: list[str], catalog: dict) -> set[str]:
    seen, todo = set(), list(items)
    while todo:
        name = todo.pop()
        if name in seen or name not in catalog:
            continue
        seen.add(name)
        todo += catalog[name].get("needs", [])
    return seen


def stale_problems(lock: dict, dist: dict[str, str], catalog: dict) -> list[str]:
    """One line per stale item. dist maps a dist/ path to its sha256."""
    items = closure(lock.get("items", []), catalog)
    owner = {}
    for name in sorted(items):
        for f in catalog[name].get("files", []) + (catalog[name].get("tests", []) if name in lock.get("tests", []) else []):
            owner[f] = name
    have = lock.get("files", {})
    why: dict[str, list[str]] = {}
    for f, sha in have.items():
        if f in WRITTEN or (f == THEME_FILE and lock.get("options", {}).get("themes")):
            continue
        if f not in dist:
            why.setdefault(owner.get(f, "(no item)"), []).append(f"{f} is gone from the kit")
        elif dist[f] != sha:
            why.setdefault(owner.get(f, "(no item)"), []).append(f"{f} changed")
    for f, name in owner.items():
        if f not in have and f in dist:
            why.setdefault(name, []).append(f"{f} is new in the item")
    return [f"{name}: {len(r)} files differ ({'; '.join(sorted(r)[:3])}{'; ...' if len(r) > 3 else ''})"
            for name, r in sorted(why.items())]


def self_test() -> bool:
    cat = {"a": {"files": ["x.py"], "needs": ["b"]}, "b": {"files": ["y.py", "z.py"]}}
    lock = {"items": ["a"], "files": {"x.py": "1", "y.py": "2", "README.md": "9"}}
    fresh = {"x.py": "1", "y.py": "2"}
    ok = (not stale_problems(lock, fresh, cat)
          and stale_problems(lock, {"x.py": "0", "y.py": "2"}, cat)
          and stale_problems(lock, dict(fresh, **{"z.py": "3"}), cat)
          and stale_problems(lock, {"x.py": "1"}, cat))
    return config.self_check(RULE, ok, "a changed, a new and a dropped file must each read stale")


def kit_root(root: Path, cfg: dict) -> Path | None:
    for c in (cfg["kit"]["source"].replace("{ROOT}", str(root)), os.environ.get("SCHWARZWALD_KIT", ""),
              str(root.resolve().parent / "schwarzwald")):
        p = Path(c).expanduser() if c else None
        if p and (p / "dist/catalog.json").is_file():
            return p
    return None


def main(argv: list[str]) -> int:
    root, _ = config.take_repo(argv)
    cfg = config.load(root)
    if not self_test():
        return 2
    copy = next((root / c for c in COPIES if (root / c / "manifest.json").is_file()), None)
    if copy is None:
        print(f"SKIP [{RULE}] no kit copy (manifest.json) in {' or '.join(COPIES)}: nothing compared")
        return 0
    kit = kit_root(root, cfg)
    if kit is None:
        print(f"SKIP [{RULE}] no kit checkout ([kit] source, $SCHWARZWALD_KIT, ../schwarzwald): nothing compared")
        return 0
    lock = json.loads((copy / "manifest.json").read_text(encoding="utf-8"))
    catalog = json.loads((kit / "dist/catalog.json").read_text(encoding="utf-8"))["items"]
    dist = {p.relative_to(kit / "dist").as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (kit / "dist").rglob("*") if p.is_file()}
    bad = stale_problems(lock, dist, catalog)
    return config.report(RULE, bad, f"{len(bad)} kit items behind {kit}/dist",
                         f"{len(lock.get('files', {}))} copied files match the kit",
                         f"fix: python3 {kit}/sync.py {root} (the kit's make deploy does every product)")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

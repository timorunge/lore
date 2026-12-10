#!/usr/bin/env python3
"""Build a product's web section in the shared site frame (contract/frame.md) from its markdown.

Reads schwarzwald/config/subpage.toml of the product (or --config). Every key but name and
pages is optional:

    name = "app"                         # the brand; the folder written: target/site/<name>/
    description = "One sentence."        # <meta name=description>, and the footer line by default
    og_image = "https://example.com/app/assets/preview.png"
    theme = "kandel"                     # the default theme: kandel | elz | hochburg | schauinsland
    base = "/app/"                       # the URL path the site is served under (search hits)
    search = true                        # a search box and search/ page; off when left out
    repo = "https://github.com/owner/app"   # the bar's GitHub icon, edit links, unpublished files
    branch = "main"
    out = "target/site/app"
    contact = "app@example.com"          # the one public address; any other on its domain is drift
    owner = "Jane Doe"                   # a footer link to owner_url
    owner_url = "https://example.com/"   # links to it become root-relative; Legal falls back to it
    license = "MIT"                      # footer; license_url defaults to the repo's LICENSE, else no link
    version = "v1.2.0"                   # or version_from = "Cargo.toml" (its first version = "...")
    changelog = "https://..."            # the version link; defaults to the repo's releases, else none
    install = "brew install app"         # the landing's install line, under the pitch
    nav_group = "Docs"                   # the docs list group of a page without group
    diagrams = "docs/diagrams"           # <stem>-<n>.svg: the n-th mermaid block of <stem>.md
    bar = [["Docs", "start.html"]]       # bar links; default: Docs, then the sub pages

    [footer]
    blurb = "One line."                  # default: description
    columns = [{label = "Product", links = [["Docs", "start.html"]]}]   # up to four, before Legal

    [legal]                              # Privacy, Terms, Imprint, Support. Default: a page of
    privacy = "privacy.html"             # that title, mailto:contact for Support, else
    terms = "https://example.com/legal/terms/"   # owner_url + legal/<name>/ (support/)
    prefix = "app"                       # link text "app Privacy", for a site with several products

    [[pages]]                            # the first page is index.html, the landing; any other
                                         # out (cli.html) is written as cli/index.html, linked cli/
    source = "README.md"
    out = "index.html"
    title = "app"
    cut = "## For developers"            # publish only what stands above this heading
    # kind = "doc"                       # doc (default), plain or sub; footer = true means plain
    # group = "Start"; parent = "cli.html"   # docs list group, and nesting (three levels)

    [shots]                              # screenshots, light and dark of each
    dir = "../design/shots"              # relative to the product root
    width = 600                          # webp via cwebp, else a shrunk png via sips, else a copy
    heading = "Screens"                  # "" for no heading
    items = [["today", "Today: alt text."]]   # <dir>/<path>-{light,dark}.png; placed at <!-- shots -->
    [shots.themes]                       # a named group, placed where a page has <!-- shots:themes -->
    heading = "Comes in four themes"
    items = [["today-theme-{theme}", "Today."]]   # {theme}: one img[data-theme] per theme

    subpage.py [--config FILE] [--root DIR] [--shots DIR] [--out DIR] [--kit DIR] [--check]

The landing is the first page: its h1 and first paragraph become the pitch, a list of
"**Name**: text" right under it the facts. Pages with footer = true are plain; the rest are
doc pages with the docs list, outline, pager and menus. search/index.json and the search/
page (list kind) are written beside them, with the kit's site part (--kit, default the kit
holding this tool: site/ and fonts/) copied in and its scripts inlined under csp.txt.

Every build runs lint/site-frame.py's checks over the pages it wrote. --check builds into a
temporary folder and fails (exit 1) on drift: a frame problem on any page kind, a published doc
or shot missing, a cut heading gone, a link to a file the site neither publishes nor can send to
the repository, an anchor with no heading, a remote image, a second contact. Badge lines ("[![")
are dropped. Standard library only.
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import tomllib

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import subpage_frame as frame  # noqa: E402
from subpage_md import SHOTS_SLOT, Renderer, plain, slug  # noqa: E402

KIT = Path(__file__).resolve().parents[1]


class Drift(Exception):
    pass


def load(path: Path) -> dict:
    cfg = tomllib.loads(path.read_text())
    if not cfg.get("name"):
        raise Drift(f"{path}: missing name")
    pages = cfg.get("pages") or []
    if not pages:
        raise Drift(f"{path}: no [[pages]]")
    for p in pages:
        for k in ("source", "out", "title"):
            if not p.get(k):
                raise Drift(f"{path}: a page lacks {k!r}")
    if pages[0]["out"] != "index.html":
        raise Drift(f"{path}: the first page must write index.html")
    for p in pages[1:]:
        p["out"] = clean(p["out"])
        if p.get("parent"):
            p["parent"] = clean(p["parent"])
    if cfg.get("theme", "kandel") not in frame.THEMES:
        raise Drift(f"{path}: theme {cfg['theme']!r} is not one of {', '.join(frame.THEMES)}")
    return cfg


def clean(target: str) -> str:
    """A site-relative page as its clean URL: cli.html and cli/index.html are served as cli/."""
    if not target or re.match(r"^(https?:|mailto:|#|/)", target):
        return target
    path, sep, frag = target.partition("#")
    if path == "index.html" or not path.endswith(".html"):
        return target
    path = path[:-len("index.html")] if path.endswith("/index.html") else path[:-len(".html")] + "/"
    return path + sep + frag


def file_of(out: str) -> str:
    """The file a page URL is written to: cli/ as cli/index.html."""
    return out + "index.html" if out.endswith("/") else out


def kind_of(i: int, p: dict) -> str:
    if i == 0:
        return "landing"
    if p.get("kind"):
        return p["kind"]
    return "plain" if p.get("footer") or p["title"] in frame.LEGAL else "doc"


def up_of(out: str) -> str:
    return "../" * out.count("/")


def version(cfg: dict, root: Path) -> str:
    if cfg.get("version"):
        return cfg["version"]
    if cfg.get("version_from"):
        f = root / cfg["version_from"]
        m = re.search(r'^version\s*=\s*"([^"]+)"', f.read_text(), re.M) if f.is_file() else None
        if not m:
            raise Drift(f"version_from: no version = \"...\" in {cfg['version_from']}")
        return "v" + m.group(1).lstrip("v")
    return ""


def site_of(cfg: dict, root: Path, kit: Path) -> dict:
    """Everything the frame needs, from the config with its old keys (footer as a string)."""
    pages = cfg["pages"]
    repo, branch = cfg.get("repo"), cfg.get("branch", "main")
    docs = []
    for i, p in enumerate(pages):
        if kind_of(i, p) == "doc":
            p.setdefault("group", cfg.get("nav_group", "Docs"))
            if repo:
                p["edit"] = f"{repo}/edit/{branch}/{p['source']}"
            docs.append(p)
    # One entry per group, in the order a group first appears: pages listed Start, Reference,
    # Start show one Start list, never two.
    groups: list[tuple[str, list[dict]]] = []
    for p in docs:
        same = [g for g in groups if g[0] == p["group"]]
        if not same:
            groups.append((p["group"], []))
            same = groups[-1:]
        same[0][1].append(p)
    docs = [p for _, ps in groups for p in ps]
    subs = [(p["title"], p["out"]) for i, p in enumerate(pages) if kind_of(i, p) == "sub"]
    bar = [(n, clean(t)) for n, t in cfg["bar"]] if "bar" in cfg else ([("Docs", docs[0]["out"])] if docs else []) + subs
    foot = cfg["footer"] if isinstance(cfg.get("footer"), dict) else {}
    blurb = foot.get("blurb") or cfg.get("description") or cfg["name"]
    if isinstance(cfg.get("footer"), str):
        blurb += " " + cfg["footer"]
    titles = {p["title"]: p["out"] for p in pages}
    legal_cfg = cfg.get("legal") or {}
    legal = {}
    for n in frame.LEGAL:
        target = legal_cfg.get(n.lower()) or titles.get(n)
        if not target and n == "Support" and cfg.get("contact"):
            target = f"mailto:{cfg['contact']}"
        if not target and cfg.get("owner_url"):
            target = cfg["owner_url"].rstrip("/") + ("/support/" if n == "Support" else f"/legal/{n.lower()}/")
        if not target and n == "Terms":
            continue
        if not target:
            raise Drift(f"[legal] {n.lower()}: no link (set it, or owner_url)")
        legal[n] = clean(target)
    if "columns" in foot:
        columns = [(c["label"], [(n, clean(t)) for n, t in c.get("links", [])]) for c in foot["columns"]]
    else:
        product = list(bar) + [(p["title"], p["out"]) for p in pages[1:]
                               if p.get("footer") and p["title"] not in frame.LEGAL]
        if repo:
            product.append(("GitHub", repo))
        columns = [("Product", product)] if product else []
        more = ([(cfg["contact"], f"mailto:{cfg['contact']}")] if cfg.get("contact") else []) + \
               ([(cfg["owner"], cfg["owner_url"])] if cfg.get("owner") and cfg.get("owner_url") else [])
        if more:
            columns.append(("Contact", more))
    if len(columns) > 4:
        raise Drift("[footer] columns: up to four before Legal")
    # No licence or changelog to point at: the frame leaves that link out, never a stand-in.
    lic_url = cfg.get("license_url") or (f"{repo}/blob/{branch}/LICENSE" if repo else "")
    ver = version(cfg, root)
    changelog = cfg.get("changelog") or (f"{repo}/releases" if repo else "")
    site_dir = kit / "site"
    if not (site_dir / "outline.js").is_file() or not list((site_dir / "tokens").glob("*.css")):
        raise Drift(f"{site_dir}: no built site part with tokens (sync.py add site-frame, or --kit)")
    if not (kit / "fonts" / "fonts.css").is_file():
        raise Drift(f"{kit / 'fonts'}: no fonts.css (sync.py add fonts-css)")
    lint = load_lint(kit)
    shas, policy = lint.expected(site_dir)
    meta_policy = "; ".join(d for d in policy.split("; ") if not d.startswith("frame-ancestors"))
    return {
        "name": cfg["name"], "theme": cfg.get("theme", "kandel"), "repo": repo,
        "description": cfg.get("description"), "og_image": cfg.get("og_image"),
        "base": cfg.get("base", f"/{cfg['name']}/"),
        "bar": bar, "docs": docs, "doc_outs": [p["out"] for p in docs], "groups": groups,
        "search": bool(cfg.get("search", False)),
        "blurb": blurb, "columns": columns, "legal": legal,
        "license": (cfg.get("license", "License"), lic_url) if lic_url else None,
        "version": (f"{ver}, changelog" if ver else "Changelog", changelog) if changelog else None,
        "legal_prefix": legal_cfg.get("prefix", ""),
        "csp": meta_policy, "extra_css": ["x.css"] if cfg.get("x_css") else [],
        "theme_js": (site_dir / "theme.js").read_text(), "outline_js": (site_dir / "outline.js").read_text(),
        "lint": lint, "kit": kit, "shas": shas,
    }


def load_lint(kit: Path):
    path = kit / "lint" / "site-frame.py"
    if not path.is_file():
        raise Drift(f"{path}: missing (sync.py add lint)")
    spec = importlib.util.spec_from_file_location("site_frame", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def source(root, page):
    path = root / page["source"]
    if not path.is_file():
        raise Drift(f"{page['source']}: published doc is missing")
    md = path.read_text()
    cut = page.get("cut")
    if cut:
        if cut not in md:
            raise Drift(f"{page['source']}: the cut heading {cut!r} is gone")
        md = md.split(cut)[0]
    return md


def resolve(root, src, target):
    rel = ((root / src).parent / target).resolve()
    try:
        return str(rel.relative_to(root.resolve())), rel
    except ValueError:
        return None, rel


def linker(cfg, root, src, errors, up):
    published = {p["source"]: p["out"] for p in cfg["pages"]}
    repo = cfg.get("repo")

    def link(target):
        # A link to the site this section lives on (owner_url) stays on it: root-relative, so a
        # local preview and the live site both keep the reader on the same host.
        own = cfg.get("owner_url", "").rstrip("/")
        if own and (target == own or target.startswith(own + "/")):
            return target[len(own):] or "/"
        if re.match(r"^(https?:|mailto:)", target):
            return target
        path, _, anchor = target.partition("#")
        if not path:
            return target
        key, rel = resolve(root, src, path)
        tail = f"#{anchor}" if anchor else ""
        if key in published:
            if not rel.is_file():
                errors.append(f"{src}: link {target!r} points at a missing file")
            return up + published[key] + tail
        if key is None or not rel.exists():
            errors.append(f"{src}: link {target!r} points at a missing file")
            return target
        if not repo:
            errors.append(f"{src}: link {target!r} points at a page the site does not publish")
            return target
        kind = "tree" if rel.is_dir() else "blob"
        return f"{repo}/{kind}/{cfg.get('branch', 'main')}/{key}{tail}"

    return link


def image_size(b: bytes):
    """(width, height) from a png, gif, jpeg, webp or svg header, or None."""
    if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24:
        return int.from_bytes(b[16:20], "big"), int.from_bytes(b[20:24], "big")
    if b[:6] in (b"GIF87a", b"GIF89a") and len(b) >= 10:
        return int.from_bytes(b[6:8], "little"), int.from_bytes(b[8:10], "little")
    if b[:4] == b"RIFF" and b[8:12] == b"WEBP" and len(b) >= 30:
        kind = b[12:16]
        if kind == b"VP8X":
            return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
        if kind == b"VP8 ":
            return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF
        if kind == b"VP8L":
            v = int.from_bytes(b[21:25], "little")
            return (v & 0x3FFF) + 1, ((v >> 14) & 0x3FFF) + 1
    if b[:2] == b"\xff\xd8":
        i = 2
        while i + 9 < len(b) and b[i] == 0xFF:
            marker, length = b[i + 1], int.from_bytes(b[i + 2:i + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")
            i += 2 + length
    m = re.search(rb"<svg\b[^>]*>", b[:4096])
    if m:
        vb = re.search(rb'viewBox="[\d.\-]+[ ,]+[\d.\-]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', m.group(0))
        w, h = re.search(rb'\bwidth="([\d.]+)', m.group(0)), re.search(rb'\bheight="([\d.]+)', m.group(0))
        if w and h:
            return round(float(w.group(1))), round(float(h.group(1)))
        if vb:
            return round(float(vb.group(1))), round(float(vb.group(2)))
    return None


def imager(root, src, errors, assets, up):
    def image(target):
        if re.match(r"^https?:", target):
            errors.append(f"{src}: image {target!r} is remote (the page makes no third-party requests)")
            return target, 0, 0
        key, rel = resolve(root, src, target)
        if key is None or not rel.is_file():
            errors.append(f"{src}: image {target!r} is missing")
            return target, 0, 0
        size = image_size(rel.read_bytes())
        if not size:
            errors.append(f"{src}: image {target!r} has no readable size (png, gif, jpeg, webp)")
            size = (0, 0)
        assets[rel.name] = rel
        return (up + "assets/" + rel.name, *size)

    return image


def diagrammer(cfg, root, src, assets, up):
    """The n-th mermaid block of <stem>.md as <diagrams>/<stem>-<n>.svg, if it exists."""

    def diagram(n):
        if not cfg.get("diagrams"):
            return None
        f = root / cfg["diagrams"] / f"{Path(src).stem}-{n}.svg"
        size = image_size(f.read_bytes()) if f.is_file() else None
        if not size:
            return None
        assets[f.name] = f
        return (up + "assets/" + f.name, *size)

    return diagram


def titler(cfg):
    """A link whose text is the bare file name (PRIVACY.md) reads as that page's title."""

    def link_text(text, target):
        name = target.partition("#")[0].rsplit("/", 1)[-1]
        for p in cfg["pages"]:
            if name and text == name == p["source"].rsplit("/", 1)[-1]:
                return p["title"]
        return text

    return link_text


def shot_groups(cfg) -> dict[str, dict]:
    """{"": the default group, name: each [shots.<name>]}, each with heading and items."""
    s = cfg.get("shots") or {}
    out = {"": {"heading": s.get("heading", "Screens"), "items": s.get("items") or []}}
    for k, v in s.items():
        if isinstance(v, dict):
            out[k] = {"heading": v.get("heading", ""), "items": v.get("items") or []}
    return out


def shot_files(cfg) -> list[str]:
    """Every shot base name, with {theme} expanded."""
    names = []
    for g in shot_groups(cfg).values():
        for name, _alt in g["items"]:
            names += [name.replace("{theme}", t) for t in frame.THEMES] if "{theme}" in name else [name]
    return names


def shot_ext():
    return "webp" if shutil.which("cwebp") else "png"


def shots_html(cfg, group: dict, up: str) -> str:
    s = cfg.get("shots") or {}
    width = int(s.get("width", 600))
    ext, height = shot_ext(), int(s.get("height", width * 2622 // 1206))
    figs = []
    for name, alt in group["items"]:
        a = html.escape(alt)
        themed = [(name.replace("{theme}", t), f' data-theme="{t}"') for t in frame.THEMES] if "{theme}" in name else [(name, "")]
        alts = {n: html.escape(f"{alt}, {dt[13:-1]} theme") if dt else a for n, dt in themed}
        imgs = "".join(
            f'<picture><source srcset="{up}shots/{n.replace("/", "-")}-dark.{ext}" media="(prefers-color-scheme: dark)">'
            f'<img src="{up}shots/{n.replace("/", "-")}-light.{ext}" alt="{alts[n]}"{dt} width="{width}" height="{height}" '
            'loading="lazy" decoding="async"></picture>'
            for n, dt in themed)
        figs.append(f'<figure>{imgs}<figcaption aria-hidden="true">{a}</figcaption></figure>')
    if not figs:
        return ""
    # A portrait shot (a phone screen) shows at phone size, several side by side; a landscape one
    # (a desktop window) takes the column.
    tall = " tall" if height > width else ""
    heading = group["heading"]
    head = f'<h2 id="{slug(heading)}">{html.escape(heading)}</h2>\n' if heading else ""
    label = html.escape(heading or "Screenshots")
    return head + f'<div class="shots{tall}" tabindex="0" role="region" aria-label="{label}">' + "".join(figs) + "</div>"


def landing(body: str, cfg: dict) -> str:
    """The README's top as the landing helpers: the h1 and first paragraph as the pitch (with the
    install line), a "**Name**: text" list right under it as the facts."""
    m = re.match(r'\s*(<h1 [^>]*>.*?</h1>)\n(?:(<p>.*?</p>)\n)?', body, re.S)
    if not m:
        return body
    lead = m.group(2).replace("<p>", '<p class="lead">', 1) if m.group(2) else ""
    inst = ""
    if cfg.get("install"):
        inst = f'<div class="inst"><pre><i>$ </i><b>{html.escape(cfg["install"])}</b></pre></div>'
    rest = body[m.end():]
    f = re.match(r"<ul>((?:<li><strong>.*?</strong>:? .*?</li>)+)</ul>\n?", rest)
    facts = ""
    if f:
        items = re.sub(r"<li><strong>(.*?)</strong>:? ", r"<li><strong>\1</strong>", f.group(1))
        facts, rest = f'<div class="facts"><ul>{items}</ul></div>\n', rest[f.end():]
    return f'<section class="pitch">{m.group(1)}{lead}{inst}</section>\n{facts}{rest}'


def place_shots(body: str, cfg: dict, up: str, index: bool, errors: list[str], src: str) -> str:
    groups = shot_groups(cfg)
    placed = re.findall(re.escape(SHOTS_SLOT) + r":([\w-]*)", body)
    for name in placed:
        if name not in groups:
            errors.append(f"{src}: <!-- shots:{name} --> names no [shots.{name}]")
            continue
        body = re.sub(r"(?:<p>)?" + re.escape(f"{SHOTS_SLOT}:{name}") + r"(?:</p>)?",
                      lambda _m, g=groups[name]: shots_html(cfg, g, up), body, count=1)
    if index and "" not in placed and groups[""]["items"]:
        body += "\n" + shots_html(cfg, groups[""], up)
    return body


def search_page(site: dict, entries: list[dict]) -> str:
    sections = []
    by: dict[str, list[dict]] = {}
    for e in entries:
        by.setdefault(e.get("g") or "More", []).append(e)
    for g, es in by.items():
        gid = "g-" + slug(g)
        li = "".join(f'<li data-x="{html.escape(" ".join([e["t"], e["line"]] + [h[1] for h in e["h"]]))}">'
                     f'<a href="{html.escape(e["href"])}">{html.escape(e["t"])}</a>'
                     f'<span>{html.escape(e["line"])}</span></li>' for e in es)
        sections.append(f'<section aria-labelledby="{gid}"><h2 id="{gid}">{html.escape(g)}</h2><ul>{li}</ul></section>')
    body = (f'<h1>Search</h1><p class="lead">Every page of {html.escape(site["name"])}. Type in the bar to search '
            f'them.</p>\n<div class="groups">\n' + "\n".join(sections) + "\n</div>")
    return frame.page(site, {"out": "search/index.html"}, "list", f"Search · {site['name']}", body, "../")


def frame_problems(out: Path, lint, site_dir: Path) -> list[str]:
    """lint/site-frame.py's checks over every page written, as `page: problem`."""
    shas, policy = lint.expected(site_dir)
    bad = [f"site/{p}" for p in lint.css_problems(site_dir)]
    for f in sorted(out.rglob("*.html")):
        probs, _x = lint.page_problems(f.read_text(encoding="utf-8"), shas, policy)
        bad += [f"{f.relative_to(out)}: {q}" for q in probs]
    return bad


def copy_kit(kit: Path, out: Path) -> None:
    shutil.copytree(kit / "site", out / "site")
    (out / "fonts").mkdir()
    shutil.copyfile(kit / "fonts" / "fonts.css", out / "fonts" / "fonts.css")
    for d in sorted((kit / "fonts").iterdir()):
        if d.is_dir():
            shutil.copytree(d, out / "fonts" / d.name)


def build(cfg, root, shots, out, kit, convert=True):
    errors = []
    for name in shot_files(cfg):
        for mode in ("light", "dark"):
            if not (shots / f"{name}-{mode}.png").is_file():
                errors.append(f"shot {name}-{mode}.png is missing under {shots}")
    if "colors" in cfg or "tokens" in cfg:
        print("subpage: [colors] and tokens are ignored: the frame's tokens own the colours (theme =)", file=sys.stderr)
    site = site_of(cfg, root, kit)
    contact = cfg.get("contact")
    domain = contact.split("@")[1] if contact else None
    rendered, assets = {}, {}
    for i, p in enumerate(cfg["pages"]):
        try:
            md = source(root, p)
        except Drift as e:
            errors.append(str(e))
            continue
        if domain:
            for addr in sorted(set(re.findall(r"[\w.+-]+@" + re.escape(domain), md))):
                if addr != contact:
                    errors.append(f"{p['source']}: contact {addr} is not {contact}")
        up = up_of(p["out"])
        r = Renderer(linker(cfg, root, p["source"], errors, up), imager(root, p["source"], errors, assets, up),
                     titler(cfg), diagrammer(cfg, root, p["source"], assets, up))
        title, body = r.render(md)
        if not title:
            errors.append(f"{p['source']}: no top heading")
        body = place_shots(body, cfg, up, i == 0, errors, p["source"])
        rendered[p["out"]] = (title or p["title"], body, kind_of(i, p), p, up)
    for name in shot_groups(cfg):
        if name and not any(f"<!-- shots:{name} -->" in (root / p["source"]).read_text()
                            for p in cfg["pages"] if (root / p["source"]).is_file()):
            errors.append(f"[shots.{name}]: no page has <!-- shots:{name} -->")
    for dst, (_, body, _k, _p, up) in rendered.items():
        for target in re.findall(r'href="([^"]*#[^"]+)"', body):
            if re.match(r"^(https?:|mailto:)", target):
                continue
            path, _, anchor = html.unescape(target).partition("#")
            path = path[len(up):] if up and path.startswith(up) else path
            if f'id="{anchor}"' not in rendered.get(path or dst, ("", ""))[1]:
                errors.append(f"{dst}: anchor {target!r} has no heading")
    if errors:
        raise Drift("\n".join(errors))
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    copy_kit(kit, out)
    entries = []
    for dst, (title, body, kind, p, up) in rendered.items():
        if kind == "landing":
            body = landing(body, cfg)
        full = cfg.get("title", cfg["name"]) if dst == "index.html" else f"{title} · {cfg['name']}"
        (out / file_of(dst)).parent.mkdir(parents=True, exist_ok=True)
        (out / file_of(dst)).write_text(frame.page(site, p, kind, full, body, up))
        # A landing's summary is its pitch, not whatever paragraph follows it (an install line).
        first = re.search(r'<p class="lead">(.*?)</p>' if kind == "landing" else r"<p>(.*?)</p>", body, re.S)
        line = re.sub(r"\s+", " ", plain(first.group(1))).strip() if first else ""
        if kind == "landing" and cfg.get("description"):
            line = cfg["description"]
        entries.append({
            "t": title, "u": site["base"] + ("" if dst == "index.html" else dst),
            **({"g": p["group"]} if kind == "doc" else {}),
            "h": [list(h) for h in frame.outline(body)],
            "x": re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body))).strip(),
            "href": "../" + ("" if dst == "index.html" else dst), "line": line[:157] + "..." if len(line) > 160 else line,
        })
    if site["search"]:
        (out / "search").mkdir(exist_ok=True)
        index = [{k: v for k, v in e.items() if k not in ("href", "line")} for e in entries]
        (out / "search" / "index.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")))
        (out / "search" / "index.html").write_text(search_page(site, entries))
    if assets:
        (out / "assets").mkdir()
        for name, src in assets.items():
            shutil.copyfile(src, out / "assets" / name)
    write_shots(cfg, shots, out, convert)
    bad = frame_problems(out, site["lint"], out / "site")
    if bad:
        raise Drift("\n".join(f"frame: {b}" for b in bad))


def write_shots(cfg, shots: Path, out: Path, convert: bool) -> None:
    names = shot_files(cfg)
    if not names:
        return
    (out / "shots").mkdir()
    width = int((cfg.get("shots") or {}).get("width", 600))
    cwebp, sips, ext = shutil.which("cwebp"), shutil.which("sips"), shot_ext()
    for name in names:
        for mode in ("light", "dark"):
            src = shots / f"{name}-{mode}.png"
            dst = out / "shots" / f"{name.replace('/', '-')}-{mode}.{ext}"
            if not convert:
                shutil.copyfile(src, dst)
                continue
            if cwebp:
                cmd = [cwebp, "-quiet", "-q", "78", "-resize", str(width), "0", str(src), "-o", str(dst)]
            elif sips:
                cmd = [sips, "--resampleWidth", str(width), str(src), "--out", str(dst)]
            else:
                shutil.copyfile(src, dst)
                continue
            subprocess.run(cmd, check=True, capture_output=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--config", default="schwarzwald/config/subpage.toml")
    ap.add_argument("--root", default=".")
    ap.add_argument("--shots")
    ap.add_argument("--out")
    ap.add_argument("--kit", help="the kit holding site/, fonts/ and lint/ (default: the one holding this tool)")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    kit = Path(a.kit).resolve() if a.kit else KIT
    try:
        cfg = load(Path(a.config) if Path(a.config).is_absolute() else root / a.config)
        shots = Path(a.shots) if a.shots else root / (cfg.get("shots") or {}).get("dir", ".")
        if a.check:
            with tempfile.TemporaryDirectory() as t:
                build(cfg, root, shots, Path(t) / cfg["name"], kit, convert=False)
        else:
            out = Path(a.out) if a.out else root / cfg.get("out", f"target/site/{cfg['name']}")
            build(cfg, root, shots, out, kit)
    except Drift as e:
        print(f"subpage: drift\n{e}", file=sys.stderr)
        return 1
    print("subpage: ok" if a.check else f"subpage: wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

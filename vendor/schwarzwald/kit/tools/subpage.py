#!/usr/bin/env python3
"""Build a product's small web section from its own markdown docs and screenshots.

Reads schwarzwald/config/subpage.toml of the product (or --config). Every key but name and
pages is optional:

    name = "app"                         # the folder written: target/site/<name>/
    description = "One sentence."        # <meta name=description>
    og_image = "https://example.com/app/assets/preview.png"
    owner = "Jane Doe"                   # footer: "<name> by <owner>"
    owner_url = "https://example.com/"
    contact = "app@example.com"          # the one public address; any other on its domain is drift
    footer = "No cookies, no tracking."
    repo = "https://github.com/owner/app"   # nav link; unpublished repo files link here
    branch = "main"
    out = "target/site/app"

    [[pages]]                            # the first page is index.html
    source = "README.md"
    out = "index.html"
    title = "app"
    # footer = true                      # list this page in the footer, not the header
    cut = "## For developers"            # publish only what stands above this heading

    [shots]                              # screenshots, light and dark of each
    dir = "../design/shots"              # relative to the product root
    width = 600                          # webp via cwebp, else a shrunk png via sips, else a copy
    heading = "Screens"                  # "" for no heading
    # The strip goes where the index page's markdown has a line <!-- shots -->, else at the end.
    items = [["today", "Today: alt text and caption."]]   # <dir>/<path>-{light,dark}.png

    [colors.light]                       # bg raised line ink ink2 accent link, hex
    [colors.dark]
    # or: theme = "elz" with tokens = "vendor/schwarzwald/kit/tokens/theme-tokens.json"

    subpage.py [--config FILE] [--root DIR] [--shots DIR] [--out DIR] [--check]

--check builds in memory and fails (exit 1) on drift: a published doc or shot missing, a cut
heading gone, a link to a file the site neither publishes nor can send to the repository, an
anchor with no heading, a remote image, a second contact. Without --check it writes the folder.
The output is self-contained: relative links, its own CSS, no scripts, no fonts, no
third-party requests. Badge lines ("[![") are dropped. Standard library only.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import tomllib

sys.dont_write_bytecode = True
COLOR_KEYS = ("bg", "raised", "line", "ink", "ink2", "accent", "link")
TOKEN_KEYS = {
    "bg": "surfaces.bg",
    "raised": "surfaces.raised",
    "line": "surfaces.line",
    "ink": "ink.primary",
    "ink2": "ink.secondary",
    "accent": "accent",
    "link": "accent-ink",
}


class Drift(Exception):
    pass


# ---------- config ----------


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
    return cfg


def palette(cfg: dict, root: Path) -> dict:
    if "colors" in cfg:
        out = cfg["colors"]
    else:
        tokens = root / cfg.get("tokens", "vendor/schwarzwald/kit/tokens/theme-tokens.json")
        if not tokens.exists():
            raise Drift(f"{tokens}: missing. Set [colors], or add the theme-tokens item (sync.py add theme-tokens)")
        themes = json.loads(tokens.read_text())["themes"]
        t = themes[cfg.get("theme", next(iter(themes)))]
        hexof = lambda v: v["hex"] if isinstance(v, dict) else v  # noqa: E731
        out = {m: {k: hexof(t[m][v]) for k, v in TOKEN_KEYS.items()} for m in ("light", "dark")}
    for m in ("light", "dark"):
        missing = [k for k in COLOR_KEYS if k not in out.get(m, {})]
        if missing:
            raise Drift(f"colors.{m}: missing {', '.join(missing)}")
    return out


# ---------- markdown (a small, plain subset) ----------


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>", "", text).lower()).strip("-")


def inline(text, link, image, link_text):
    out = []
    for p in re.split(r"(`[^`]+`)", text):
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
            continue
        p = html.escape(p, quote=False)
        p = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", p)
        p = re.sub(r"(?<![\w*])\*(?!\s)(.+?)\*(?!\w)", r"<em>\1</em>", p)
        p = re.sub(
            r"!\[([^\]]*)\]\(([^)\s]+)\)",
            lambda m: '<img src="{}" alt="{}" width="{}" height="{}" loading="lazy">'.format(
                html.escape((im := image(m.group(2)))[0]), m.group(1), im[1], im[2]
            ),
            p,
        )
        p = re.sub(
            r"(?<!!)\[([^\]]+)\]\(([^)\s]+)\)",
            lambda m: f'<a href="{html.escape(link(m.group(2)))}">{link_text(m.group(1), m.group(2))}</a>',
            p,
        )
        out.append(p)
    return "".join(out)


LIST = r"\s*([-*]|\d+\.) "


SHOTS_MARK = "<!-- shots -->"
SHOTS_SLOT = "SUBPAGE-SHOTS-SLOT"


def render(md, link, image, link_text):
    md = re.sub(r"^" + re.escape(SHOTS_MARK) + r"$", SHOTS_SLOT, md, flags=re.M)
    md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
    lines = [ln for ln in md.split("\n") if not ln.startswith("[![")]
    il = lambda t: inline(t, link, image, link_text)  # noqa: E731
    out, i, title = [], 0, None
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            # tabindex: a block that scrolls sideways must be reachable by keyboard (axe
            # scrollable-region-focusable).
            lang = LANG_ALIAS.get(line[3:].strip().lower(), line[3:].strip().lower())
            body = highlight("\n".join(lines[i + 1 : j]), lang)
            cls = f' class="language-{html.escape(lang)}"' if lang else ""
            out.append(f'<pre tabindex="0"><code{cls}>{body}</code></pre>')
            i = j + 1
        elif m := re.match(r"(#{1,4}) (.*)", line):
            n, text = len(m.group(1)), il(m.group(2))
            if n == 1 and title is None:
                title = re.sub(r"<[^>]+>", "", text)
            out.append(f'<h{n} id="{slug(text)}">{text}</h{n}>')
            i += 1
        elif line.startswith(">"):
            quote = []
            while i < len(lines) and lines[i].startswith(">"):
                quote.append(lines[i].lstrip(">").strip())
                i += 1
            out.append(f"<blockquote><p>{il(' '.join(quote))}</p></blockquote>")
        elif re.match(LIST, line):
            tag = "ol" if re.match(r"\s*\d+\. ", line) else "ul"
            items = []
            while i < len(lines) and (re.match(LIST, lines[i]) or (items and lines[i].startswith("  "))):
                if re.match(LIST, lines[i]):
                    items.append(re.sub("^" + LIST, "", lines[i]))
                else:
                    items[-1] += " " + lines[i].strip()
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{il(t)}</li>" for t in items) + f"</{tag}>")
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"^\|[\s:|-]+\|$", lines[i].strip()):
                    cells = re.split(r"(?<!\\)\|", lines[i].strip().strip("|"))
                    rows.append([c.strip().replace("\\|", "|") for c in cells])
                i += 1
            head, *body = rows
            th = "".join(f"<th>{il(c)}</th>" for c in head)
            tb = "".join("<tr>" + "".join(f"<td>{il(c)}</td>" for c in r) + "</tr>" for r in body)
            out.append(f'<table tabindex="0"><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>')
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,4} |```|\||>|" + LIST + ")", lines[i]):
                para.append(lines[i].strip())
                i += 1
            out.append(f"<p>{il(' '.join(para))}</p>")
    return title, "\n".join(out)


# ---------- code highlighting ----------

# Server-side highlighting, so the page stays script-free. Each token becomes a span with one of
# seven classes named after the theme's code.syntax tokens: hl-comment, hl-string, hl-keyword,
# hl-entity (a command, key or function), hl-param (a flag or attribute), hl-constant (a number,
# boolean or variable) and hl-tag. A language not listed renders as plain escaped text.
LANG_ALIAS = {"sh": "shell", "bash": "shell", "zsh": "shell", "console": "shell", "yml": "yaml",
              "jsonc": "json", "py": "python", "htm": "html", "txt": "text", "plaintext": "text"}
_STR = r"(?P<string>\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*')"
HL = {
    "shell": re.compile(
        r"(?P<comment>(?:^|(?<=\s))#[^\n]*)|" + _STR + r"|(?P<constant>\$\{?\w+\}?)"
        r"|(?P<param>(?<![\w-])--?[A-Za-z][\w-]*)"
        r"|(?P<entity>(?:^|(?<=[|;&(]\s)|(?<=\$\s)|(?<=&&\s)|(?<=\|\|\s))[A-Za-z_./][\w./-]*)",
        re.M,
    ),
    "yaml": re.compile(
        r"(?P<comment>(?:^|(?<=\s))#[^\n]*)|(?P<entity>(?<![^ \t\n])[\w.-]+(?=:(?:\s|$)))|" + _STR
        + r"|(?P<constant>(?<![\w.-])(?:true|false|null|~|-?\d+(?:\.\d+)?)(?![\w.-]))",
        re.M,
    ),
    "toml": re.compile(
        r"(?P<comment>#[^\n]*)|(?P<tag>^\[\[?[^\]\n]+\]\]?)|(?P<entity>(?<![^ \t\n])[\w.-]+(?=\s*=))|" + _STR
        + r"|(?P<constant>(?<![\w.-])(?:true|false|-?\d+(?:\.\d+)?)(?![\w.-]))",
        re.M,
    ),
    "json": re.compile(
        r"(?P<entity>\"(?:[^\"\\\n]|\\.)*\"(?=\s*:))|" + _STR
        + r"|(?P<constant>(?<![\w.-])(?:true|false|null|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)(?![\w.-]))"
    ),
    "python": re.compile(
        r"(?P<comment>#[^\n]*)|" + _STR + r"|(?P<keyword>\b(?:def|class|return|import|from|as|if|elif|else"
        r"|for|while|in|not|and|or|with|try|except|finally|raise|yield|lambda|pass|None|True|False)\b)"
        r"|(?P<constant>\b\d+(?:\.\d+)?\b)"
    ),
    "html": re.compile(
        r"(?P<comment><!--[\s\S]*?-->)|(?P<tag></?[A-Za-z][\w-]*|/?>)|(?P<param>(?<=\s)[\w:-]+(?==))|" + _STR
    ),
}


def highlight(code: str, lang: str) -> str:
    rx = HL.get(lang)
    if rx is None:
        return html.escape(code)
    out, pos = [], 0
    for m in rx.finditer(code):
        if m.start() == m.end():
            continue
        out.append(html.escape(code[pos : m.start()]))
        out.append(f'<span class="hl-{m.lastgroup}">{html.escape(m.group())}</span>')
        pos = m.end()
    out.append(html.escape(code[pos:]))
    return "".join(out)



# ---------- pages ----------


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


def linker(cfg, root, src, errors):
    published = {p["source"]: p["out"] for p in cfg["pages"]}
    repo = cfg.get("repo")

    def link(target):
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
            return published[key] + tail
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
    """(width, height) from a png, gif, jpeg or webp header, or None."""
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
            marker, length = b[i + 1], int.from_bytes(b[i + 2 : i + 4], "big")
            if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
                return int.from_bytes(b[i + 7 : i + 9], "big"), int.from_bytes(b[i + 5 : i + 7], "big")
            i += 2 + length
    return None


def imager(root, src, errors, assets):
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
        return ("assets/" + rel.name, *size)

    return image


def titler(cfg):
    """A link whose text is the bare file name (PRIVACY.md) reads as that page's title."""

    def link_text(text, target):
        name = target.partition("#")[0].rsplit("/", 1)[-1]
        for p in cfg["pages"]:
            if name and text == name == p["source"].rsplit("/", 1)[-1]:
                return p["title"]
        return text

    return link_text


def shots_conf(cfg):
    s = cfg.get("shots") or {}
    return s, s.get("items") or [], int(s.get("width", 600))


def shot_ext():
    return "webp" if shutil.which("cwebp") else "png"


def shots_html(cfg):
    s, items, width = shots_conf(cfg)
    if not items:
        return ""
    ext, height = shot_ext(), int(s.get("height", width * 2622 // 1206))
    li = []
    for name, alt in items:
        base = name.replace("/", "-")
        li.append(
            "<li><figure><picture>"
            f'<source srcset="shots/{base}-dark.{ext}" media="(prefers-color-scheme: dark)">'
            f'<img src="shots/{base}-light.{ext}" alt="{html.escape(alt)}" width="{width}" height="{height}" loading="lazy" decoding="async">'
            f'</picture><figcaption aria-hidden="true">{html.escape(alt)}</figcaption></figure></li>'
        )
    heading = s.get("heading", "Screens")
    head = f'<h2 id="{slug(heading)}">{html.escape(heading)}</h2>\n' if heading else ""
    return head + '<ul class="shots">' + "".join(li) + "</ul>"


def page(cfg, colors, out, title, body):
    scheme = lambda c: ";".join(f"--{k}:{c[k]}" for k in COLOR_KEYS)  # noqa: E731
    # The header holds the product's pages; a page with footer = true (privacy, support: the
    # App Store needs their URLs, readers rarely do) and the repository link sit in the footer.
    link = lambda p: f'<a href="{p["out"]}"{" aria-current=page" if p["out"] == out else ""}>{html.escape(p["title"])}</a>'  # noqa: E731
    nav = "".join(link(p) for p in cfg["pages"] if not p.get("footer"))
    more = "".join(link(p) for p in cfg["pages"] if p.get("footer"))
    if cfg.get("repo"):
        more += f'<a href="{cfg["repo"]}">GitHub</a>'
    meta = ""
    if cfg.get("description"):
        meta += f'<meta name="description" content="{html.escape(cfg["description"])}">\n'
    if cfg.get("og_image"):
        meta += f'<meta property="og:title" content="{html.escape(title)}">\n<meta property="og:image" content="{html.escape(cfg["og_image"])}">\n'
    foot = [html.escape(cfg["name"])]
    if cfg.get("owner"):
        who = html.escape(cfg["owner"])
        foot[0] += " by " + (f'<a href="{cfg["owner_url"]}">{who}</a>' if cfg.get("owner_url") else who)
    foot[0] += "."
    if cfg.get("contact"):
        foot.append(f'<a href="mailto:{cfg["contact"]}">{cfg["contact"]}</a>.')
    if cfg.get("footer"):
        foot.append(html.escape(cfg["footer"]))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>{html.escape(title)}</title>
{meta}<link rel="stylesheet" href="site.css">
<style>:root{{{scheme(colors["light"])}}}@media (prefers-color-scheme: dark){{:root{{{scheme(colors["dark"])}}}}}</style>
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header><nav aria-label="{html.escape(cfg["name"])}">{nav}</nav></header>
<main id="main">
{body}
</main>
<footer>{f'<nav aria-label="More">{more}</nav>' if more else ""}<p>{" ".join(foot)}</p></footer>
</body>
</html>
"""


CSS = """*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 system-ui,-apple-system,sans-serif}
header,main,footer{max-width:46rem;margin:0 auto;padding:0 1.25rem}
header{border-bottom:1px solid var(--line);padding-top:1rem;padding-bottom:1rem}
nav{display:flex;gap:1.25rem;flex-wrap:wrap}
nav a{color:var(--ink2);text-decoration:none}
nav a[aria-current]{color:var(--ink);font-weight:600}
a{color:var(--link)}
a:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:2px}
.skip{position:absolute;left:-9999px}
.skip:focus{left:1rem;top:1rem;background:var(--raised);padding:.5rem}
h1{font-size:2rem;line-height:1.2;margin:2rem 0 1rem}
h2{font-size:1.25rem;margin:2rem 0 .5rem}
h3{font-size:1.05rem;margin:1.5rem 0 .5rem}
img{max-width:100%;height:auto}
code{font-size:.9em}
pre{background:var(--raised);border:1px solid var(--line);padding:1rem;overflow-x:auto}
.hl-comment{color:var(--ink2);font-style:italic}
.hl-string,.hl-tag{color:var(--accent)}
.hl-keyword,.hl-entity{color:var(--link);font-weight:600}
.hl-param,.hl-constant{color:var(--link)}
blockquote{margin:1rem 0;padding-left:1rem;border-left:3px solid var(--line);color:var(--ink2)}
table{border-collapse:collapse}
td,th{border-bottom:1px solid var(--line);padding:.25rem .75rem .25rem 0;text-align:left}
.shots{list-style:none;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(13rem,1fr));gap:1.5rem}
.shots figure{margin:0}
.shots img{width:100%;height:auto;border:1px solid var(--line);border-radius:1.25rem}
.shots figcaption{color:var(--ink2);font-size:.9rem;margin-top:.5rem}
footer{border-top:1px solid var(--line);margin-top:3rem;color:var(--ink2);font-size:.9rem}\nfooter nav{display:flex;gap:1rem;padding-top:1rem}
@media (prefers-reduced-motion:no-preference){html{scroll-behavior:smooth}}
"""


def build(cfg, root, shots, out, write):
    errors = []
    _, items, width = shots_conf(cfg)
    for name, _alt in items:
        for mode in ("light", "dark"):
            if not (shots / f"{name}-{mode}.png").is_file():
                errors.append(f"shot {name}-{mode}.png is missing under {shots}")
    colors = palette(cfg, root)
    contact = cfg.get("contact")
    domain = contact.split("@")[1] if contact else None
    rendered, assets = {}, {}
    for p in cfg["pages"]:
        try:
            md = source(root, p)
        except Drift as e:
            errors.append(str(e))
            continue
        if domain:
            for addr in sorted(set(re.findall(r"[\w.+-]+@" + re.escape(domain), md))):
                if addr != contact:
                    errors.append(f"{p['source']}: contact {addr} is not {contact}")
        title, body = render(md, linker(cfg, root, p["source"], errors), imager(root, p["source"], errors, assets), titler(cfg))
        if not title:
            errors.append(f"{p['source']}: no top heading")
        rendered[p["out"]] = (title or p["title"], body)
    for dst, (_, body) in rendered.items():
        for target in re.findall(r'href="([^"]*#[^"]+)"', body):
            if re.match(r"^(https?:|mailto:)", target):
                continue
            path, _, anchor = target.partition("#")
            if f'id="{anchor}"' not in rendered.get(path or dst, ("", ""))[1]:
                errors.append(f"{dst}: anchor {target!r} has no heading")
    if errors:
        raise Drift("\n".join(errors))
    if not write:
        return
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / "site.css").write_text(CSS)
    for dst, (title, body) in rendered.items():
        extra = shots_html(cfg) if dst == "index.html" else ""
        slot = f"<p>{SHOTS_SLOT}</p>"
        body = body.replace(slot, extra) if slot in body else body + ("\n" + extra if extra else "")
        full = cfg["name"] if dst == "index.html" else f"{title} · {cfg['name']}"
        (out / dst).write_text(page(cfg, colors, dst, full, body))
    if assets:
        (out / "assets").mkdir()
        for name, src in assets.items():
            shutil.copyfile(src, out / "assets" / name)
    if items:
        (out / "shots").mkdir()
    cwebp, sips, ext = shutil.which("cwebp"), shutil.which("sips"), shot_ext()
    for name, _alt in items:
        for mode in ("light", "dark"):
            src = shots / f"{name}-{mode}.png"
            dst = out / "shots" / f"{name.replace('/', '-')}-{mode}.{ext}"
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
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    root = Path(a.root).resolve()
    try:
        cfg = load(Path(a.config) if Path(a.config).is_absolute() else root / a.config)
        shots = Path(a.shots) if a.shots else root / (cfg.get("shots") or {}).get("dir", ".")
        out = Path(a.out) if a.out else root / cfg.get("out", f"target/site/{cfg['name']}")
        build(cfg, root, shots, out, write=not a.check)
    except Drift as e:
        print(f"subpage: drift\n{e}", file=sys.stderr)
        return 1
    print("subpage: ok" if a.check else f"subpage: wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

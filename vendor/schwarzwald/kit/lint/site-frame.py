#!/usr/bin/env python3
"""CONV-SITE-FRAME: every built page carries the shared site frame of contract/frame.md, and nothing else.

Reads the built site (`[frame] html`, a folder of .html) against the kit's site part (`[frame]
site`). A page fails on:
  1. Frame structure missing or extra: the skip link, bar, frame, main and footer (brand column,
     link columns, Legal last with Privacy, Imprint and Support, Terms optional), and per page kind (`<body data-kind>`:
     doc, list, plain, sub, landing) the docs list, menus, outline rail and pager, each where the
     contract puts it and only once.
  2. A class the contract does not list for that kind. The escape is `<section class="x-...">`
     right inside main, styled by the product's x.css; their count is held to `[frame] x_max`,
     a ratchet that only goes down.
  3. An inline style (a style attribute or element) or an inline event handler.
  4. A script that is not site/theme.js (once, in the head) or site/outline.js (once, ending the
     body), by its sha256, or a page without both. `<html data-theme>` names one of the themes.
  5. A Content-Security-Policy meta that differs from site/csp.txt.
  6. The head's stylesheets: separate links in frame order (fonts, tokens, frame.css, landing.css
     on a landing only, x.css) or one bundled stylesheet that holds frame.css (and landing.css on
     a landing) in that order.
  7. The brand's optional logo: one img.logo[alt=""] or svg.logo[aria-hidden] before the name,
     which must stay as text.
A landing page's main is the product's own: only the header, footer, policy, inline styles
and the script hash are read there, and its x- classes are not counted. A landing may also carry
inline scripts inside main that hash to `[frame] script_hashes`; the meta policy then is csp.txt
with those hashes added to script-src, and a declared hash no page uses fails.
The part's own stylesheets fail on a colour literal in frame.css or landing.css, or a var()
naming a custom property the token files (site/tokens/*.css) do not define.

An empty `[frame] html` means the product has no frame site yet: the lint says so and passes.

  site-frame.py [--repo DIR]
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True  # the copy in a product stays equal to its manifest
sys.path.insert(0, str(Path(__file__).resolve().parent / "lib"))
import config  # noqa: E402

RULE = "CONV-SITE-FRAME"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
HL = {f"hl-{r}" for r in ("keyword", "string", "constant", "entity", "tag", "param", "comment")}
FOOT = {"foot", "brandcol", "license", "version", "edit", "cols", "col", "legal"}
PICKER = {"theme", "dots", "sw", "vh"}
PROSE = {"note", "tip", "caution", "danger", "label", "code", "shot", "zoom", "diagram", "wrap"}
BASE = ({"skip", "top", "bar", "brand", "menu", "docsmenu", "navmenu", "more", "pop", "find", "gh", "on", "frame", "lead", "kicker", "logo"}
        | FOOT | PICKER | PROSE | HL)
CLASSES = {
    "doc": BASE | {"docnav", "menus", "outline", "rail", "pager", "prev", "next"},
    "landing": BASE | {"pitch", "inst", "shots", "tall", "cards", "facts"},
    "list": BASE | {"groups"},
    "plain": BASE,
    "sub": BASE,
}
# Classes that name one frame element: at most one per page.
SINGLE = {"skip", "top", "bar", "brand", "logo", "gh", "frame", "legal", "foot", "brandcol", "license", "version",
          "edit", "cols", "theme", "find", "docnav", "menus", "docsmenu", "more", "rail",
          "pager", "pitch", "inst", "groups"}
SCRIPTS = ("theme", "outline")
INLINE = {"a", "code", "em", "strong", "abbr", "kbd", "br", "span"}
SCHEMES = {"(prefers-color-scheme:dark)", "(prefers-color-scheme:light)"}
THEMES = ("kandel", "elz", "hochburg", "schauinsland")
LEGAL = ("Privacy", "Terms", "Imprint", "Support")
# Terms is optional like the licence: a quiet site before launch offers nothing to agree to.
OPTIONAL_LEGAL = {"Terms"}
STYLESHEETS = ("frame.css", "landing.css")
COMMENT = re.compile(r"/\*.*?\*/", re.S)
HEX = re.compile(r"(?<![\w&-])#(?:[0-9a-f]{8}|[0-9a-f]{6}|[0-9a-f]{4}|[0-9a-f]{3})\b", re.I)
FUNC = re.compile(r"\b(?:rgba?|hsla?|hwb|lab|lch|oklab|oklch|color)\(([^()]*)\)", re.I)
VAR = re.compile(r"var\(\s*--([\w-]+)")
RULESET = re.compile(r"([^{}@]+)\{([^{}]*)\}")
PANEL = re.compile(r"\.(?:pop|hits)\b")
WIDTH = re.compile(r"(?<![\w-])width\s*:\s*([^;]+)")
DEFINED = re.compile(r"(?:^|[;{\s])--([\w-]+)\s*:")


class Node:
    def __init__(self, tag: str, attrs: dict[str, str], parent: Node | None) -> None:
        self.tag, self.attrs, self.parent = tag, attrs, parent
        self.children: list[Node] = []
        self.text = ""

    @property
    def classes(self) -> list[str]:
        return self.attrs.get("class", "").split()

    def kids(self) -> list[Node]:
        return self.children

    def walk(self):
        yield self
        for c in self.children:
            yield from c.walk()

    def find(self, tag: str = "", cls: str = "") -> list[Node]:
        return [n for n in self.walk() if (not tag or n.tag == tag) and (not cls or cls in n.classes)]

    def is_(self, tag: str, *cls: str) -> bool:
        return self.tag == tag and all(c in self.classes for c in cls)

    def __str__(self) -> str:
        return self.tag + "".join(f".{c}" for c in self.classes)


class Tree(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=False)
        self.root = Node("#root", {}, None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        node = Node(tag, {k: v or "" for k, v in attrs}, self.cur)
        self.cur.children.append(node)
        if tag not in VOID:
            self.cur = node

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, {k: v or "" for k, v in attrs}, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n.parent is not None and n.tag != tag:
            n = n.parent
        if n.parent is not None:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.text += data


def outline_hash(body: str) -> str:
    return base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()


def with_hashes(policy: str, extra: list[str]) -> str:
    """The policy with each product script hash added to script-src. No extra, no change."""
    add = " ".join(f"'sha256-{h}'" for h in extra)
    return "; ".join(d + " " + add if d.startswith("script-src ") and extra else d for d in policy.split("; "))


def hash_problems(extra: list[str]) -> list[str]:
    """A declared hash is base64 of a sha256 and nothing else: the value lands in the policy, so a
    stray quote or semicolon would add a directive."""
    return [f"[frame] script_hashes: {h!r} is not the base64 sha256 of a script" for h in extra
            if not re.fullmatch(r"[A-Za-z0-9+/]{43}=", h)] + \
        [f"[frame] script_hashes: {h!r} is listed twice" for h in sorted(set(extra)) if extra.count(h) > 1]


def expected(site: Path) -> tuple[dict[str, str], str]:
    """({script: hash}, policy). The source part's csp.txt holds `{theme}` and `{outline}`, the
    built one the hashes."""
    shas, policy = {}, (site / "csp.txt").read_text(encoding="utf-8").strip()
    for name in SCRIPTS:
        sha = outline_hash((site / f"{name}.js").read_text(encoding="utf-8"))
        recorded = site / f"{name}.sha256"
        if recorded.exists() and recorded.read_text().strip() != sha:
            sys.exit(f"FAIL [{RULE}] {recorded} is not the hash of {name}.js beside it")
        shas[name] = sha
        policy = policy.replace("{" + name + "}", sha)
    return shas, policy


def tokens(site: Path) -> set[str]:
    files = sorted((site / "tokens").glob("*.css"))
    sets = [set(DEFINED.findall(COMMENT.sub("", f.read_text(encoding="utf-8")))) for f in files]
    return set.intersection(*sets) if sets else set()


def css_problems(site: Path) -> list[str]:
    names = tokens(site)
    out = [] if names else ["tokens/: no token file defines a custom property"]
    for name in STYLESHEETS:
        text = COMMENT.sub("", (site / name).read_text(encoding="utf-8"))
        # A rule may set a local custom property for its children (--c on a callout).
        known = names | set(DEFINED.findall(text))
        out += [f"{name}: colour literal {m.group(0)}" for m in HEX.finditer(text)]
        out += [f"{name}: colour literal {m.group(0)[:40]}" for m in FUNC.finditer(text)
                if re.search(r"\d", re.sub(r"var\([^()]*\)", "", m.group(1)))]
        out += [f"{name}: var(--{v}) is not a token" for v in sorted(set(VAR.findall(text)) - known)]
        out += panel_problems(name, text)
        if name == "frame.css":
            out += landing_width_problems(name, text)
    return out


def landing_width_problems(name: str, text: str) -> list[str]:
    """Every page starts at the bar's left edge. A text page keeps its text to 760 px by one
    rule on main (`body:not([data-kind=landing]) .frame>main`); a landing is the whole frame, so
    no `.frame` rule may cap the frame itself at 760 px (it would narrow the landing, and move
    the text of one kind off the edge of the others)."""
    flat = text.replace(" ", "")
    if not re.search(r"\.frame[^{}]*\{[^{}]*max-width", flat):
        return []  # a stub with no column at all
    if re.search(r"\.frame[^{}]*\{[^{}]*max-width:calc\(760px", flat):
        return [f"{name}: a .frame rule caps the whole frame at 760px; cap main instead"]
    if "body:not([data-kind=landing]).frame>main{max-width:760px" not in flat:
        return [f"{name}: no rule keeping a text page's main to 760px"]
    return []


def panel_problems(name: str, text: str) -> list[str]:
    """A panel (.pop, .hits) opens over the page: a fixed width runs it off a phone's edge, so a
    width is auto, a percentage or inside min(), and the base .pop rule caps it at the viewport."""
    out, capped, panels = [], False, False
    for sel, body in RULESET.findall(text):
        if not PANEL.search(sel):
            continue
        sel = " ".join(sel.split())
        panels = True
        capped |= sel == ".pop" and "max-width:calc(100vw" in body.replace(" ", "")
        out += [f"{name}: {sel} sets width:{w.strip()}, a fixed width that can overflow the viewport"
                for w in WIDTH.findall(body) if re.search(r"\d(px|rem|em)\b", w) and not w.strip().startswith("min(")]
    if name == "frame.css" and panels and not capped:
        out.append(f"{name}: no .pop rule caps the panel at max-width:calc(100vw - ...)")
    return out


def children(node: Node | None) -> list[Node]:
    return node.kids() if node else []


def one(nodes: list[Node]) -> Node | None:
    return nodes[0] if len(nodes) == 1 else None


def page_problems(html: str, sha: dict[str, str], policy: str, extra: list[str] | None = None,
                  used: set[str] | None = None, site: Path | None = None,
                  root: Path | None = None) -> tuple[list[str], int]:
    """(problems, x- sections) for one page. `extra` are the declared product script hashes, and
    `used` collects the ones a page carries. `site` and `root` let a bundled stylesheet be read."""
    extra = extra or []
    policy = with_hashes(policy, extra)
    t = Tree()
    t.feed(html)
    out: list[str] = []
    # Structured data is not run, so the policy needs no hash for it: it only has to parse.
    data = [s for s in t.root.find("script") if s.attrs.get("type", "").lower() == "application/ld+json"]
    doc = one(t.root.find("html"))
    if not doc or not doc.attrs.get("lang"):
        out.append("no <html lang>")
    if not doc or doc.attrs.get("data-theme") not in THEMES:
        out.append(f"<html data-theme> is not one of {', '.join(THEMES)}")
    # A meta policy ignores frame-ancestors (the host's header carries it), so the meta is the
    # policy without it. It must come before the head's script, or that script runs unpoliced.
    meta_policy = "; ".join(d for d in policy.split("; ") if not d.startswith("frame-ancestors"))
    metas = [m for m in t.root.find("meta") if m.attrs.get("http-equiv", "").lower() == "content-security-policy"]
    if len(metas) != 1:
        out.append(f"{len(metas)} Content-Security-Policy metas, need 1")
    elif metas[0].attrs.get("content", "").strip() != meta_policy:
        out.append("Content-Security-Policy differs from site/csp.txt (without frame-ancestors)")
    elif metas[0].parent is not None and any(
            k.tag == "script" and k not in data for k in children(metas[0].parent)[:children(metas[0].parent).index(metas[0])]):
        out.append("a script comes before the Content-Security-Policy meta")
    body = one(t.root.find("body"))
    if not body:
        return out + ["no single <body>"], 0
    kind = body.attrs.get("data-kind", "")
    if kind not in CLASSES:
        return out + [f"<body data-kind={kind!r}>, need one of {', '.join(sorted(CLASSES))}"], 0
    allowed = CLASSES[kind]
    x = 0
    # A landing's body is the product's: only the frame around it is read.
    owned = {id(n) for m in t.root.find("main") for n in m.walk()} if kind == "landing" else set()
    for n in t.root.walk():
        if "style" in n.attrs or n.tag == "style":
            out.append(f"inline style on <{n}>")
        out += [f"inline handler {a} on <{n}>" for a in n.attrs if a.startswith("on")]
        for c in n.classes if id(n) not in owned else []:
            if c.startswith("x-"):
                if n.tag == "section" and n.parent is not None and n.parent.tag == "main":
                    x += 1
                else:
                    out.append(f"x- class {c} outside a <section> right inside main")
            elif c not in allowed:
                out.append(f"class {c} is not in the {kind} frame")
    for c in sorted(SINGLE & allowed):
        if len([n for n in t.root.find(cls=c) if id(n) not in owned]) > 1:
            out.append(f"{len(t.root.find(cls=c))} elements of class {c}, need at most 1")
    for s in data:
        if "src" in s.attrs:
            out.append("a script[type=application/ld+json] with src: the data sits inline")
        try:
            json.loads(s.text)
        except ValueError as e:
            out.append(f"a script[type=application/ld+json] is not JSON: {e}")
    scripts = [s for s in t.root.find("script") if s not in data]
    for s in scripts:
        h = outline_hash(s.text)
        if "src" in s.attrs:
            out.append("a script with src: only the inline frame scripts run")
        elif h in sha.values():
            continue
        elif h not in extra:
            out.append("an inline script that is not site/theme.js, site/outline.js or a [frame] script_hashes entry")
        elif kind != "landing" or not any(a.tag == "main" for a in ancestors(s)):
            out.append("a product script outside a landing's main: only a landing carries one")
        elif used is not None:
            used.add(h)
    head = one(t.root.find("head"))
    if not head or [outline_hash(s.text) for s in head.find("script") if s not in data] != [sha["theme"]]:
        out.append("the head does not hold site/theme.js, once")
    if [outline_hash(s.text) for s in children(body) if s.tag == "script" and s not in data] != [sha["outline"]]:
        out.append("the body does not end with site/outline.js, once")
    out += stylesheet_problems(head, kind, site, root)
    shape = [str(k) for k in children(body) if k.tag != "script"]
    if shape != ["a.skip", "header.top", "div.frame"]:
        out.append(f"body holds {shape}, need a.skip, header.top, div.frame (then the script)")
    skip = one(body.find("a", "skip"))
    if skip and skip.attrs.get("href") != "#main":
        out.append("the skip link does not go to #main")
    top = one(body.find("header", "top"))
    menus: list = []
    bar = one(children(top)) if top else None
    if not bar or not bar.is_("nav", "bar") or not bar.attrs.get("aria-label"):
        out.append("header.top does not hold one nav.bar with an aria-label")
    elif not children(bar) or not children(bar)[0].is_("a", "brand"):
        out.append("nav.bar does not start with a.brand")
    else:
        out += brand_problems(children(bar)[0])
        # The bar: the brand, then an optional menu (the product name; the docs list and the bar
        # links fold into it), plain links, optional search and the icon-only source link. No
        # button. Without the menu the docs list folds into the page's div.menus instead.
        rest = children(bar)[1:]
        menus = [k for k in rest if k.is_("details", "menu", "docsmenu")]
        if menus and rest[0] is not menus[0]:
            out.append("details.menu.docsmenu comes right after a.brand")
        for d in menus[:1]:
            out += menu_problems(d, "nav", "bar menu")
        finds = [k for k in rest if k.is_("search", "find")]
        for f in finds:
            out += search_problems(f)
        for k in [k for k in rest if k not in menus[:1]]:
            if k.tag == "search" and "find" in k.classes:
                continue
            if k.is_("div", "navmenu"):
                kk = children(k)
                if len(kk) != 2 or kk[0].tag != "a" or not kk[1].is_("nav", "pop"):
                    out.append("a div.navmenu is a bar link then nav.pop")
                continue
            if k.is_("details", "menu", "more"):
                out += menu_problems(k, "nav", "overflow menu")
                continue
            if k.tag != "a":
                out.append(f"<{k}> in nav.bar: the bar holds links, the menus and search only")
            elif "gh" in k.classes and (k.text.strip() or not k.attrs.get("aria-label", "").endswith(" on GitHub")):
                out.append('a.gh is its icon alone with aria-label "NAME on GitHub"')
    frame = one(body.find("div", "frame"))
    # A bar that lists the docs (a div.navmenu) is the only docs list: no nav.docnav, no Docs menu.
    in_bar = bool(bar and [k for k in children(bar) if k.is_("div", "navmenu")])
    rows = ["main", "nav.outline.rail", "footer"] if in_bar else ["nav.docnav", "main", "nav.outline.rail", "footer"]
    rows = rows if kind == "doc" else ["main", "footer"]
    if frame and [str(k) for k in children(frame)] != rows:
        out.append(f"div.frame holds {[str(k) for k in children(frame)]}, need {rows}")
    main = one(body.find("main"))
    if not main or main.attrs.get("id") != "main" or main.attrs.get("tabindex") != "-1":
        out.append('no single <main id="main" tabindex="-1">')
    elif len(main.find("h1")) != 1:
        out.append(f"{len(main.find('h1'))} h1 in main, need 1")
    out += footer_problems(one(body.find("footer")))
    m = children(main)
    if kind == "doc":
        # div.menus: the On this page menu, after a Docs menu when the bar has no menu of its own.
        kids = children(m[0]) if m and m[0].is_("div", "menus") else []
        docs = [k for k in kids if k.is_("details", "menu") and "data-docs" in k.attrs]
        outl = [k for k in kids if k.is_("details", "menu") and "data-outline" in k.attrs]
        if len(outl) != 1 or len(docs) > 1 or len(kids) != len(docs) + 1 or kids[-1] is not outl[0]:
            out.append("main does not start with div.menus holding [details.menu[data-docs]] then one details.menu[data-outline]")
        else:
            out += menu_problems(outl[0], "div", "On this page menu")
            for d in docs:
                out += menu_problems(d, "nav", "Docs menu")
        if docs and in_bar:
            out.append("the bar lists the docs: drop details.menu[data-docs], the list shows once")
        if not docs and not menus and not in_bar:
            out.append("a doc page with no bar menu needs details.menu[data-docs] in div.menus: the docs list on a narrow screen")
        if not m or not m[-1].is_("nav", "pager"):
            out.append("main does not end with nav.pager")
        rail = frame.find("nav", "rail") if frame else []
        if rail and "data-outline" not in rail[0].attrs:
            out.append("nav.outline.rail has no data-outline")
        h2s = {h.attrs.get("id") for h in (main.find("h2") if main else [])}
        for a in [a for n in t.root.walk() if "data-outline" in n.attrs for a in n.find("a")]:
            if a.attrs.get("href", "")[1:] not in h2s:
                out.append(f"outline link {a.attrs.get('href')} is not an h2 of the page")
        docnav = frame.find("nav", "docnav") if frame else []
        # A page outside the list (a generated per-command page) marks its parent entry.
        marked = [a for a in docnav[0].find("a") if a.attrs.get("aria-current") == "page"] if docnav else []
        if docnav and len(marked) != 1:
            out.append(f"nav.docnav marks {len(marked)} links aria-current=page, need 1 (the page or its parent)")
    if kind == "list" and (not main or not main.find("div", "groups")):
        out.append("main holds no div.groups")
    # A lead is one paragraph of text: inline links and code, no blocks.
    for lead in t.root.find(cls="lead"):
        if id(lead) in owned:
            continue
        out += [f"p.lead holds <{n}>: inline content only ({', '.join(sorted(INLINE))})"
                for n in lead.walk() if n is not lead and n.tag not in INLINE]
        if lead.tag != "p":
            out.append(f"<{lead}> carries class lead: a lead is a p")
    # Themed images: an img[data-theme] may sit in a picture whose sources pick by colour scheme.
    for pic in t.root.find("picture"):
        k = children(pic)
        if not k or k[-1].tag != "img" or "data-theme" not in k[-1].attrs:
            continue
        for src in k[:-1]:
            if src.tag != "source" or not src.attrs.get("srcset") or \
                    src.attrs.get("media", "").replace(" ", "") not in SCHEMES:
                out.append(f"<{src}> in a themed picture: only source[srcset][media=(prefers-color-scheme: dark|light)]")
    return out, x


def ancestors(n: Node):
    while n.parent is not None:
        n = n.parent
        yield n


def brand_problems(brand: Node) -> list[str]:
    """a.brand is the name as text, with at most one logo before it: an img.logo with an empty alt
    or a svg.logo that is aria-hidden, since the name beside it already says it."""
    inner = [k for k in brand.walk() if k is not brand]
    if not inner:
        return [] if brand.text.strip() else ["a.brand holds no name text"]
    first = children(brand)[0]
    if len(children(brand)) != 1 or "logo" not in first.classes or first.tag not in {"img", "svg"} or (
            first.tag == "img" and inner != [first]):
        return ["a.brand holds the name and at most one img.logo or svg.logo before it, nothing else"]
    out = []
    if not brand.text.strip():
        out.append("a.brand holds a logo but no name text: the link would have no name")
    if first.tag == "img" and (first.attrs.get("alt") != "" or not first.attrs.get("src")):
        out.append('the brand img.logo needs src and alt="": the name beside it already says it')
    if first.tag == "svg" and first.attrs.get("aria-hidden") != "true":
        out.append('the brand svg.logo needs aria-hidden="true": the name beside it already says it')
    return out


def stylesheet_problems(head: Node | None, kind: str, site: Path | None, root: Path | None) -> list[str]:
    """Either separate links in frame order (fonts.css, tokens/<theme>.css, frame.css, landing.css
    on a landing only, then the product's x.css) or one bundle of them: a single link whose file
    holds frame.css, then landing.css when the landing uses it, minus comments, white space and
    each block's last semicolon."""
    links = [k.attrs.get("href", "") for k in (head.find("link") if head else [])
             if k.attrs.get("rel", "").lower() == "stylesheet"]
    names = [h.split("?")[0].split("#")[0] for h in links]
    rank = [sheet_rank(n) for n in names]
    if 2 not in rank:
        return bundle_problems(names, kind, site, root)
    out = []
    if rank != sorted(rank):
        out.append("the stylesheet links are not in frame order: fonts.css, tokens, frame.css, landing.css, x.css")
    if kind != "landing" and 3 in rank:
        out.append("landing.css is linked on a page that is not a landing")
    if rank.count(2) > 1:
        out.append("frame.css is linked twice")
    return out


def sheet_rank(href: str) -> int:
    """0 fonts, 1 a token file, 2 frame.css, 3 landing.css, 4 anything else (the product's own)."""
    if href.endswith("/fonts.css"):
        return 0
    if "/tokens/" in href:
        return 1
    return {"frame.css": 2, "landing.css": 3}.get(href.rsplit("/", 1)[-1], 4)


def bundle_problems(names: list[str], kind: str, site: Path | None, root: Path | None) -> list[str]:
    if len(names) != 1:
        return [f"{len(names)} stylesheet links and none is site/frame.css: link the kit's in frame order or one bundle"]
    if site is None or root is None:
        return []
    f = root / names[0].lstrip("/")
    if not f.is_file():
        return [f"the bundled stylesheet {names[0]} is not in the built site"]

    def flat(t: str) -> str:
        # A minifier drops comments, white space and the last `;` of a block, and nothing else.
        return re.sub(r"\s+", "", COMMENT.sub("", t)).replace(";}", "}")

    bundle, at, out = flat(f.read_text(encoding="utf-8", errors="replace")), -1, []
    for part in ("frame.css", *(("landing.css",) if kind == "landing" else ())):
        i = bundle.find(flat((site / part).read_text(encoding="utf-8")))
        if i < 0 and part == "frame.css":
            out.append(f"the bundled stylesheet {names[0]} does not hold {part}")
        elif i < 0:
            continue  # landing.css is optional helpers
        elif i < at:
            out.append(f"the bundled stylesheet {names[0]} holds {part} out of frame order")
        at = max(at, i)
    return out


def footer_problems(footer: Node | None) -> list[str]:
    """The footer of contract/frame.md: a brand column, then the link columns, Legal last with
    Privacy and Support."""
    foot = one(children(footer))
    if not foot or not foot.is_("div", "foot"):
        return ["footer does not hold one div.foot"]
    k = children(foot)
    if [str(n) for n in k] != ["div.brandcol", "nav.cols"] or not k[1].attrs.get("aria-label"):
        return [f"div.foot holds {[str(n) for n in k]}, need div.brandcol, nav.cols[aria-label]"]
    b = children(k[0])
    # The licence and version links are optional (a site before launch has neither), but sit
    # right in the brand column after the home link.
    if not b or b[0].tag != "a" or b[0].classes or any(
            n.parent is not k[0] for c in ("license", "version") for n in k[0].find(cls=c)):
        return ["div.brandcol is not the home link, then (optional) a.license and a.version"]
    pick = one(k[0].find("details", "theme"))
    if not pick or "hidden" not in pick.attrs or "menu" not in pick.classes:
        return ["div.brandcol holds no details.menu.theme[hidden]"]
    s = children(pick)
    if len(s) != 2 or s[0].tag != "summary" or not s[0].attrs.get("aria-label") or not s[1].is_("div", "pop"):
        return ["the theme picker is not summary[aria-label] then div.pop"]
    if sorted(b.attrs.get("data-pick", "") for b in s[1].find("button")) != sorted(THEMES):
        return [f"the theme picker does not hold one button[data-pick] per theme: {', '.join(THEMES)}"]
    cols = children(k[1])
    if not cols or any(not c.is_("div", "col") or not children(c) or children(c)[0].tag != "h2" for c in cols):
        return ["nav.cols holds something other than div.col, each led by an h2"]
    if "legal" not in cols[-1].classes:
        return ["the last footer column is not div.col.legal"]
    # A site hosting several products' policies may name the product first ("app Privacy").
    names = {re.sub(r"^\S+ (?=(?:" + "|".join(LEGAL) + r")$)", "", a.text.strip()) for a in cols[-1].find("a")}
    out = [f"the Legal column has no {n} link" for n in LEGAL if n not in names and n not in OPTIONAL_LEGAL]
    # An optional link is left out, never renamed: each link reads as one of the four.
    out += [f"the Legal link {n!r} is none of {', '.join(LEGAL)}" for n in sorted(names - set(LEGAL))]
    # Support is a page or a mailto: link, the product's choice, but always a real target.
    return out + [f"the Legal link {a.text.strip()!r} has no href" for a in cols[-1].find("a")
                  if not a.attrs.get("href", "").strip() or a.attrs["href"].strip() == "#"]


def search_problems(f: Node) -> list[str]:
    form = one(children(f))
    if not form or form.tag != "form" or form.attrs.get("role") != "search" or not form.attrs.get("action"):
        return ['search.find does not hold one form[role=search][action]']
    i = one(form.find("input"))
    if not i or i.attrs.get("type") != "search" or i.attrs.get("name") != "q" or not i.attrs.get("aria-label"):
        return ['the search form holds no input[type=search][name=q][aria-label]']
    return []


def menu_problems(d: Node, pop: str, what: str) -> list[str]:
    k = children(d)
    if len(k) != 2 or k[0].tag != "summary" or not k[1].is_(pop, "pop"):
        return [f"the {what} is not summary then {pop}.pop"]
    return []


def main(argv: list[str]) -> int:
    root, _ = config.take_repo(argv)
    c = config.load(root)["frame"]
    if not c["html"]:
        print(f"PASS [{RULE}] no frame site: [frame] html is empty")
        return 0
    site, html = root / c["site"], root / c["html"]
    if not (site / "outline.js").exists():
        return config.report(RULE, [f"{c['site']}: no site part (sync.py add site-frame)"], "no site part", "")
    sha, policy = expected(site)
    extra = [str(h) for h in c["script_hashes"]]
    bad = hash_problems(extra)
    used: set[str] = set()
    pages = sorted(html.rglob("*.html"))
    if not pages:
        return config.report(RULE, [f"{c['html']}: no page, the census is broken"], "census", "")
    bad += [f"{c['site']}/{p}" for p in css_problems(site)]
    xs = 0
    for p in pages:
        probs, x = page_problems(p.read_text(encoding="utf-8", errors="replace"), sha, policy, extra, used, site, html)
        xs += x
        # [frame] html may sit outside the repo (a site built in a sibling checkout).
        bad += [f"{c['html'].rstrip('/')}/{p.relative_to(html).as_posix()}: {q}" for q in probs]
    bad += [f"[frame] script_hashes: {h} is carried by no landing page: drop it, the policy admits it for nothing"
            for h in extra if h not in used]
    if xs > int(c["x_max"]):
        bad.append(f"{xs} x- sections, [frame] x_max allows {c['x_max']}: move them into the frame")
    elif xs < int(c["x_max"]):
        bad.append(f"{xs} x- sections, below [frame] x_max {c['x_max']}: lower it to {xs}")
    return config.report(RULE, bad, f"{len(bad)} frame problem(s)",
                         f"{len(pages)} pages carry the frame, {xs} x- section(s)",
                         "contract/frame.md lists the DOM and classes of each page kind.")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

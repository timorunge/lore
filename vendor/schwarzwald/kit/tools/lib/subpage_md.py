"""subpage.py's markdown: a small, plain subset rendered into the prose blocks of contract/frame.md.

GitHub alerts become callouts, a fence with title="..." a captioned code figure, a shell
prompt `$ ` an unselectable <i>, a table cell carries data-label, a mermaid fence a diagram
when a pre-rendered SVG exists, and an image on its own line a zoomable screenshot.
Imported by subpage.py, standard library only.
"""

from __future__ import annotations

import html
import re

LIST = r"\s*([-*]|\d+\.) "
SHOTS_MARK = re.compile(r"^<!-- shots(?::([\w-]+))? -->$", re.M)
SHOTS_SLOT = "SUBPAGE-SHOTS-SLOT"
# GitHub alert -> (frame callout class, label).
ALERTS = {"NOTE": ("note", "Note"), "TIP": ("tip", "Tip"), "IMPORTANT": ("note", "Important"),
          "WARNING": ("caution", "Warning"), "CAUTION": ("caution", "Caution")}
LANG_ALIAS = {"sh": "shell", "bash": "shell", "zsh": "shell", "console": "shell", "yml": "yaml",
              "jsonc": "json", "py": "python", "htm": "html", "txt": "text", "plaintext": "text"}
_STR = r"(?P<string>\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*')"
# Server-side highlighting: each token becomes a span with one of the frame's hl-* classes.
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


def slug(text: str) -> str:
    """A heading's id as GitHub makes it, underscores kept, so a README's anchors hold."""
    return re.sub(r"[^a-z0-9_]+", "-", re.sub(r"<[^>]+>", "", text).lower()).strip("-")


def plain(text: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", text))


def highlight(code: str, lang: str) -> str:
    rx = HL.get(lang)
    if rx is None:
        out = html.escape(code)
    else:
        parts, pos = [], 0
        for m in rx.finditer(code):
            if m.start() == m.end():
                continue
            parts.append(html.escape(code[pos:m.start()]))
            parts.append(f'<span class="hl-{m.lastgroup}">{html.escape(m.group())}</span>')
            pos = m.end()
        parts.append(html.escape(code[pos:]))
        out = "".join(parts)
    if lang == "shell":
        # The prompt is not selected or copied (outline.js drops <i> from the copy).
        out = re.sub(r"(?m)^\$ ", "<i>$ </i>", out)
    return out


def inline(text, link, image, link_text):
    """Images and links are set aside first, so code, bold or em in a link's text (or an
    image's alt) renders inside the link instead of cutting it apart."""
    held: list[str] = []

    def hold(s: str) -> str:
        held.append(s)
        return f"\x00{len(held) - 1}\x00"

    def tok(m):
        if m.group(1):
            return hold(f"<code>{html.escape(m.group(1)[1:-1])}</code>")
        if m.group(3):
            return img(m.group(2), m.group(3))
        return a(m.group(4), m.group(5))

    def img(alt_md, target):
        src, w, h = image(target)
        alt = html.escape(alt_md.replace("`", ""))
        return hold(f'<img src="{html.escape(src)}" alt="{alt}" width="{w}" height="{h}" loading="lazy">')

    def a(raw, target):
        label = link_text(raw, target)
        body = html.escape(label) if label != raw else spans(raw)
        return hold(f'<a href="{html.escape(link(target))}">{body}</a>')

    # One left-to-right scan: a code span that starts first keeps a [x](y) inside it literal.
    text = re.sub(r"(`[^`]+`)|!\[([^\]]*)\]\(([^)\s]+)\)|\[((?:`[^`]*`|[^\]`])+)\]\(([^)\s]+)\)", tok, text)
    return re.sub("\x00(\\d+)\x00", lambda m: held[int(m.group(1))], spans(text))


def spans(text: str) -> str:
    """Code, bold and em; everything else escaped."""
    out = []
    for p in re.split(r"(`[^`]+`)", text):
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
            continue
        p = html.escape(p, quote=False)
        p = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", p)
        p = re.sub(r"(?<![\w*])\*(?!\s)(.+?)\*(?!\w)", r"<em>\1</em>", p)
        out.append(p)
    return "".join(out)


def fence_info(info: str) -> tuple[str, str]:
    """(language, title) from a fence's info string: ```toml title="x"."""
    m = re.search(r'\btitle="([^"]*)"', info)
    lang = info.split()[0].lower() if info.split() and "=" not in info.split()[0] else ""
    return LANG_ALIAS.get(lang, lang), (m.group(1) if m else "")


class Renderer:
    """One page's markdown to frame prose. `diagram(n)` returns the n-th mermaid block's
    pre-rendered image as (src, width, height), or None to keep the code block."""

    def __init__(self, link, image, link_text, diagram=None) -> None:
        self.link, self.image, self.link_text = link, image, link_text
        self.diagram = diagram or (lambda _n: None)
        self.shots = 0
        self.mermaid = 0

    def il(self, t: str) -> str:
        return inline(t, self.link, self.image, self.link_text)

    def render(self, md: str) -> tuple[str | None, str]:
        md = SHOTS_MARK.sub(lambda m: f"{SHOTS_SLOT}:{m.group(1) or ''}", md)
        md = re.sub(r"<!--.*?-->", "", md, flags=re.S)
        lines = [ln for ln in md.split("\n") if not ln.startswith("[![")]
        title, out = None, self.blocks(lines)
        m = re.search(r"<h1 [^>]*>(.*?)</h1>", out)
        if m:
            title = plain(m.group(1))
        return title, out

    def blocks(self, lines: list[str]) -> str:
        out, i = [], 0
        while i < len(lines):
            line = lines[i]
            if not line.strip():
                i += 1
            elif line.startswith("```"):
                j = i + 1
                while j < len(lines) and not lines[j].startswith("```"):
                    j += 1
                out.append(self.fence(line[3:].strip(), "\n".join(lines[i + 1:j])))
                i = j + 1
            elif m := re.match(r"(#{1,4}) (.*)", line):
                n, text = len(m.group(1)), self.il(m.group(2))
                out.append(f'<h{n} id="{slug(text)}">{text}</h{n}>')
                i += 1
            elif line.startswith(">"):
                quote = []
                while i < len(lines) and lines[i].startswith(">"):
                    quote.append(re.sub(r"^> ?", "", lines[i]))
                    i += 1
                out.append(self.quote(quote))
            elif re.match(LIST, line):
                i = self.listing(lines, i, out)
            elif line.startswith("|"):
                i = self.table(lines, i, out)
            elif m := re.fullmatch(r"\s*!\[([^\]]*)\]\(([^)\s]+)\)\s*", line):
                out.append(self.shot(m.group(1), m.group(2)))
                i += 1
            else:
                para = []
                while i < len(lines) and lines[i].strip() and not re.match(r"(#{1,4} |```|\||>|" + LIST + ")", lines[i]):
                    para.append(lines[i].strip())
                    i += 1
                out.append(f"<p>{self.il(' '.join(para))}</p>")
        return "\n".join(out)

    def fence(self, info: str, code: str) -> str:
        lang, title = fence_info(info)
        if lang == "mermaid":
            self.mermaid += 1
            d = self.diagram(self.mermaid)
            if d:
                return f'<div class="diagram"><img src="{html.escape(d[0])}" alt="Diagram" width="{d[1]}" height="{d[2]}"></div>'
        cls = f' data-lang="{html.escape(lang)}"' if lang else ""
        # tabindex: a block that scrolls sideways must be reachable by keyboard.
        pre = f'<pre tabindex="0"><code{cls}>{highlight(code, lang)}</code></pre>'
        if title:
            return f'<figure class="code"><figcaption>{html.escape(title)}</figcaption>{pre}</figure>'
        return pre

    def quote(self, quote: list[str]) -> str:
        m = re.fullmatch(r"\s*\[!(\w+)\]\s*", quote[0]) if quote else None
        if m and m.group(1).upper() in ALERTS:
            cls, label = ALERTS[m.group(1).upper()]
            return (f'<aside class="{cls}" aria-label="{label}"><p class="label">{label}</p>'
                    f"{self.blocks(quote[1:])}</aside>")
        return f"<blockquote><p>{self.il(' '.join(q.strip() for q in quote))}</p></blockquote>"

    def listing(self, lines: list[str], i: int, out: list[str]) -> int:
        tag = "ol" if re.match(r"\s*\d+\. ", lines[i]) else "ul"
        items: list[str] = []
        while i < len(lines) and (re.match(LIST, lines[i]) or (items and lines[i].startswith("  "))):
            if re.match(LIST, lines[i]):
                items.append(re.sub("^" + LIST, "", lines[i]))
            else:
                items[-1] += " " + lines[i].strip()
            i += 1
        out.append(f"<{tag}>" + "".join(f"<li>{self.il(t)}</li>" for t in items) + f"</{tag}>")
        return i

    def table(self, lines: list[str], i: int, out: list[str]) -> int:
        rows = []
        while i < len(lines) and lines[i].startswith("|"):
            if not re.match(r"^\|[\s:|-]+\|$", lines[i].strip()):
                cells = re.split(r"(?<!\\)\|", lines[i].strip().strip("|"))
                rows.append([c.strip().replace("\\|", "|") for c in cells])
            i += 1
        head, *body = rows
        labels = [html.escape(plain(self.il(c))) for c in head]
        th = "".join(f"<th>{self.il(c)}</th>" for c in head)
        tb = "".join(
            "<tr>" + "".join(
                f'<td data-label="{labels[k]}">{self.il(c)}</td>' if k < len(labels) else f"<td>{self.il(c)}</td>"
                for k, c in enumerate(r)) + "</tr>"
            for r in body)
        out.append(f'<table tabindex="0"><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table>')
        return i

    def shot(self, alt: str, target: str) -> str:
        alt = alt.replace("`", "")
        src, w, h = self.image(target)
        self.shots += 1
        sid = f"shot-{self.shots}"
        cap = f"<figcaption>{html.escape(alt)}</figcaption>" if alt else ""
        return (f'<figure class="shot"><input type="checkbox" id="{sid}" class="zoom" aria-label="Zoom">'
                f'<label for="{sid}"><img src="{html.escape(src)}" alt="{html.escape(alt)}" width="{w}" height="{h}" '
                f'loading="lazy"></label>{cap}</figure>')

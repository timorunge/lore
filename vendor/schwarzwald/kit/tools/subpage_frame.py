"""subpage.py's frame: the header, footer, docs list, rails and pager of contract/frame.md.

Every href a caller passes is site-relative (`cli.html`, `search/`) or absolute (`https:`,
`mailto:`); `up` is the prefix from the current page back to the site's root (`""` or `../`).
Imported by subpage.py, standard library only.
"""

from __future__ import annotations

import html
import re

THEMES = ("kandel", "elz", "hochburg", "schauinsland")
LEGAL = ("Privacy", "Terms", "Imprint", "Support")
# The GitHub mark (Octicons, MIT), the source link's icon.
GH = ('<svg viewBox="0 0 16 16" width="20" height="20" aria-hidden="true"><path fill="currentColor" d="M8 0C3.58 0 0 '
      "3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-"
      ".94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-"
      "3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 "
      "2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73."
      "54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z\"/></svg>")
E = html.escape


def href(target: str, up: str) -> str:
    if re.match(r"^(https?:|mailto:|#|/)", target):
        return E(target)
    return E(up + ("./" if target == "" else target))


def current(on: bool) -> str:
    return ' aria-current="page"' if on else ""


def docs_list(site: dict, cur: str, up: str) -> str:
    """The docs list, grouped, nested up to three levels: h3 per group, then ol."""
    out = []
    for group, pages in site["groups"]:
        on = any(p["out"] == cur for p in pages)
        out.append(f'<h3{" class=\"on\"" if on else ""}>{E(group)}</h3>{tree(pages, None, cur, up, 1)}')
    return "".join(out)


def tree(pages: list[dict], parent: str | None, cur: str, up: str, level: int) -> str:
    kids = [p for p in pages if p.get("parent") == parent]
    if not kids or level > 3:
        return ""
    li = "".join(
        f'<li><a href="{href(p["out"], up)}"{current(p["out"] == cur)}>{E(p["title"])}</a>'
        f'{tree(pages, p["out"], cur, up, level + 1)}</li>'
        for p in kids)
    return f"<ol>{li}</ol>"


def head(site: dict, title: str, kind: str, up: str) -> str:
    css = ["fonts/fonts.css", f"site/tokens/{site['theme']}.css", "site/frame.css"]
    if kind == "landing":
        css.append("site/landing.css")
    css += site["extra_css"]
    meta = ""
    if site.get("description"):
        meta += f'<meta name="description" content="{E(site["description"])}">\n'
    if site.get("og_image"):
        meta += f'<meta property="og:title" content="{E(title)}">\n<meta property="og:image" content="{E(site["og_image"])}">\n'
    links = "".join(f'<link rel="stylesheet" href="{href(c, up)}">\n' for c in css)
    return (f'<!doctype html>\n<html lang="en" data-theme="{site["theme"]}">\n<head>\n<meta charset="utf-8">\n'
            f'<meta http-equiv="Content-Security-Policy" content="{E(site["csp"])}">\n'
            f'<script>{site["theme_js"]}</script>\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f"<title>{E(title)}</title>\n{meta}{links}</head>\n")


def bar(site: dict, cur: str, kind: str, up: str) -> str:
    name = E(site["name"])

    def is_on(target: str) -> bool:
        return target == cur or (kind == "doc" and target in site["doc_outs"])

    links = "".join(f'<a href="{href(t, up)}"{current(is_on(t))}>{E(label)}</a>' for label, t in site["bar"])
    pop_links = "".join(f'<li><a href="{href(t, up)}"{current(is_on(t))}>{E(label)}</a></li>' for label, t in site["bar"])
    docs = docs_list(site, cur, up) if kind == "doc" else ""
    gh = (f'<a class="gh" href="{E(site["repo"])}" aria-label="{name} on GitHub">{GH}</a>' if site.get("repo") else "")
    return (f'<a class="skip" href="#main">Skip to content</a>\n'
            f'<header class="top"><nav class="bar" aria-label="Site">\n'
            f'<a class="brand" href="{href("", up)}">{name}</a>\n'
            f'<details class="menu docsmenu"><summary><span>{name}</span></summary>\n'
            f'<nav class="pop" aria-label="Docs">\n<ol>{pop_links}</ol>\n{docs}\n</nav></details>\n'
            f'{links}\n<search class="find"><form action="{href("search/", up)}" role="search">\n'
            f'<input type="search" name="q" aria-label="Search docs" placeholder="Search /">\n'
            f"</form></search>\n{gh}\n</nav></header>\n")


def picker() -> str:
    buttons = "".join(
        f'<button type="button" data-pick="{t}" title="{t.title()}"><span class="sw"></span>'
        f'<span class="vh">{t.title()}</span></button>' for t in THEMES)
    return ('<details class="menu theme" hidden>\n<summary aria-label="Theme"><span class="dots" aria-hidden="true">'
            f'<i></i><i></i><i></i><i></i></span></summary>\n<div class="pop">{buttons}</div></details>')


def footer(site: dict, edit: str, up: str) -> str:
    edit_a = ""
    if edit:
        label = "Edit this page" if "/edit/" in edit else "View page source"
        edit_a = f'<a class="edit" href="{E(edit)}">{label}</a>\n'
    cols = "".join(
        f'<div class="col"><h2>{E(label)}</h2>' + "".join(f'<a href="{href(t, up)}">{E(n)}</a>' for n, t in links) + "</div>\n"
        for label, links in site["columns"])
    pre = E(site["legal_prefix"] + " ") if site.get("legal_prefix") else ""
    legal = "".join(f'<a href="{href(site["legal"][n], up)}">{pre}{n}</a>\n' for n in LEGAL if site["legal"].get(n))
    meta = "".join(f'<a class="{c}" href="{href(site[k][1], up)}">{E(site[k][0])}</a>\n'
                   for c, k in (("license", "license"), ("version", "version")) if site.get(k))
    return (f'<footer><div class="foot">\n<div class="brandcol">\n<a href="{href("", up)}">{E(site["name"])}</a>\n'
            f'<p>{E(site["blurb"])}</p>\n{meta}{edit_a}{picker()}\n</div>\n'
            f'<nav class="cols" aria-label="Footer">\n{cols}<div class="col legal"><h2>Legal</h2>\n{legal}</div>\n'
            "</nav>\n</div></footer>\n")


def outline(body: str) -> list[tuple[str, str]]:
    return [(i, re.sub(r"<[^>]+>", "", t)) for i, t in re.findall(r'<h2 id="([^"]+)">(.*?)</h2>', body)]


def doc_main(site: dict, page: dict, body: str, up: str) -> tuple[str, str]:
    """(main, outline rail) of a doc page."""
    items = "".join(f'<li><a href="#{E(i)}">{E(t)}</a></li>' for i, t in outline(body))
    ol = f"<ol>{items}</ol>" if items else ""
    i = site["doc_outs"].index(page["out"])
    prev = site["docs"][i - 1] if i > 0 else None
    nxt = site["docs"][i + 1] if i + 1 < len(site["docs"]) else None
    pager = '<nav class="pager" aria-label="Previous and next">\n'
    if prev:
        pager += f'<a class="prev" href="{href(prev["out"], up)}" rel="prev"><span>Previous</span>{E(prev["title"])}</a>\n'
    if nxt:
        pager += f'<a class="next" href="{href(nxt["out"], up)}" rel="next"><span>Next</span>{E(nxt["title"])}</a>\n'
    pager += "</nav>"
    kicker = f'<p class="kicker">{E(page["group"])}</p>\n' if page.get("group") else ""
    main = (f'<main id="main" tabindex="-1">\n<div class="menus"><details class="menu" data-outline>'
            f'<summary>On this page</summary>\n<div class="pop">{ol}</div></details></div>\n'
            f"{kicker}{body}\n{pager}\n</main>\n")
    rail = f'<nav class="outline rail" data-outline aria-label="On this page"><h2>On this page</h2>{ol}</nav>\n'
    return main, rail


def page(site: dict, page: dict, kind: str, title: str, body: str, up: str) -> str:
    frame = ""
    if kind == "doc":
        main, rail = doc_main(site, page, body, up)
        frame = (f'<nav class="docnav" aria-label="Docs"><h2>Docs</h2>\n{docs_list(site, page["out"], up)}\n</nav>\n'
                 f"{main}{rail}")
    else:
        frame = f'<main id="main" tabindex="-1">\n{body}\n</main>\n'
    edit = page.get("edit", "") if kind == "doc" else ""
    return (head(site, title, kind, up) + f'<body data-kind="{kind}">\n' + bar(site, page["out"], kind, up)
            + f'<div class="frame">\n{frame}{footer(site, edit, up)}</div>\n'
            + f'<script>{site["outline_js"]}</script>\n</body>\n</html>\n')

#!/usr/bin/env python3
"""Note page: markdown (headings to ###, paragraphs, one-level bullets, tables, images, bold, code, links, folded
blocks between a line "<details><summary>text</summary>" and a line "</details>") -> standalone
HTML with the figures inlined from inline.json (figures.py), light / dark via CSS variables.

usage: page.py note.md inline.json out.html [search description]
"""

import html
import json
import os
import re
import sys

CSS = """:root{color-scheme:light dark;--bg:#fff;--fg:#23333d;--muted:#57656d;--line:#dce3e7;--head:#edf4f5;--code:#f0f4f5;--link:#176b72;
--ink:#191919;--grid:#e6e6e6;--surface:#fff;--s1:#257de0;--s2:#f47230;--s3:#00b894;--s4:#f2a600;--s5:#ee7fac;--s6:#008a17;--s7:#6a4ce2}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#15191c;--fg:#dde4e8;--muted:#9aa7ae;--line:#2c353b;--head:#1f272c;--code:#232b30;--link:#6cc4cb;
--ink:#efefef;--grid:#2c353b;--surface:#15191c;--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef}}
:root[data-theme="dark"]{--bg:#15191c;--fg:#dde4e8;--muted:#9aa7ae;--line:#2c353b;--head:#1f272c;--code:#232b30;--link:#6cc4cb;
--ink:#efefef;--grid:#2c353b;--surface:#15191c;--s1:#338ced;--s2:#e76624;--s3:#00a888;--s4:#d28e05;--s5:#e24d8b;--s6:#0aac23;--s7:#9887ef}
*{box-sizing:border-box;min-width:0}
body{font:16px/1.55 system-ui,sans-serif;margin:0;color:var(--fg);background:var(--bg);overflow-wrap:anywhere}
main{max-width:860px;margin:32px auto;padding:0 24px}
h1{font-size:30px;line-height:1.2;text-wrap:pretty}h2{margin-top:36px;text-wrap:pretty}h3{margin-top:26px;text-wrap:pretty}p{margin:16px 0}li{margin:6px 0}
table{border-collapse:collapse;width:100%;font-size:14.5px}th,td{border-bottom:1px solid var(--line);padding:7px 8px;text-align:left;vertical-align:top}
th{background:var(--head)}th,td{overflow-wrap:normal;word-break:normal}th{white-space:nowrap}.n{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.scroll{overflow-x:auto;margin:12px 0 18px}
code{font-size:.9em;background:var(--code);padding:1px 4px;border-radius:3px}a{color:var(--link)}
details{margin:8px 0 18px}summary{cursor:pointer;color:var(--muted);font-size:14.5px}details[open] summary{margin-bottom:6px}
figure{margin:20px 0}figure svg{width:100%;height:auto;display:block}figcaption{font-size:14px;color:var(--muted);margin-top:4px}
@media(max-width:600px){main{padding:0 16px;margin:20px auto}h1{font-size:25px}table{font-size:13px}}"""


def inline(t):
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<!\*)\*([^*\s][^*]*)\*(?!\*)", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\.md\)", r'<a href="\2.html">\1</a>', t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)
    t = re.sub(r'(?<!href=")(https://[^\s<,)]+[^\s<,).])', r'<a href="\1">\1</a>', t)
    return t


def table(rows):
    cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
    head, align, body = cells[0], cells[1], cells[2:]
    num = [a.endswith(":") for a in align]
    o = ['<div class="scroll"><table><thead><tr>' + "".join(f'<th{" class=n" if n else ""}>{inline(h)}</th>' for h, n in zip(head, num)) + "</tr></thead><tbody>"]
    for r in body:
        o.append("<tr>" + "".join(f'<td{" class=n" if n else ""}>{inline(c)}</td>' for c, n in zip(r, num)) + "</tr>")
    return "\n".join(o) + "</tbody></table></div>"


SEARCH = ("Study note on charged-particle track reconstruction inside dense high-momentum jets, comparing legacy and ACTS "
          "tracking on simulated Z-prime events. Line charts of track and seed efficiency against truth-jet transverse "
          "momentum, with tables for cluster splitting, CKF branching, shared-hit limits and strip seeding.")


def main():
    md, figs, out = sys.argv[1], json.load(open(sys.argv[2])), sys.argv[3]
    search = html.escape(sys.argv[4]) if len(sys.argv) > 4 else SEARCH
    lines = open(md).read().split("\n")
    o, title, i = [], "", 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("# "):
            title = ln[2:]
            o.append(f"<h1>{inline(title)}</h1>")
        elif ln.startswith("### "):
            h = ln[4:]
            o.append(f'<h3 id="{re.sub(r"[^a-z0-9]+", "-", h.lower()).strip("-")}">{inline(h)}</h3>')
        elif ln.startswith("## "):
            h = ln[3:]
            o.append(f'<h2 id="{re.sub(r"[^a-z0-9]+", "-", h.lower()).strip("-")}">{inline(h)}</h2>')
        elif ln.startswith("<details>"):
            m = re.match(r"<details><summary>(.*)</summary>", ln)
            o.append(f"<details><summary>{inline(m.group(1))}</summary>")
        elif ln.startswith("</details>"):
            o.append("</details>")
        elif ln.startswith("!["):
            m = re.match(r"!\[([^\]]*)\]\(([^)]+)\)", ln)
            name = os.path.splitext(os.path.basename(m.group(2)))[0]
            o.append(f"<figure>{figs[name]}<figcaption>{inline(m.group(1))}</figcaption></figure>")
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            o.append(table(rows))
            continue
        elif ln.startswith("- "):
            items = []
            while i < len(lines) and lines[i].startswith("- "):
                items.append(f"<li>{inline(lines[i][2:])}</li>")
                i += 1
            o.append("<ul>\n" + "\n".join(items) + "\n</ul>")
            continue
        elif ln.strip():
            o.append(f"<p>{inline(ln)}</p>")
        i += 1
    page = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f"<title>{html.escape(title)}</title><meta name=\"claude:search\" content=\"{search}\"><style>{CSS}</style></head><body><main>\n" + "\n".join(o) + "\n</main></body></html>\n")
    open(out, "w").write(page)


if __name__ == "__main__":
    main()

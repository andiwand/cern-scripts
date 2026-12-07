#!/usr/bin/env python3
"""Inject report_data.json and report.js into the note HTML.

The note HTML holds the text and two placeholders: <script id="report-data"
type="application/json"></script> and <script id="report-js"></script>; their contents
are replaced on every run.

usage: report.py <note.html> <report_data.json>
"""
import re
import sys
from pathlib import Path

html, data = map(Path, sys.argv[1:3])
js = (Path(__file__).parent / "report.js").read_text()
h = html.read_text()
for tag, body in (('<script id="report-data" type="application/json">', data.read_text().replace("</", "<\\/")),
                  ('<script id="report-js">', js)):
    h, n = re.subn(re.escape(tag) + r".*?</script>", lambda _: tag + body + "</script>", h, count=1, flags=re.S)
    assert n == 1, tag
html.write_text(h)
print(html, f"{len(h) / 1e3:.0f} kB")

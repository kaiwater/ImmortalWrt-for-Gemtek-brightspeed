#!/usr/bin/env python3
"""Regenerate index.html for the local OpenWrt dl mirror from _manifest.tsv.

Manifest format (tab separated): filename  size  sha256  source

Usage:
    gen-dl-index.py [mirror-dir]

If mirror-dir is omitted, $DL_MIRROR or the current directory is used.
The manifest is sorted and de-duplicated in place, then index.html is
rewritten with the same table style the mirror has always used.
"""

import os
import sys
import time

STYLE = (
    '<style>body{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;'
    "margin:2rem;color:#222}table{border-collapse:collapse;width:100%;font-size:13px}"
    "th,td{border-bottom:1px solid #ddd;padding:6px 8px;text-align:left}"
    "th{background:#f5f5f5;position:sticky;top:0}"
    "td.sha{font-family:ui-monospace,Menlo,monospace;font-size:11px;color:#555;"
    "word-break:break-all}a{color:#0645ad;text-decoration:none}"
    ".meta{color:#666;margin-bottom:1rem}</style>"
)


def human(n):
    for unit, div in (("GiB", 1024**3), ("MiB", 1024**2), ("KiB", 1024)):
        if n >= div:
            return f"{n / div:.1f} {unit}"
    return f"{n} B"


def main():
    base = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("DL_MIRROR", ".")
    manifest = os.path.join(base, "_manifest.tsv")

    rows = []
    seen = set()
    with open(manifest) as f:
        for line in f:
            line = line.rstrip("\n")
            if not line:
                continue
            parts = line.split("\t")
            if len(parts) < 4:
                continue
            parts = parts[:4]
            if parts[0] in seen:
                continue
            seen.add(parts[0])
            rows.append(parts)

    rows.sort(key=lambda r: r[0])
    with open(manifest, "w") as f:
        for r in rows:
            f.write("\t".join(r) + "\n")

    total = sum(int(r[1]) for r in rows)
    html = (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>OpenWrt Package Downloads</title>\n"
        + STYLE
        + "\n</head><body><h1>OpenWrt Package Downloads</h1>\n"
        + f'<p class="meta">{len(rows)} files · {human(total)} · updated '
        + f'{time.strftime("%Y-%m-%d %H:%M")} · <a href="_manifest.tsv">manifest.tsv</a></p>\n'
        + "<table><thead><tr><th>File</th><th>Size</th><th>SHA256</th>"
        + "<th>Source</th></tr></thead><tbody>\n"
    )
    for name, size, sha, src in rows:
        html += (
            f'<tr><td><a href="{name}">{name}</a></td>'
            f"<td>{human(int(size))}</td>"
            f'<td class="sha">{sha}</td><td>{src}</td></tr>\n'
        )
    html += "</tbody></table></body></html>\n"

    with open(os.path.join(base, "index.html"), "w") as f:
        f.write(html)
    print(f"{len(rows)} files, {human(total)}")


if __name__ == "__main__":
    main()

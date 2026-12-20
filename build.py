"""Build a small XMLTV guide for the channels in channels.json.

Downloads the public Serbian/Bosnian/Croatian guides from epgshare01, keeps only
the channels listed in channels.json and renames each one to the playlist's
channel name (e.g. "RS: RTS 1"), so players match it by name.

Usage: python build.py [output_dir]
"""
import gzip
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

SOURCE = "https://epgshare01.online/epgshare01/epg_ripper_{}.xml.gz"
HERE = Path(__file__).resolve().parent


def fetch(code):
    req = urllib.request.Request(SOURCE.format(code), headers={"User-Agent": "moji-epg"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return gzip.decompress(r.read()).decode("utf-8", errors="replace")


def main():
    out = Path(sys.argv[1] if len(sys.argv) > 1 else HERE / "out")
    out.mkdir(parents=True, exist_ok=True)
    channels = json.loads((HERE / "channels.json").read_text(encoding="utf-8"))

    # source code -> source channel id -> [playlist names]
    wanted = {}
    for c in channels:
        wanted.setdefault(c["src"], {}).setdefault(c["id"], []).append(c["name"])

    esc = lambda s: html.escape(s, quote=True)
    progs, found = [], set()
    prog_re = re.compile(r'<programme ([^>]*?)channel="([^"]*)"([^>]*)>(.*?)</programme>', re.S)
    for code, ids in wanted.items():
        xml = fetch(code)
        for m in prog_re.finditer(xml):
            names = ids.get(html.unescape(m.group(2)))
            if not names:
                continue
            for name in names:
                found.add(name)
                progs.append(f'<programme {m.group(1)}channel="{esc(name)}"{m.group(3)}>{m.group(4)}</programme>')
        print(f"{code}: {len(progs)} programmes so far")

    names = [c["name"] for c in channels]
    chans = [f'<channel id="{esc(n)}"><display-name>{esc(n)}</display-name></channel>' for n in names]
    doc = ('<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="moji-epg">\n'
           + "\n".join(chans) + "\n" + "\n".join(progs) + "\n</tv>\n")
    if len(progs) < 1000:
        sys.exit(f"Only {len(progs)} programmes - source looks broken, not publishing.")
    (out / "epg.xml").write_text(doc, encoding="utf-8", newline="\n")
    with gzip.open(out / "epg.xml.gz", "wb", compresslevel=9) as g:
        g.write(doc.encode("utf-8"))
    print(f"channels with programmes: {len(found)}/{len(names)}, programmes: {len(progs)}")


if __name__ == "__main__":
    main()

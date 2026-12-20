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
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

SOURCE = "https://epgshare01.online/epgshare01/epg_ripper_{}.xml.gz"
HERE = Path(__file__).resolve().parent


def fetch(code):
    req = urllib.request.Request(SOURCE.format(code), headers={"User-Agent": "moji-epg"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return gzip.decompress(r.read()).decode("utf-8", errors="replace")


# Some source channels are published with wrong times (e.g. RS1 channels labeled +0100
# run 1 hour late). Each check uses a show with a fixed, known start time to measure how
# far off that (source, timezone label) group is, then shifts the whole group back.
# If the source fixes its times, the measured offset becomes 0 and nothing is shifted.
CALIBRATION = [
    # source, channel id, title, real start (CET, Europe/Belgrade winter time)
    ("RS1", "RTS.1.rs", "Dnevnik 2", "19:30"),
]
CET = timezone(timedelta(hours=1))
START_RE = re.compile(r'start="(\d{14}) ([+-]\d{4})"')
STOP_RE = re.compile(r'stop="(\d{14}) ([+-]\d{4})"')


def parse_time(stamp, tz):
    return datetime.strptime(f"{stamp} {tz}", "%Y%m%d%H%M%S %z")


def measure_offsets(code, xml):
    """Return {tz label: hours late} for this source, from the calibration shows."""
    offsets = {}
    for src, cid, title, real in CALIBRATION:
        if src != code:
            continue
        pat = re.compile(r'<programme ([^>]*?)channel="' + re.escape(html.escape(cid, quote=False))
                         + r'"[^>]*>(?:(?!</programme>).)*?<title[^>]*>' + re.escape(title) + r'\s*<', re.S)
        hh, mm = map(int, real.split(":"))
        seen = Counter()
        for m in pat.finditer(xml):
            s = START_RE.search(m.group(1))
            if not s:
                continue
            local = parse_time(*s.groups()).astimezone(CET)
            if 16 <= local.hour <= 23:  # evening edition only
                late = (local.hour * 60 + local.minute - hh * 60 - mm) / 60
                seen[(s.group(2), round(late))] += 1
        if seen:
            (label, late), n = seen.most_common(1)[0]
            offsets[label] = late
            print(f"{code}: calibration {cid} '{title}' -> times labeled {label} are {late:+d} h off ({n} samples)")
        else:
            print(f"{code}: calibration show {cid} '{title}' not found, no correction applied")
    return offsets


def shift(attrs, offsets):
    """Move start/stop back by the measured offset for their timezone label."""
    def fix(rx, text):
        m = rx.search(text)
        if not m or not offsets.get(m.group(2)):
            return text
        t = parse_time(*m.groups()) - timedelta(hours=offsets[m.group(2)])
        return text[:m.start(1)] + t.strftime("%Y%m%d%H%M%S") + text[m.end(1):]
    return fix(STOP_RE, fix(START_RE, attrs))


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
        offsets = measure_offsets(code, xml)
        for m in prog_re.finditer(xml):
            names = ids.get(html.unescape(m.group(2)))
            if not names:
                continue
            for name in names:
                found.add(name)
                progs.append(f'<programme {shift(m.group(1), offsets)}channel="{esc(name)}"{m.group(3)}>{m.group(4)}</programme>')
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

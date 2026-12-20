# moji-epg

Daily XMLTV guide for my IPTV playlist (Serbia, Bosnia, Croatia, Montenegro channels).
Built from the public epgshare01 guides; channels are renamed to match the playlist names.

EPG link: https://raw.githubusercontent.com/bodln/moji-epg/epg/epg.xml.gz
(uncompressed: https://raw.githubusercontent.com/bodln/moji-epg/epg/epg.xml)

Updated daily at 03:30 UTC by `.github/workflows/update.yml`, which also keeps its own
schedule enabled. Some source channels publish times 1 hour late; `build.py` measures this
every day against a show with a fixed start time (RTS 1 "Dnevnik 2", 19:30) and corrects it.

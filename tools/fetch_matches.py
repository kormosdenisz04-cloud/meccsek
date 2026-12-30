#!/usr/bin/env python3
"""Futball- és kézilabdameccsek kigyűjtése a tévéműsorból.

M4 Sport: a MédiaKlikk hivatalos műsorújságából, tartalékként a musor.tv-ről.
Sport 1 és Sport 2: a musor.tv-ről.
Ha egy csatorna műsora épp nem érhető el, a legutóbb mentett meccsei maradnak bent.

Csak a Python alapkönyvtárát használja, AI-t és fizetős API-t nem.
Használat: python3 tools/fetch_matches.py          letöltés
           python3 tools/fetch_matches.py --check  hibával áll le, ha valamelyik csatorna adata túl régi
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Budapest")
MUSORTV = "https://musor.tv/heti/tvmusor"
MEDIAKLIKK = ("https://mediaklikk.hu/wp-content/plugins/hms-global-widgets"
              "/widgets/programGuide/programGuideInterface.php")
DAYS = 7              # ennyi napot mutat az app, ennyinek meg kell lennie
STORED_DAYS = 10      # ennyit mentünk, hogy pár sikertelen nap után is teljes legyen a hét
WARN_AGE = timedelta(days=3)  # ennél régebbi csatornánál --check hibát jelez
PAGE_DAYS = 5         # egy heti oldal ennyi napot tartalmaz
MAX_LENGTH = timedelta(hours=3)
NIGHT_END_HOUR = 6    # éjfél és 6 óra között csak az élő meccs marad

OTHER_SPORT = re.compile(
    r"futsal|teremlabdarúg|kosár|röplabda|vízilabda|jégkorong|hoki|tenisz|strand|amerikai|rögbi|darts|nba|nfl|nhl", re.I)
HANDBALL = re.compile(r"kézilabda", re.I)
FOOTBALL = re.compile(
    r"labdarúg|futball|bank liga|fizz liga|nemzetek ligája|bajnokok ligája|európa[- ]liga|"
    r"konferencia[- ]?liga|magyar kupa|\buefa\b|\bfifa\b", re.I)
NOT_A_MATCH = re.compile(r"műsor|magazin|összefoglaló|stúdió|sorsolás|ez történt|csatorna id", re.I)
TEAMS = re.compile(r"^(.+?)\s+[-–]\s+(.+)$")
STAGE = re.compile(
    r"\s*[,(]?\s*\b((?:közép|elő|negyed|nyolcad)döntő|döntő|bronzmérkőzés|csoportmérkőzés)\)?$", re.I)
STAGE_ONLY = re.compile(r"döntő|bronzmérkőzés|helyért", re.I)


def clean(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def download(url, form=None, tries=3):
    data = urllib.parse.urlencode(form).encode() if form else None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except OSError as e:
            # Ha az oldal elutasít (4xx), nem próbálkozunk tovább, majd holnap.
            refused = isinstance(e, urllib.error.HTTPError) and e.code < 500
            if refused or attempt == tries - 1:
                raise
            print(f"Újrapróbálom ({e}): {url}", file=sys.stderr)
            time.sleep(15 * (attempt + 1))


def parse_musortv(page):
    """Egy heti oldal összes műsora: {kezdés (UTC): (cím, leírás, élő)}."""
    found, wrong_clock = {}, 0
    for block in re.split(r'<div class="smartpe_progentry[ "]', page)[1:]:
        start = re.search(r'itemprop="startDate" content="([^"]+)">\s*(\d{1,2}):(\d{2})', block)
        title = re.search(r'(?s)<h3 class="[^"]*smartpe_progtitle[^"]*"[^>]*>(.*?)</h3>', block)
        desc = re.search(r'(?s)<div class="smartpe_progshortdesc"[^>]*>(.*?)</div>', block)
        if not (start and title):
            continue
        begins = datetime.strptime(start[1], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        local = begins.astimezone(TZ)
        if (local.hour, local.minute) != (int(start[2]), int(start[3])):
            wrong_clock += 1
            continue
        live = "Élő közvetítés" in block
        if begins in found:
            live = live or found[begins][2]
        found[begins] = (clean(title[1]), clean(desc[1]) if desc else "", live)
    if wrong_clock:
        raise ValueError(f"{wrong_clock} műsornál nem egyezik a kiírt és a gépi időpont")
    return found


def musortv(code, today):
    """[(kezdés, vége, cím, leírás, élő)] a musor.tv-ről."""
    found = {}
    for offset in range(0, STORED_DAYS, PAGE_DAYS):
        day = today + timedelta(days=offset)
        found.update(parse_musortv(download(f"{MUSORTV}/{code}/{day:%Y.%m.%d}")))
        time.sleep(1)
    starts = sorted(found)
    ends = starts[1:] + [starts[-1] + timedelta(hours=2)] if starts else []
    return [(b, e, *found[b]) for b, e in zip(starts, ends)]


def parse_mediaklikk(page):
    found = []
    for block in page.split('<li class="program_body')[1:]:
        when = re.search(r'data-from="([^"]+)"\s+data-till="([^"]+)"', block)
        block = re.sub(r'(?s)<span class="hms-sr-only.*?</span>', "", block)
        title = re.search(r"(?s)<h1[^>]*>(.*?)</h1>", block)
        desc = re.search(r'(?s)<p id="[^"]*"[^>]*>(.*?)</p>', block)
        if not (when and title):
            continue
        begins, ends = (datetime.strptime(w, "%Y-%m-%d %H:%M:%S%z").astimezone(timezone.utc) for w in when.groups())
        title, desc = clean(title[1]), clean(desc[1]) if desc else ""
        if not desc and ": " in title:  # „UEFA Európa Liga: Freiburg - Aston Villa döntő”
            title, desc = title.split(": ", 1)
        found.append((begins, ends, title, desc, False))
    return found


def join_parts(programmes):
    """Az oldal félidőnként és reklámonként darabolja a meccset: összefűzzük."""
    joined = []
    for p in sorted(programmes):
        last = joined[-1] if joined else None
        if last and last[2:4] == p[2:4] and p[0] - last[1] <= timedelta(minutes=20):
            joined[-1] = (last[0], max(last[1], p[1]), *last[2:])
        else:
            joined.append(p)
    return joined


def mediaklikk(today):
    """[(kezdés, vége, cím, leírás, élő)] az M4 Sport hivatalos műsorából."""
    found = []
    for n in range(STORED_DAYS):
        found += parse_mediaklikk(download(MEDIAKLIKK, {
            "ChannelIds": "30,", "ShortCodes": "m4,", "Names": "M4 Sport,",
            "Date": f"{today + timedelta(days=n)}", "Type": "0"}))
        time.sleep(1)
    return join_parts(found)


CHANNELS = [
    ("M4 Sport", [("MédiaKlikk", mediaklikk), ("musor.tv", lambda today: musortv("M4_SPORT", today))]),
    ("Sport 1", [("musor.tv", lambda today: musortv("SPORT1", today))]),
    ("Sport 2", [("musor.tv", lambda today: musortv("SPORT2", today))]),
]


def classify(title, desc):
    """(sport, hazai, vendég, címke), vagy None, ha ez nem meccs."""
    text = f"{title} {desc}"
    if OTHER_SPORT.search(title) or NOT_A_MATCH.search(text):
        return None
    if HANDBALL.search(text):
        sport = "KÉZILABDA"
    elif FOOTBALL.search(title):
        sport = "FUTBALL"
    else:
        return None
    desc = re.sub(r"\s+mérkőzés$", "", desc)
    teams = TEAMS.match(STAGE.sub("", desc))
    if teams:
        return sport, teams[1].strip(), teams[2].strip(), ""
    if STAGE_ONLY.search(desc):
        return sport, "", "", desc[:1].upper() + desc[1:]
    return None


def collect(channel_name, programmes, today):
    last_day = today + timedelta(days=STORED_DAYS)
    matches = []
    for begins, ends, title, desc, live in programmes:
        local = begins.astimezone(TZ)
        if not today <= local.date() < last_day:
            continue
        info = classify(title, desc)
        if not info:
            if TEAMS.match(desc):
                print(f"  kihagyva: {channel_name} {local:%m-%d %H:%M} {title}: {desc}")
            continue
        if local.hour < NIGHT_END_HOUR and not live:
            continue
        ends = min(ends, begins + MAX_LENGTH)
        sport, home, away, label = info
        matches.append({
            "channel": channel_name, "sport": sport, "home": home, "away": away, "label": label,
            "day": local.strftime("%Y-%m-%d"), "time": f"{local.hour}:{local.minute:02d}",
            "start": int(begins.timestamp()), "end": int(ends.timestamp()),
        })
    return matches


def fetch_channel(name, sources, today):
    """A csatorna meccsei az első működő forrásból, vagy None."""
    for source, get in sources:
        try:
            programmes = get(today)
            # Üres vagy hiányos oldal ne írja felül a jó listát.
            covered = {p[0].astimezone(TZ).date() for p in programmes}
            missing = [str(d) for d in (today + timedelta(days=n) for n in range(DAYS)) if d not in covered]
            if missing:
                raise ValueError(f"nincs műsoradat: {', '.join(missing)}")
            matches = collect(name, programmes, today)
            print(f"{name} ({source}): {len(programmes)} műsor, {len(matches)} meccs")
            return matches
        except (OSError, ValueError) as e:
            print(f"::warning::{name}: a(z) {source} most nem jó ({e})")
    return None


def check(out):
    data = json.loads(out.read_text(encoding="utf-8"))
    now = datetime.now(TZ).timestamp()
    old = [f"{name}: {(now - at) / 86400:.1f} napos" for name, at in data["channels"].items()
           if now - at > WARN_AGE.total_seconds()]
    if old:
        raise SystemExit("HIBA: túl régi műsoradat: " + "; ".join(old))
    print("Minden csatorna adata elég friss.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=Path(__file__).resolve().parent.parent / "docs" / "matches.json")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    if args.check:
        return check(args.out)
    now = datetime.now(TZ)
    stamp = int(now.timestamp())
    saved = json.loads(args.out.read_text(encoding="utf-8")) if args.out.exists() else {"updated": 0, "matches": []}
    matches, channels = [], {}
    for name, sources in CHANNELS:
        found = fetch_channel(name, sources, now.date())
        if found is None:
            found = [m for m in saved["matches"] if m["channel"] == name and m["end"] > stamp]
            channels[name] = saved.get("channels", {}).get(name, saved["updated"])
            print(f"{name}: marad a legutóbb mentett {len(found)} meccs")
        else:
            channels[name] = stamp
        matches += found
    matches.sort(key=lambda m: (m["start"], m["channel"]))
    tmp = args.out.with_suffix(".tmp")
    tmp.write_text(json.dumps({"updated": stamp, "channels": channels, "matches": matches},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(args.out)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Futball- és kézilabdameccsek kigyűjtése a musor.tv heti műsorából.

Csak a Python alapkönyvtárát használja, AI-t és fizetős API-t nem.
Használat: python3 tools/fetch_matches.py [--out docs/matches.json]
"""
import argparse
import html
import json
import re
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Budapest")
CHANNELS = [("M4_SPORT", "M4 Sport"), ("SPORT1", "Sport 1"), ("SPORT2", "Sport 2")]
BASE = "https://musor.tv/heti/tvmusor"
DAYS = 7              # ennyi napot mutat az app
PAGE_DAYS = 5         # egy heti oldal ennyi napot tartalmaz
MAX_LENGTH = timedelta(hours=3)
NIGHT_END_HOUR = 6    # éjfél és 6 óra között csak az élő meccs marad

OTHER_SPORT = re.compile(
    r"futsal|kosár|röplabda|vízilabda|jégkorong|hoki|tenisz|strand|amerikai|rögbi|darts|nba|nfl|nhl", re.I)
HANDBALL = re.compile(r"kézilabda", re.I)
FOOTBALL = re.compile(
    r"labdarúg|futball|bank liga|nemzetek ligája|bajnokok ligája|európa[- ]liga|"
    r"konferencia[- ]?liga|magyar kupa|\buefa\b|\bfifa\b", re.I)
NOT_A_MATCH = re.compile(r"műsor|magazin|összefoglaló|stúdió|sorsolás|ez történt", re.I)
TEAMS = re.compile(r"^(.+?)\s+[-–]\s+(.+)$")
STAGE = re.compile(
    r"\s*[,(]?\s*\b((?:közép|elő|negyed|nyolcad)döntő|döntő|bronzmérkőzés|csoportmérkőzés)\)?$", re.I)
STAGE_ONLY = re.compile(r"döntő|bronzmérkőzés|helyért", re.I)


def clean(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment))).strip()


def download(url, tries=4):
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read().decode("utf-8", "replace")
        except OSError as e:
            if attempt == tries - 1:
                raise
            print(f"Újrapróbálom ({e}): {url}", file=sys.stderr)
            time.sleep(15 * (attempt + 1))


def parse_programmes(page):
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
    teams = TEAMS.match(STAGE.sub("", desc))
    if teams:
        return sport, teams[1].strip(), teams[2].strip(), ""
    if STAGE_ONLY.search(desc):
        return sport, "", "", desc
    return None


def collect(channel_name, programmes, today):
    starts = sorted(programmes)
    last_day = today + timedelta(days=DAYS)
    matches = []
    for i, begins in enumerate(starts):
        title, desc, live = programmes[begins]
        local = begins.astimezone(TZ)
        if not today <= local.date() < last_day:
            continue
        info = classify(title, desc)
        if not info:
            if TEAMS.match(desc):
                print(f"  kihagyva: {channel_name} {local:%m-%d %H:%M} {title}: {desc}", file=sys.stderr)
            continue
        if local.hour < NIGHT_END_HOUR and not live:
            continue
        ends = starts[i + 1] if i + 1 < len(starts) else begins + timedelta(hours=2)
        ends = min(ends, begins + MAX_LENGTH)
        sport, home, away, label = info
        matches.append({
            "channel": channel_name, "sport": sport, "home": home, "away": away, "label": label,
            "day": local.strftime("%Y-%m-%d"), "time": f"{local.hour}:{local.minute:02d}",
            "start": int(begins.timestamp()), "end": int(ends.timestamp()),
        })
    return matches


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=Path(__file__).resolve().parent.parent / "docs" / "matches.json")
    args = ap.parse_args()
    now = datetime.now(TZ)
    today = now.date()
    matches = []
    for code, name in CHANNELS:
        programmes = {}
        for offset in range(0, DAYS, PAGE_DAYS):
            day = today + timedelta(days=offset)
            programmes.update(parse_programmes(download(f"{BASE}/{code}/{day:%Y.%m.%d}")))
            time.sleep(1)
        # Üres vagy hiányos oldal ne írja felül a jó listát: inkább álljon le hibával.
        covered = {p.astimezone(TZ).date() for p in programmes}
        missing = [d for d in (today + timedelta(days=n) for n in range(DAYS)) if d not in covered]
        if missing:
            raise SystemExit(f"HIBA: {name}: nincs műsoradat ezekre a napokra: {', '.join(map(str, missing))}")
        found = collect(name, programmes, today)
        print(f"{name}: {len(programmes)} műsor, {len(found)} meccs")
        matches += found
    matches.sort(key=lambda m: (m["start"], m["channel"]))
    out = Path(args.out)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps({"updated": int(now.timestamp()), "matches": matches},
                              ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    tmp.replace(out)


if __name__ == "__main__":
    main()

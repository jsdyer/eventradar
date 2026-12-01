"""Collect Toronto Public Library branch program occurrences under OGL Toronto."""
import json
import re
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ZONE = ZoneInfo("America/Toronto")
FEED = "https://ckan0.cf.opendata.inter.prod-toronto.ca/dataset/fb343332-03cd-40b9-a1c8-c03a4a85ca1e/resource/aa5e1425-77f4-4cb4-a8ea-eb5ce7d4f34c/download/tpl-events-feed.json"
CATALOGUE = "https://open.toronto.ca/dataset/library-branch-programs-and-events-feed/"
LICENCE = "https://open.toronto.ca/open-data-license/"
BOOKING = "https://tpl.bibliocommons.com/events/"
WINDOW = 30


def labels(raw):
    return [val.strip() for val in raw.split(",") if val.strip() not in ("", "None")]


def collect(rows, checked_at, modified):
    if not isinstance(rows, list) or not rows:
        raise ValueError("The library feed must contain records")
    first = checked_at.astimezone(ZONE).date()
    last = first + timedelta(days=WINDOW-1)
    events = {}
    conflicts = 0
    for row in rows:
        uid = row["EventID"]
        if not re.fullmatch(r"[a-f0-9]{24}", uid):
            raise ValueError("Unexpected library event ID")
        start = datetime.fromisoformat(row["StartTime"])
        start = start.astimezone(ZONE) if start.tzinfo else start.replace(tzinfo=ZONE)
        end = datetime.fromisoformat(row["EndTime"]) if row["EndTime"] not in ("None", "", None) else None
        if end:
            end = end.astimezone(ZONE) if end.tzinfo else end.replace(tzinfo=ZONE)
        if not first <= start.date() <= last:
            continue
        if start.date().isoformat() != row["StartDateLocal"]:
            conflicts += 1
            continue
        # A repeated series is represented by dated occurrences. The feed can
        # duplicate one ID across branch labels, including closed-branch aliases.
        if uid not in events:
            raw_status = row["Status"].strip().lower()
            events[uid] = {
                "id": uid, "day": start.date().isoformat(), "title": row["Title"].strip(),
                "start": start.isoformat() if start.time() != datetime.min.time() else None,
                "end": end.isoformat() if end and end.date() == start.date() and end.time() > start.time() else None,
                "venues": [], "audiences": labels(row["Audiences"]), "languages": labels(row["Languages"]),
                "types": labels(row["EventTypes"]), "status": raw_status,
                "full": False, "registrationClosed": False,
            }
        event = events[uid]
        if event["day"] != start.date().isoformat():
            raise ValueError(f"Conflicting start date for {uid}")
        venue = row["LocationName"].strip()
        if venue and venue != 'None' and venue not in event["venues"]:
            event["venues"].append(venue)
        event["full"] |= any(str(row[k]).lower() == 'true' for k in ("IsFull","RegistrationIsFull"))
        event["registrationClosed"] |= str(row["RegistrationClosed"]).lower() == 'true'
    ordered = sorted(events.values(), key=lambda e: (e["day"], e["start"] or "", e["title"], e["id"]))
    meta = {"checked_at": checked_at.isoformat(timespec="seconds"), "source_modified": modified,
            "first": str(first), "last": str(last), "count": len(ordered), "ambiguous_rows": conflicts}
    return {"meta": meta, "events": ordered}


def save(path, data):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"))+"\n", encoding="utf-8")
    temporary.replace(path)


if __name__ == "__main__":
    with urlopen(Request(FEED, headers={"User-Agent":"CoolCode Event Radar (https://coolcode.ca/eventradar/)"}),timeout=90) as response:
        raw = response.read(32_000_001)
        if len(raw) > 32_000_000:
            raise ValueError("Unexpectedly large library feed")
        last_modified = response.headers.get("Last-Modified")
        modified = parsedate_to_datetime(last_modified).isoformat() if last_modified else None
    snapshot = collect(json.loads(raw), datetime.now(timezone.utc), modified)
    folder = ROOT / "web/data"
    folder.mkdir(exist_ok=True)
    save(folder/"toronto-library.json",snapshot)
    save(folder/"library-status.json",snapshot["meta"])
    print(snapshot["meta"])

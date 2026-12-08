import hashlib
import time
from datetime import datetime
from zoneinfo import ZoneInfo
import gspread
import os
from google.oauth2.service_account import Credentials

SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SPREADSHEET_ID = "1WKc2PzunUqT7YNXXbtvhyHCMWIx3ijehTAu6_gmxf5c"
EVENTS_TAB = "Events"

_cache = {"rows": None, "expires_at": 0.0}
CACHE_TTL = 60

CENTRAL_TZ = ZoneInfo("America/Chicago")

def now_central() -> datetime:
    return datetime.now(CENTRAL_TZ)

def timestamp_central() -> str:
    return now_central().strftime("%Y-%m-%d %H:%M:%S")

def get_google_creds(scopes):
    for candidate in (
        os.path.join(BASE_DIR, "data", "google_credentials.json"),
        os.path.join(BASE_DIR, "google_credentials.json"),
    ):
        if os.path.exists(candidate):
            return Credentials.from_service_account_file(candidate, scopes=scopes)

    raise FileNotFoundError("Google credentials file not found in data/ or project root.")

def get_events_worksheet():
    creds = get_google_creds(SCOPES)
    client = gspread.authorize(creds)
    sheet = client.open_by_key(SPREADSHEET_ID)
    return sheet.worksheet(EVENTS_TAB)


def build_event_key(title: str, event_date: str, url: str = "") -> str:
    raw = f"{title.strip().lower()}|{event_date.strip()}|{url.strip()}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:12]


def load_all_events(use_cache: bool = True) -> list[dict]:
    now = time.time()
    if use_cache and _cache["rows"] is not None and now < _cache["expires_at"]:
        return _cache["rows"]

    ws = get_events_worksheet()
    records = ws.get_all_records()
    events = []
    for row in records:
        title = str(row.get("Event Title", "")).strip()
        event_date = str(row.get("Event Date", "")).strip()
        url = str(row.get("URL", "")).strip()
        scraped_at = str(row.get("Scraped At", "")).strip()
        event_key = str(row.get("Event Key", "")).strip() or build_event_key(title, event_date, url)
        if title:
            events.append({
                "event_key": event_key,
                "title": title,
                "date": event_date,
                "url": url,
                "scraped_at": scraped_at,
            })

    _cache["rows"] = events
    _cache["expires_at"] = now + CACHE_TTL
    return events


def append_new_events(scraped_events: list[dict]) -> int:
    ws = get_events_worksheet()
    existing_records = ws.get_all_records()
    seen_keys = {
        str(r.get("Event Key", "")).strip()
        for r in existing_records
        if str(r.get("Event Key", "")).strip()
    }

    timestamp = timestamp_central()
    new_rows = []

    for item in scraped_events:
        title = str(item.get("title", "")).strip()
        event_date = str(item.get("date", "")).strip()
        url = str(item.get("url", "")).strip()
        if not title or not event_date:
            continue

        event_key = item.get("event_key") or build_event_key(title, event_date, url)
        if event_key not in seen_keys:
            seen_keys.add(event_key)
            new_rows.append([event_key, title, event_date, url, timestamp])

    if new_rows:
        ws.append_rows(new_rows, value_input_option="USER_ENTERED")
        _cache["rows"] = None

    return len(new_rows)
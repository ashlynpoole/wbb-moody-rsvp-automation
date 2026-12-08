import hashlib
import time
from datetime import datetime
import requests
from bs4 import BeautifulSoup

# Define the target website
TARGET_URL = "https://moodycenteratx.com/events/"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.8127.108 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}


def generate_event_id(title, date):
    """Creates a unique hash string based on title and date to prevent duplicates."""
    unique_string = f"{title.strip().lower()}_{date.strip().lower()}"
    return hashlib.md5(unique_string.encode("utf-8")).hexdigest()


def parse_ymd(raw_text: str, fmt: str = "%a, %b %d, %Y") -> str:
    try:
        return datetime.strptime(raw_text.strip(), fmt).strftime("%Y-%m-%d")
    except ValueError:
        return raw_text.strip()


def scrape_moody_events():
    """Fetches event cards from the main Moody Center events page."""
    all_scraped_events = []

    print(f"Fetching events from {TARGET_URL}")
    response = requests.get(TARGET_URL, headers=HEADERS, timeout=15)
    if response.status_code != 200:
        print(f"Error: Failed to fetch website data. Status code: {response.status_code}")
        return all_scraped_events

    soup = BeautifulSoup(response.text, "html.parser")
    event_cards = soup.find_all(
        "div",
        class_="usheru-ajax-filter-widget__item usheru-ajax-filter-widget__item--standard",
    )

    if not event_cards:
        print("🏁 No event cards found on the events page. Scraping complete!")
        return all_scraped_events

    print(f"Found {len(event_cards)} events.")

    for card in event_cards:
        try:
            # Grab the event date
            date_el = card.find("span", class_="date")
            date_text = date_el.get_text(strip=True) if date_el else "Unknown Date"

            # Grab the event title
            matches = card.find_all("p", class_="elementor-heading-title elementor-size-default")
            title_text = matches[0].get_text(strip=True) if matches else "Unknown Event"
            subtitle_text = matches[1].get_text(strip=True) if len(matches) > 1 else ""

            # Combine title and subtitle if subtitle exists
            if subtitle_text:
                title_text = f"{title_text} - {subtitle_text}"

            link_el = card.find(
                "a",
                class_="elementor-element elementor-element-4990928 e-con-full top_wrapper e-flex e-con e-child",
                href=True,
            )
            detail_url = link_el["href"] if link_el else ""

            full_date_text = date_text  # fallback to card date like "Dec 09"

            if detail_url:
                detail_resp = requests.get(detail_url, headers=HEADERS, timeout=15)
                if detail_resp.status_code == 200:
                    detail_soup = BeautifulSoup(detail_resp.text, "html.parser")

                    full_date_el = detail_soup.find("span", class_="date")
                    if full_date_el:
                        full_date_text = parse_ymd(full_date_el.get_text(strip=True))

            # Ignore placeholder elements and basketball games
            if (
                title_text != "Unknown Event"
                and "texas mbb" not in title_text.lower()
                and "texas wbb" not in title_text.lower()
            ):
                all_scraped_events.append({
                    "event_key": generate_event_id(title_text, full_date_text),
                    "title": title_text,
                    "date": full_date_text,
                    "url": detail_url,
                })
        except Exception:
            pass

        time.sleep(0.5)

    return all_scraped_events


def process_new_events():
    """Runs the scraper and appends brand new events to the Google Sheets Events tab."""
    scraped_items = scrape_moody_events()
    if not scraped_items:
        return []

    # Build a lookup of items by key so we can print the newly added ones cleanly
    items_by_key = {item["event_key"]: item for item in scraped_items}

    # Fetch existing keys before appending so we know which exact items were newly added
    from events_sheets import load_all_events
    existing_keys = {ev["event_key"] for ev in load_all_events(use_cache=False)}

    from events_sheets import append_new_events
    added_count = append_new_events(scraped_items)
    if added_count == 0:
        return []

    new_events_found = [
        item for key, item in items_by_key.items() if key not in existing_keys
    ]
    return new_events_found


if __name__ == "__main__":
    new_discoveries = process_new_events()

    if new_discoveries:
        print(f"\n🎉 Success! Found {len(new_discoveries)} brand new events:")
        for idx, ev in enumerate(new_discoveries, start=1):
            print(f" {idx}. {ev['title']} — ({ev['date']})")
    else:
        print("\nChecked successfully. Everything matches your Google Sheets Events tab.")
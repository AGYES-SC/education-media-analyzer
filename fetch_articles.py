import csv
import datetime
import time

import requests

GDELT_URL = "https://api.gdeltproject.org/api/v2/doc/doc"

QUERIES = [
    "school funding",
    "underfunded schools",
    "education budget cuts",
]

START_DATE = datetime.date(2020, 1, 1)
END_DATE = datetime.date(2024, 12, 31)
OUTPUT_FILE = "articles.csv"
MAX_RECORDS = 250  # GDELT hard limit per request


def month_ranges(start: datetime.date, end: datetime.date):
    """Yield (start, end) pairs for each calendar month in the range."""
    current = start.replace(day=1)
    while current <= end:
        month_end = (current.replace(day=28) + datetime.timedelta(days=4)).replace(day=1) - datetime.timedelta(days=1)
        yield max(current, start), min(month_end, end)
        current = month_end + datetime.timedelta(days=1)


def gdelt_datetime(d: datetime.date, end_of_day: bool = False) -> str:
    time_part = "235959" if end_of_day else "000000"
    return d.strftime("%Y%m%d") + time_part


def fetch_articles(query: str, start: datetime.date, end: datetime.date) -> list[dict]:
    params = {
        "query": query,
        "mode": "ArtList",
        "startdatetime": gdelt_datetime(start),
        "enddatetime": gdelt_datetime(end, end_of_day=True),
        "maxrecords": MAX_RECORDS,
        "sort": "DateDesc",
        "format": "json",
    }
    try:
        r = requests.get(GDELT_URL, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        return data.get("articles") or []
    except requests.exceptions.HTTPError as e:
        print(f"    HTTP error {e.response.status_code} for '{query}' {start}–{end}")
        return []
    except Exception as e:
        print(f"    Error fetching '{query}' {start}–{end}: {e}")
        return []


def parse_gdelt_date(seendate: str) -> str:
    """Convert '20200115T120000Z' to '2020-01-15'."""
    try:
        return datetime.datetime.strptime(seendate, "%Y%m%dT%H%M%SZ").date().isoformat()
    except (ValueError, TypeError):
        return seendate


def main():
    seen_urls = set()
    all_rows = []

    for query in QUERIES:
        print(f"\nSearching for: '{query}'")
        query_total = 0

        for month_start, month_end in month_ranges(START_DATE, END_DATE):
            print(f"  {month_start} – {month_end} ...", end=" ", flush=True)
            articles = fetch_articles(query, month_start, month_end)

            new_count = 0
            for article in articles:
                url = article.get("url", "")
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                all_rows.append({
                    "title": article.get("title", ""),
                    "url": url,
                    "date": parse_gdelt_date(article.get("seendate", "")),
                    "outlet": article.get("domain", ""),
                })
                new_count += 1

            query_total += new_count
            print(f"{new_count} new articles")
            time.sleep(0.5)  # be polite to the API

        print(f"  Subtotal for '{query}': {query_total}")

    print(f"\nWriting {len(all_rows)} unique articles to {OUTPUT_FILE}")
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["title", "url", "date", "outlet"])
        writer.writeheader()
        writer.writerows(all_rows)

    print("Done.")


if __name__ == "__main__":
    main()

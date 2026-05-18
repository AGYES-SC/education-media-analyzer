import csv
import datetime
import os
import time

from dotenv import load_dotenv
from mediacloud.api import SearchApi

load_dotenv()

API_KEY = os.getenv("MEDIACLOUD_API_KEY")
if not API_KEY:
    raise ValueError("MEDIACLOUD_API_KEY not found in .env file")

QUERIES = [
    "school funding",
    "underfunded schools",
    "education budget cuts",
]

START_DATE = datetime.date(2020, 1, 1)
END_DATE = datetime.date(2024, 12, 31)
OUTPUT_FILE = "articles.csv"
PAGE_SIZE = 1000


def fetch_all_stories(client: SearchApi, query: str) -> list[dict]:
    stories = []
    pagination_token = None
    page = 1

    while True:
        print(f"  Fetching page {page} for query: '{query}'")
        results, pagination_token = client.story_list(
            query=query,
            start_date=START_DATE,
            end_date=END_DATE,
            expanded=True,
            pagination_token=pagination_token,
            page_size=PAGE_SIZE,
        )
        stories.extend(results)
        print(f"    Got {len(results)} stories (total so far: {len(stories)})")

        if not pagination_token:
            break

        page += 1
        time.sleep(0.5)

    return stories


def main():
    client = SearchApi(API_KEY)

    seen_ids = set()
    all_rows = []

    for query in QUERIES:
        print(f"\nSearching for: '{query}'")
        stories = fetch_all_stories(client, query)

        for story in stories:
            story_id = story.get("id")
            if story_id in seen_ids:
                continue
            seen_ids.add(story_id)

            publish_date = story.get("publish_date")
            date_str = publish_date.isoformat() if publish_date else ""

            all_rows.append({
                "title": story.get("title", ""),
                "url": story.get("url", ""),
                "date": date_str,
                "outlet": story.get("media_name", ""),
            })

    print(f"\nWriting {len(all_rows)} unique articles to {OUTPUT_FILE}")
    with open(OUTPUT_FILE, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["title", "url", "date", "outlet"])
        writer.writeheader()
        writer.writerows(all_rows)

    print("Done.")


if __name__ == "__main__":
    main()

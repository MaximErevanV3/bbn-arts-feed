import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

AUTHORS = ["MeekDeer1805"]

MIRRORS = [
    "https://nitter.jaydenha.uk",
    "https://nitter.meowing.monster",
    "https://nitter.pp.ua",
    "https://nitter.kareem.one",
    "https://nitter.netbub.com",
    "https://xcopy.uk",
    "https://shitter.privacy2026.st",
    "https://shi.meowing.de",
    "https://nitter.mie.foundation",
    "https://nitter.xitter.cc",
    "https://xnologin.com",
    "https://nitter.privacyredirect.com",
    "https://nuku.trabun.org",
    "https://nitter.catsarch.com",
    "https://nitter.tiekoetter.com",
    "https://nitter.mizuki.st",
    "https://nitter.r4fo.com",
    "https://nitter.ip6arpa.uk",
    "https://lightbrd.com",
    "https://nitter.space",
    "https://xcancel.com",
    "https://nitter.poast.org",
    "https://nitter.privacydev.net",
]

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

REQUEST_TIMEOUT = 10

ARTS_FILE = "arts.json"

CREATOR_TAG = "{http://purl.org/dc/elements/1.1/}creator"

STATUS_LINK_PATTERN = re.compile(r"/([^/]+)/status/(\d+)")
BARE_ID_PATTERN = re.compile(r"^\d{5,}$")

HTML_ENTITIES = [
    ("&nbsp;", " "),
    ("&quot;", '"'),
    ("&#39;", "'"),
    ("&apos;", "'"),
    ("&lt;", "<"),
    ("&gt;", ">"),
    ("&amp;", "&"),
]


def clean_text(text):
    text = re.sub(r"<[^>]+>", " ", text or "")
    for entity, value in HTML_ENTITIES:
        text = text.replace(entity, value)
    return re.sub(r"\s+", " ", text).strip()


def format_date(raw):
    raw = (raw or "").strip()
    if not raw:
        return ""
    for date_format in ("%a, %d %b %Y %H:%M:%S %Z", "%a, %d %b %Y %H:%M:%S %z"):
        try:
            parsed = datetime.strptime(raw, date_format)
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return raw


def fetch_items(author):
    for mirror in MIRRORS:
        feed_url = f"{mirror}/{author}/rss"
        try:
            request = urllib.request.Request(
                feed_url,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": "application/rss+xml, application/xml, text/xml, */*",
                    "Accept-Language": "en-US,en;q=0.5",
                },
            )
            with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
                body = response.read()
            root = ET.fromstring(body)
        except Exception:
            print(f"mirror unavailable: {mirror}")
            continue
        items = root.findall(".//item")
        if not items:
            print(f"no posts on mirror: {mirror}")
            continue
        print(f"fetched {len(items)} posts for @{author} from {mirror}")
        return items
    print(f"all mirrors failed for @{author}")
    return []


def build_record(item, author):
    link = (item.findtext("link") or "").strip()
    guid = (item.findtext("guid") or "").strip()
    link_match = STATUS_LINK_PATTERN.search(link)
    guid_match = STATUS_LINK_PATTERN.search(guid)
    status_id = ""
    link_user = ""
    if link_match:
        link_user = link_match.group(1)
        status_id = link_match.group(2)
    elif guid_match:
        status_id = guid_match.group(2)
    elif BARE_ID_PATTERN.match(guid):
        status_id = guid
    if not status_id:
        return None
    title = clean_text(item.findtext("title") or "")
    if title.startswith("RT by @") or title.startswith("R to @"):
        return None
    creator = (item.findtext(CREATOR_TAG) or "").strip().lstrip("@").lower()
    if creator and creator != author.lower():
        return None
    if link_user and link_user.lower() != author.lower():
        return None
    description = item.findtext("description") or ""
    if "<img" not in description and "&lt;img" not in description:
        return None
    if title.startswith("Pinned: "):
        title = title[len("Pinned: "):].strip()
    if not title:
        title = "Art"
    return {
        "id": status_id,
        "author": author,
        "title": title,
        "url": f"https://x.com/{author}/status/{status_id}",
        "created_at": format_date(item.findtext("pubDate")),
    }


def load_arts(path):
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return []
    arts = data.get("arts") if isinstance(data, dict) else data
    if not isinstance(arts, list):
        return []
    records = []
    for art in arts:
        if not isinstance(art, dict):
            continue
        art_id = str(art.get("id", "")).strip()
        if not art_id:
            continue
        art["id"] = art_id
        records.append(art)
    return records


def save_arts(path, records):
    with open(path, "w", encoding="utf-8") as handle:
        json.dump({"arts": records}, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def main():
    existing = load_arts(ARTS_FILE)
    known_ids = {record["id"] for record in existing}
    fresh = []
    for author in AUTHORS:
        for item in fetch_items(author):
            record = build_record(item, author)
            if record is None or record["id"] in known_ids:
                continue
            known_ids.add(record["id"])
            fresh.append(record)
    if not fresh:
        if not os.path.exists(ARTS_FILE):
            save_arts(ARTS_FILE, existing)
        print(f"no new posts, {len(existing)} records kept")
        return
    fresh.sort(key=lambda record: record["created_at"], reverse=True)
    merged = fresh + existing
    save_arts(ARTS_FILE, merged)
    print(f"added {len(fresh)} new posts, {len(merged)} total")


if __name__ == "__main__":
    main()

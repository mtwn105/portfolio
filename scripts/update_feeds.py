#!/usr/bin/env python3
"""Refresh the "Latest writing & videos" block in index.html from RSS feeds.

Usage:
    python3 scripts/update_feeds.py

Only depends on the Python standard library. Failed feeds retain their existing
content while successful feeds are refreshed.
"""

from __future__ import annotations

import html
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
MAX_ITEMS = 3

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0 Safari/537.36"
    ),
    "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml, */*",
}

ATOM_NS = {"a": "http://www.w3.org/2005/Atom"}
YT_NS = "http://www.youtube.com/xml/schemas/2015"

FEEDS = [
    {
        "key": "medium",
        "label": "Medium",
        "icon": "medium",
        "url": "https://medium.com/feed/@mtwn105",
        "profile": "https://medium.com/@mtwn105",
        "more": "All posts",
    },
    {
        "key": "devto",
        "label": "Dev.to",
        "icon": "devdotto",
        "url": "https://dev.to/feed/mtwn105",
        "profile": "https://dev.to/mtwn105",
        "more": "All posts",
    },
    {
        "key": "blog",
        "label": "Blog",
        "icon": "pen",
        "url": "https://blog.amitwani.dev/rss.xml",
        "profile": "https://blog.amitwani.dev",
        "more": "All posts",
    },
    {
        "key": "youtube",
        "label": "YouTube",
        "icon": "youtube",
        "url": "https://www.youtube.com/feeds/videos.xml?channel_id=UCPV2VEOaixGCyYIthfjtMOg",
        "profile": "https://www.youtube.com/@AmitWani",
        "more": "All videos",
        "video": True,
    },
]


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=30) as response:
        return response.read()


def parse_date(value: str) -> datetime | None:
    value = (value or "").strip()
    if not value:
        return None
    try:
        if re.match(r"^\d{4}-\d{2}-\d{2}", value):
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except (ValueError, TypeError, OverflowError):
        return None


def clean_title(value: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(value or "")).strip()


def strip_tracking(link: str) -> str:
    # Medium RSS appends a source query string; keep canonical post URLs clean.
    if link.startswith("https://medium.com/") and "?source=" in link:
        link = link.split("?source=", 1)[0]
    return link


def parse_feed(data: bytes, video: bool = False) -> list[dict]:
    root = ET.fromstring(data)
    items: list[dict] = []

    def add(title: str, link: str, date_value: str, video_id: str = "") -> None:
        title = clean_title(title)
        link = (link or "").strip()
        if not title or not link:
            return
        published = parse_date(date_value)
        items.append(
            {
                "title": title,
                "link": strip_tracking(link),
                "published": published,
                "video_id": video_id,
            }
        )

    if root.tag.endswith("feed"):
        for entry in root.findall("a:entry", ATOM_NS):
            link_el = entry.find("a:link[@rel='alternate']", ATOM_NS)
            if link_el is None:
                link_el = entry.find("a:link", ATOM_NS)
            link = link_el.get("href", "") if link_el is not None else ""
            title = entry.findtext("a:title", default="", namespaces=ATOM_NS)
            date_value = (
                entry.findtext("a:published", default="", namespaces=ATOM_NS)
                or entry.findtext("a:updated", default="", namespaces=ATOM_NS)
            )
            video_id = entry.findtext(f"{{{YT_NS}}}videoId", default="")
            if video and not video_id:
                match = re.search(r"[?&]v=([\w-]+)", link)
                video_id = match.group(1) if match else ""
            add(title, link, date_value, video_id)
    else:
        channel = root.find("channel")
        if channel is None:
            return []
        for item in channel.findall("item"):
            add(
                item.findtext("title", default=""),
                item.findtext("link", default=""),
                item.findtext("pubDate", default="")
                or item.findtext("{http://purl.org/dc/elements/1.1/}date", default=""),
            )

    items.sort(
        key=lambda x: x["published"].timestamp() if x["published"] else 0,
        reverse=True,
    )
    return items[:MAX_ITEMS]


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def render_item(item: dict, video: bool) -> str:
    title = esc(item["title"])
    link = esc(item["link"])
    dt = item["published"]
    display_date = dt.strftime("%b %-d, %Y") if dt else ""
    iso_date = dt.strftime("%Y-%m-%d") if dt else ""
    time_html = f'<time datetime="{iso_date}">{display_date}</time>' if display_date else ""

    if video and item.get("video_id"):
        vid = esc(item["video_id"])
        return (
            '        <li>\n'
            f'          <a class="feed-video" href="{link}" target="_blank" rel="noopener">\n'
            f'            <img class="feed-thumb" src="https://i.ytimg.com/vi/{vid}/mqdefault.jpg" alt="" width="320" height="180" loading="lazy" />\n'
            '            <span class="feed-video-body">\n'
            f'              <span class="feed-title">{title}</span>\n'
            f'              {time_html}\n'
            '            </span>\n'
            '          </a>\n'
            '        </li>\n'
        )
    return (
        '        <li>\n'
        f'          <a class="feed-item" href="{link}" target="_blank" rel="noopener">\n'
        f'            <span class="feed-title">{title}</span>\n'
        f'            {time_html}\n'
        '          </a>\n'
        '        </li>\n'
    )


def render_card(feed: dict, items: list[dict]) -> str:
    video = bool(feed.get("video"))
    card_class = "feed-card feed-card--video" if video else "feed-card"
    list_class = "feed-list feed-list--video" if video else "feed-list"
    body = "".join(render_item(item, video) for item in items)
    return (
        f'      <article class="{card_class}">\n'
        '        <div class="feed-head">\n'
        f'          <h3 class="feed-source"><span class="icon icon-{feed["icon"]}" aria-hidden="true"></span>{esc(feed["label"])}</h3>\n'
        f'          <a class="feed-more" href="{esc(feed["profile"])}" target="_blank" rel="noopener">{esc(feed["more"])} <span aria-hidden="true">↗</span></a>\n'
        '        </div>\n'
        f'        <ul class="{list_class}">\n'
        f'{body}'
        '        </ul>\n'
        '      </article>\n'
    )


def main() -> int:
    page = INDEX.read_text(encoding="utf-8")
    pattern = re.compile(r"(<!-- LATEST:START -->).*?(<!-- LATEST:END -->)", re.DOTALL)
    current = pattern.search(page)
    if not current:
        print("LATEST markers not found in index.html", file=sys.stderr)
        return 1

    existing_cards = re.findall(r'      <article class="feed-card[^"]*">.*?</article>\n', current.group(), re.DOTALL)
    cards = []
    successful = 0
    for feed in FEEDS:
        try:
            items = parse_feed(fetch(feed["url"]), video=bool(feed.get("video")))
            if not items:
                raise ValueError("returned no usable entries")
        except Exception as exc:
            print(f"[{feed['label']}] failed: {exc}; retaining previous entries", file=sys.stderr)
            previous = next((card for card in existing_cards if f'href="{esc(feed["profile"])}"' in card), None)
            if previous is None:
                print("No existing card to retain", file=sys.stderr)
                return 1
            cards.append(previous)
            continue
        cards.append(render_card(feed, items))
        successful += 1
        print(f"[{feed['label']}] {len(items)} items")

    if not successful:
        print("All feeds failed; no changes made", file=sys.stderr)
        return 1

    block = '      <div class="feed-grid">\n' + "".join(cards) + "      </div>"
    updated = pattern.sub(lambda m: f"{m.group(1)}\n{block}\n      {m.group(2)}", page)
    if updated != page:
        INDEX.write_text(updated, encoding="utf-8")
        print("Updated index.html")
    else:
        print("No changes needed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

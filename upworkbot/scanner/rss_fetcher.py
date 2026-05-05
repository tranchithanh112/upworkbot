import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

import aiohttp
import feedparser


@dataclass
class RawJob:
    title: str
    description: str
    url: str
    budget: float | None = None
    budget_type: str | None = None
    category: str | None = None
    skills: list[str] = field(default_factory=list)
    client_country: str | None = None
    posted_at: str | None = None


def _parse_budget(text: str) -> tuple[float | None, str | None]:
    fixed = re.search(r"Budget</b>:\s*\$([0-9,]+(?:\.\d+)?)", text)
    if fixed:
        return float(fixed.group(1).replace(",", "")), "fixed"
    hourly = re.search(
        r"Hourly Range</b>:\s*\$([0-9,]+(?:\.\d+)?)\s*-\s*\$([0-9,]+(?:\.\d+)?)",
        text,
    )
    if hourly:
        low = float(hourly.group(1).replace(",", ""))
        high = float(hourly.group(2).replace(",", ""))
        return (low + high) / 2, "hourly"
    return None, None


def _parse_skills(text: str) -> list[str]:
    match = re.search(r"Skills</b>:\s*(.+?)(?:<br|$)", text)
    if not match:
        return []
    raw = re.sub(r"<[^>]+>", "", match.group(1))
    return [s.strip() for s in raw.split(",") if s.strip()]


def _parse_country(text: str) -> str | None:
    match = re.search(r"Country</b>:\s*([^<\n]+)", text)
    return match.group(1).strip() if match else None


def _parse_category(text: str) -> str | None:
    match = re.search(r"Category</b>:\s*([^<\n]+)", text)
    return match.group(1).strip() if match else None


def _clean_description(text: str) -> str:
    desc = re.split(r"<b>Hourly Range|<b>Budget|<b>Posted On|<b>Skills|<b>Country|<b>Category", text)[0]
    desc = re.sub(r"<[^>]+>", "", desc)
    return desc.strip()


def parse_entry(entry: dict) -> RawJob:
    summary = entry.get("summary", "")
    budget, budget_type = _parse_budget(summary)
    published = entry.get("published")
    if published:
        try:
            dt = datetime.strptime(published, "%a, %d %b %Y %H:%M:%S %z")
            published = dt.astimezone(timezone.utc).isoformat()
        except ValueError:
            pass

    return RawJob(
        title=entry.get("title", ""),
        description=_clean_description(summary),
        url=entry.get("link", ""),
        budget=budget,
        budget_type=budget_type,
        category=_parse_category(summary),
        skills=_parse_skills(summary),
        client_country=_parse_country(summary),
        posted_at=published,
    )


async def fetch_feed(session: aiohttp.ClientSession, url: str) -> list[RawJob]:
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            text = await resp.text()
    except (aiohttp.ClientError, TimeoutError):
        return []

    feed = feedparser.parse(text)
    return [parse_entry(e) for e in feed.entries]


async def fetch_all_feeds(feed_urls: list[str]) -> list[RawJob]:
    seen_urls: set[str] = set()
    jobs: list[RawJob] = []

    async with aiohttp.ClientSession() as session:
        for url in feed_urls:
            for job in await fetch_feed(session, url):
                if job.url and job.url not in seen_urls:
                    seen_urls.add(job.url)
                    jobs.append(job)

    return jobs

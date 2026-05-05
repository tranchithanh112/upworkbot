from datetime import datetime, timedelta, timezone

from upworkbot.db.repository import JobRepository
from upworkbot.scanner.rss_fetcher import RawJob

HOURLY_MIN_HOURS = 10


def passes_budget(job: RawJob, min_budget: float) -> bool:
    if job.budget is None:
        return False
    if job.budget_type == "hourly":
        return job.budget * HOURLY_MIN_HOURS >= min_budget
    return job.budget >= min_budget


def passes_keywords(job: RawJob, keywords: list[str]) -> bool:
    text = f"{job.title} {job.description}".lower()
    return any(kw.lower() in text for kw in keywords)


def passes_recency(job: RawJob, max_age_hours: int = 24) -> bool:
    if not job.posted_at:
        return True
    try:
        posted = datetime.fromisoformat(job.posted_at)
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        return posted >= cutoff
    except ValueError:
        return True


async def filter_jobs(
    jobs: list[RawJob],
    repo: JobRepository,
    min_budget: float,
    keywords: list[str],
) -> list[RawJob]:
    result = []
    for job in jobs:
        if await repo.job_exists(job.url):
            continue
        if not passes_budget(job, min_budget):
            continue
        if not passes_keywords(job, keywords):
            continue
        if not passes_recency(job):
            continue
        result.append(job)
    return result

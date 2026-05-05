import pytest
import pytest_asyncio

from upworkbot.db.repository import JobRepository
from upworkbot.scanner.filters import (
    filter_jobs,
    passes_budget,
    passes_keywords,
    passes_recency,
)
from upworkbot.scanner.rss_fetcher import RawJob


def _job(**kwargs) -> RawJob:
    defaults = {
        "title": "Write a blog post",
        "description": "Need content writer for SEO blog",
        "url": "https://upwork.com/jobs/test",
        "budget": 100.0,
        "budget_type": "fixed",
    }
    defaults.update(kwargs)
    return RawJob(**defaults)


class TestPassesBudget:
    def test_fixed_above_min(self):
        assert passes_budget(_job(budget=100, budget_type="fixed"), 50) is True

    def test_fixed_below_min(self):
        assert passes_budget(_job(budget=30, budget_type="fixed"), 50) is False

    def test_fixed_exact_min(self):
        assert passes_budget(_job(budget=50, budget_type="fixed"), 50) is True

    def test_hourly_above_min(self):
        assert passes_budget(_job(budget=10, budget_type="hourly"), 50) is True

    def test_hourly_below_min(self):
        assert passes_budget(_job(budget=3, budget_type="hourly"), 50) is False

    def test_no_budget(self):
        assert passes_budget(_job(budget=None), 50) is False


class TestPassesKeywords:
    def test_keyword_in_title(self):
        assert passes_keywords(_job(title="Content Writing Job", description=""), ["writing"]) is True

    def test_keyword_in_description(self):
        assert passes_keywords(_job(title="Job", description="Need blog writer"), ["blog"]) is True

    def test_no_keyword_match(self):
        assert passes_keywords(_job(title="Design logo", description="Logo design"), ["writing"]) is False

    def test_case_insensitive(self):
        assert passes_keywords(_job(title="SEO Content"), ["seo"]) is True


class TestPassesRecency:
    def test_no_date_passes(self):
        assert passes_recency(_job(posted_at=None)) is True

    def test_recent_passes(self):
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat()
        assert passes_recency(_job(posted_at=now)) is True

    def test_old_fails(self):
        from datetime import datetime, timedelta, timezone
        old = (datetime.now(timezone.utc) - timedelta(hours=48)).isoformat()
        assert passes_recency(_job(posted_at=old)) is False


@pytest_asyncio.fixture
async def repo():
    r = JobRepository(":memory:")
    await r.init()
    yield r
    await r.close()


@pytest.mark.asyncio
class TestFilterJobs:
    async def test_filters_all_criteria(self, repo: JobRepository):
        jobs = [
            _job(url="https://upwork.com/1", budget=100),
            _job(url="https://upwork.com/2", budget=30),
            _job(url="https://upwork.com/3", budget=200, title="Design logo", description="Logo"),
        ]
        result = await filter_jobs(jobs, repo, min_budget=50, keywords=["writing", "content", "blog", "SEO"])
        assert len(result) == 1
        assert result[0].url == "https://upwork.com/1"

    async def test_skips_existing_jobs(self, repo: JobRepository):
        await repo.create_job(
            upwork_url="https://upwork.com/existing",
            title="Old job",
            description="Already seen",
        )
        jobs = [_job(url="https://upwork.com/existing", budget=100)]
        result = await filter_jobs(jobs, repo, min_budget=50, keywords=["writing"])
        assert len(result) == 0

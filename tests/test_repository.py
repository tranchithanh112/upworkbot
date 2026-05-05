import pytest
import pytest_asyncio

from upworkbot.db.repository import JobRepository
from upworkbot.state import JobState


@pytest_asyncio.fixture
async def repo():
    r = JobRepository(":memory:")
    await r.init()
    yield r
    await r.close()


@pytest.mark.asyncio
class TestJobRepository:
    async def test_create_and_get_job(self, repo: JobRepository):
        job_id = await repo.create_job(
            upwork_url="https://upwork.com/jobs/1",
            title="Write blog post",
            description="Need a 1000 word blog post",
            budget=100.0,
            budget_type="fixed",
        )
        job = await repo.get_job(job_id)
        assert job is not None
        assert job["title"] == "Write blog post"
        assert job["state"] == "new"
        assert job["budget"] == 100.0

    async def test_job_exists(self, repo: JobRepository):
        url = "https://upwork.com/jobs/2"
        assert await repo.job_exists(url) is False
        await repo.create_job(
            upwork_url=url, title="Test", description="Test desc"
        )
        assert await repo.job_exists(url) is True

    async def test_duplicate_url_raises(self, repo: JobRepository):
        url = "https://upwork.com/jobs/3"
        await repo.create_job(upwork_url=url, title="A", description="A")
        with pytest.raises(Exception):
            await repo.create_job(upwork_url=url, title="B", description="B")

    async def test_update_state_valid(self, repo: JobRepository):
        job_id = await repo.create_job(
            upwork_url="https://upwork.com/jobs/4",
            title="Test",
            description="Test",
        )
        await repo.update_state(job_id, JobState.PROPOSAL_GENERATED)
        job = await repo.get_job(job_id)
        assert job["state"] == "proposal_generated"

    async def test_update_state_invalid_raises(self, repo: JobRepository):
        job_id = await repo.create_job(
            upwork_url="https://upwork.com/jobs/5",
            title="Test",
            description="Test",
        )
        with pytest.raises(ValueError, match="Invalid transition"):
            await repo.update_state(job_id, JobState.DONE)

    async def test_update_state_nonexistent_raises(self, repo: JobRepository):
        with pytest.raises(ValueError, match="not found"):
            await repo.update_state("nonexistent-id", JobState.PROPOSAL_GENERATED)

    async def test_get_jobs_by_state(self, repo: JobRepository):
        await repo.create_job(
            upwork_url="https://upwork.com/jobs/6",
            title="Job A",
            description="Desc",
        )
        await repo.create_job(
            upwork_url="https://upwork.com/jobs/7",
            title="Job B",
            description="Desc",
        )
        jobs = await repo.get_jobs_by_state(JobState.NEW)
        assert len(jobs) == 2

    async def test_update_job_fields(self, repo: JobRepository):
        job_id = await repo.create_job(
            upwork_url="https://upwork.com/jobs/8",
            title="Test",
            description="Test",
        )
        await repo.update_job(job_id, proposal="Great proposal", bid_amount=75.0)
        job = await repo.get_job(job_id)
        assert job["proposal"] == "Great proposal"
        assert job["bid_amount"] == 75.0

    async def test_log_scan(self, repo: JobRepository):
        await repo.log_scan(jobs_found=50, jobs_matched=10, jobs_new=5)
        cursor = await repo.db.execute("SELECT * FROM scan_log")
        rows = await cursor.fetchall()
        assert len(rows) == 1
        row = dict(rows[0])
        assert row["jobs_found"] == 50
        assert row["jobs_new"] == 5

    async def test_get_recent_jobs(self, repo: JobRepository):
        for i in range(5):
            await repo.create_job(
                upwork_url=f"https://upwork.com/jobs/recent-{i}",
                title=f"Job {i}",
                description="Desc",
            )
        jobs = await repo.get_recent_jobs(limit=3)
        assert len(jobs) == 3

    async def test_full_state_flow(self, repo: JobRepository):
        job_id = await repo.create_job(
            upwork_url="https://upwork.com/jobs/flow",
            title="Full flow",
            description="Test full state machine",
        )
        flow = [
            JobState.PROPOSAL_GENERATED,
            JobState.SENT_TO_USER,
            JobState.USER_APPROVED,
            JobState.PROPOSAL_PAGE_OPENED,
            JobState.WAITING_ACCEPTANCE,
            JobState.CLIENT_ACCEPTED,
            JobState.DELIVERABLE_GENERATED,
            JobState.DELIVERABLE_SENT,
            JobState.DELIVERABLE_APPROVED,
            JobState.DELIVERY_PAGE_OPENED,
            JobState.DONE,
        ]
        for state in flow:
            await repo.update_state(job_id, state)

        job = await repo.get_job(job_id)
        assert job["state"] == "done"

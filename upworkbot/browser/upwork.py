import logging
from pathlib import Path

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

logger = logging.getLogger(__name__)


class UpworkBrowser:
    def __init__(self, data_dir: str):
        self._data_dir = Path(data_dir).expanduser()
        self._data_dir.mkdir(parents=True, exist_ok=True)
        self._playwright = None
        self._browser: Browser | None = None
        self._context: BrowserContext | None = None

    async def start(self) -> None:
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=False)
        self._context = await self._browser.new_context(
            storage_state=self._state_path if self._state_path.exists() else None,
            viewport={"width": 1280, "height": 900},
        )

    async def stop(self) -> None:
        if self._context:
            await self._context.storage_state(path=str(self._state_path))
            await self._context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    @property
    def _state_path(self) -> Path:
        return self._data_dir / "state.json"

    async def _new_page(self) -> Page:
        if not self._context:
            await self.start()
        assert self._context is not None
        return await self._context.new_page()

    async def ensure_logged_in(self) -> bool:
        page = await self._new_page()
        try:
            await page.goto("https://www.upwork.com/nx/find-work/", wait_until="domcontentloaded", timeout=15000)
            if "/login" in page.url or "/ab/account-security/login" in page.url:
                logger.warning("Not logged in to Upwork. Please log in manually in the opened browser.")
                return False
            if self._context:
                await self._context.storage_state(path=str(self._state_path))
            return True
        except Exception as e:
            logger.error("Login check failed: %s", e)
            return False
        finally:
            await page.close()

    async def open_proposal_page(self, job_url: str, proposal_text: str, bid_amount: float) -> None:
        page = await self._new_page()
        try:
            await page.goto(job_url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(2000)

            submit_btn = page.locator('button:has-text("Submit a Proposal"), a:has-text("Submit a Proposal"), a:has-text("Apply Now")')
            if await submit_btn.count() > 0:
                await submit_btn.first.click()
                await page.wait_for_timeout(3000)

            cover_letter = page.locator('textarea[aria-label*="Cover Letter"], textarea[placeholder*="cover letter"], #cover_letter, textarea.up-textarea')
            if await cover_letter.count() > 0:
                await cover_letter.first.fill(proposal_text)

            bid_input = page.locator('input[aria-label*="bid"], input[aria-label*="rate"], input[name*="amount"], input[name*="rate"]')
            if await bid_input.count() > 0:
                await bid_input.first.fill(str(bid_amount))

            logger.info("Proposal page ready for job: %s. Review and click Submit.", job_url)
        except Exception as e:
            logger.error("Error opening proposal page: %s", e)

    async def open_delivery_page(self, job_url: str, deliverable_text: str) -> None:
        page = await self._new_page()
        try:
            await page.goto(job_url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(2000)

            submit_work = page.locator('button:has-text("Submit Work"), a:has-text("Submit Work")')
            if await submit_work.count() > 0:
                await submit_work.first.click()
                await page.wait_for_timeout(3000)

            text_area = page.locator("textarea").first
            if await text_area.count() > 0:
                await text_area.fill(deliverable_text)

            logger.info("Delivery page ready for job: %s. Review and click Submit.", job_url)
        except Exception as e:
            logger.error("Error opening delivery page: %s", e)

"""
Local script: Telegram bot listener + Playwright browser automation.

The heavy lifting (RSS scan, filtering, proposal generation) happens in
the Claude Code Routine running on Anthropic's cloud. This script only:
1. Listens for Telegram callback button presses (approve/reject)
2. Opens Upwork pages via Playwright when user approves
3. Triggers the deliverable Routine when user types /accepted
4. Maintains local SQLite state
"""
import asyncio
import logging

from upworkbot.browser.upwork import UpworkBrowser
from upworkbot.config import Settings
from upworkbot.db.repository import JobRepository
from upworkbot.telegram.bot import create_bot
from upworkbot.utils.logging import setup_logging

logger = logging.getLogger(__name__)


async def main() -> None:
    setup_logging()
    settings = Settings()  # type: ignore[call-arg]

    repo = JobRepository(settings.db_path)
    await repo.init()

    browser = UpworkBrowser(data_dir=settings.browser_data_dir)

    bot_app = create_bot(
        token=settings.telegram_bot_token,
        repo=repo,
        browser=browser,
        chat_id=settings.telegram_chat_id,
    )

    logger.info("Starting local Telegram listener + Playwright...")
    logger.info("Proposals come from the cloud Routine — this just handles your replies.")

    await bot_app.initialize()
    await bot_app.start()
    await bot_app.updater.start_polling()  # type: ignore[union-attr]

    logger.info("Bot is running. Press Ctrl+C to stop.")
    try:
        await asyncio.Event().wait()
    except (KeyboardInterrupt, SystemExit):
        pass
    finally:
        logger.info("Shutting down...")
        await bot_app.updater.stop()  # type: ignore[union-attr]
        await bot_app.stop()
        await bot_app.shutdown()
        await browser.stop()
        await repo.close()


if __name__ == "__main__":
    asyncio.run(main())

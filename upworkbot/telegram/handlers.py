"""
Telegram handlers for the local bot.

Handles button callbacks (approve/reject) and commands.
Proposal generation is done by the cloud Routine — these handlers
only manage state transitions and Playwright automation.

For /accepted: marks job state and sends a notification that
the deliverable Routine should be triggered manually or via schedule.
"""
import logging
from typing import TYPE_CHECKING

from telegram import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import ContextTypes

from upworkbot.state import JobState
from upworkbot.telegram.formatters import (
    format_job_list,
    format_status,
)

if TYPE_CHECKING:
    from upworkbot.browser.upwork import UpworkBrowser
    from upworkbot.db.repository import JobRepository

logger = logging.getLogger(__name__)


def make_confirm_submit_keyboard(job_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Done, I submitted", callback_data=f"submitted_{job_id}")]
    ])


def make_confirm_delivery_keyboard(job_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ Done, I delivered", callback_data=f"delivered_{job_id}")]
    ])


def make_deliverable_keyboard(job_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Approve", callback_data=f"approve_del_{job_id}"),
            InlineKeyboardButton("❌ Reject", callback_data=f"reject_del_{job_id}"),
        ]
    ])


class Handlers:
    def __init__(
        self,
        repo: "JobRepository",
        browser: "UpworkBrowser",
        chat_id: int,
    ):
        self.repo = repo
        self.browser = browser
        self.chat_id = chat_id

    def _authorized(self, update: Update) -> bool:
        return update.effective_chat is not None and update.effective_chat.id == self.chat_id

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._authorized(update):
            return
        await update.message.reply_text(  # type: ignore[union-attr]
            "🤖 Upwork Writing Bot (local listener) active.\n\n"
            "Proposals arrive from the cloud Routine.\n"
            "Commands:\n"
            "/status — Pipeline stats\n"
            "/jobs — Recent jobs\n"
            "/accepted <job_id> — Mark job as client-accepted\n\n"
            "Tap Approve/Reject on proposal cards to proceed."
        )

    async def status(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._authorized(update):
            return
        states = [s.value for s in JobState]
        stats = {}
        for state in states:
            jobs = await self.repo.get_jobs_by_state(state)
            if jobs:
                stats[state] = len(jobs)
        await update.message.reply_text(  # type: ignore[union-attr]
            format_status(stats), parse_mode="MarkdownV2"
        )

    async def jobs(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._authorized(update):
            return
        recent = await self.repo.get_recent_jobs(limit=20)
        await update.message.reply_text(  # type: ignore[union-attr]
            format_job_list(recent), parse_mode="MarkdownV2"
        )

    async def accepted(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        if not self._authorized(update):
            return
        args = context.args or []
        if not args:
            await update.message.reply_text("Usage: /accepted <job_id>")  # type: ignore[union-attr]
            return

        job_id_prefix = args[0]
        job = await self._find_job_by_prefix(job_id_prefix)
        if not job:
            await update.message.reply_text(f"No job found matching '{job_id_prefix}'")  # type: ignore[union-attr]
            return

        try:
            await self.repo.update_state(job["id"], JobState.CLIENT_ACCEPTED)
        except ValueError as e:
            await update.message.reply_text(f"Error: {e}")  # type: ignore[union-attr]
            return

        await update.message.reply_text(  # type: ignore[union-attr]
            f"✅ Job marked as accepted: {job['title']}\n\n"
            "Now trigger the deliverable Routine:\n"
            "Run `claude routine trigger write-deliverable` with the job details,\n"
            "or wait for the next scheduled deliverable check."
        )

    async def callback_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        query = update.callback_query
        if query is None:
            return
        await query.answer()

        if not self._authorized(update):
            return

        data = query.data or ""

        if data.startswith("approve_") and not data.startswith("approve_del_"):
            await self._handle_approve_proposal(query, data.removeprefix("approve_"))
        elif data.startswith("reject_") and not data.startswith("reject_del_"):
            await self._handle_reject_proposal(query, data.removeprefix("reject_"))
        elif data.startswith("approve_del_"):
            await self._handle_approve_deliverable(query, data.removeprefix("approve_del_"))
        elif data.startswith("reject_del_"):
            await self._handle_reject_deliverable(query, data.removeprefix("reject_del_"))
        elif data.startswith("submitted_"):
            await self._handle_submitted(query, data.removeprefix("submitted_"))
        elif data.startswith("delivered_"):
            await self._handle_delivered(query, data.removeprefix("delivered_"))

    async def _handle_approve_proposal(self, query: CallbackQuery, job_id: str) -> None:
        try:
            await self.repo.update_state(job_id, JobState.USER_APPROVED)
            job = await self.repo.get_job(job_id)
            if job:
                await self.browser.open_proposal_page(
                    job["upwork_url"], job.get("proposal", ""), job.get("bid_amount", 50.0)
                )
                await self.repo.update_state(job_id, JobState.PROPOSAL_PAGE_OPENED)
                await query.edit_message_reply_markup(reply_markup=make_confirm_submit_keyboard(job_id))
                await query.message.reply_text(  # type: ignore[union-attr]
                    "🌐 Proposal page opened. Review and click Submit, then tap ✅ below."
                )
        except Exception as e:
            logger.error("Error approving proposal %s: %s", job_id, e)
            await query.message.reply_text(f"Error: {e}")  # type: ignore[union-attr]

    async def _handle_reject_proposal(self, query: CallbackQuery, job_id: str) -> None:
        try:
            await self.repo.update_state(job_id, JobState.REJECTED)
            await query.edit_message_text("❌ Proposal rejected.")
        except Exception as e:
            await query.message.reply_text(f"Error: {e}")  # type: ignore[union-attr]

    async def _handle_submitted(self, query: CallbackQuery, job_id: str) -> None:
        try:
            await self.repo.update_state(job_id, JobState.WAITING_ACCEPTANCE)
            await query.edit_message_text(
                "⏳ Submitted. Waiting for client.\nUse /accepted <job_id> when client accepts."
            )
        except Exception as e:
            await query.message.reply_text(f"Error: {e}")  # type: ignore[union-attr]

    async def _handle_approve_deliverable(self, query: CallbackQuery, job_id: str) -> None:
        try:
            await self.repo.update_state(job_id, JobState.DELIVERABLE_APPROVED)
            job = await self.repo.get_job(job_id)
            if job:
                await self.browser.open_delivery_page(
                    job["upwork_url"], job.get("deliverable", "")
                )
                await self.repo.update_state(job_id, JobState.DELIVERY_PAGE_OPENED)
                await query.edit_message_reply_markup(reply_markup=make_confirm_delivery_keyboard(job_id))
                await query.message.reply_text(  # type: ignore[union-attr]
                    "🌐 Delivery page opened. Review and click Submit, then tap ✅ below."
                )
        except Exception as e:
            logger.error("Error approving deliverable %s: %s", job_id, e)
            await query.message.reply_text(f"Error: {e}")  # type: ignore[union-attr]

    async def _handle_reject_deliverable(self, query: CallbackQuery, job_id: str) -> None:
        try:
            await self.repo.update_state(job_id, JobState.DELIVERABLE_REJECTED)
            await query.edit_message_text(
                "🔄 Deliverable rejected. Trigger the deliverable Routine again to regenerate."
            )
        except Exception as e:
            logger.error("Error rejecting deliverable %s: %s", job_id, e)
            await query.message.reply_text(f"Error: {e}")  # type: ignore[union-attr]

    async def _handle_delivered(self, query: CallbackQuery, job_id: str) -> None:
        try:
            await self.repo.update_state(job_id, JobState.DONE)
            await query.edit_message_text("🎉 Job complete! Deliverable submitted.")
        except Exception as e:
            await query.message.reply_text(f"Error: {e}")  # type: ignore[union-attr]

    async def _find_job_by_prefix(self, prefix: str) -> dict | None:
        recent = await self.repo.get_recent_jobs(limit=100)
        for job in recent:
            if job["id"].startswith(prefix):
                return job
        return None

from telegram.ext import Application, CallbackQueryHandler, CommandHandler

from upworkbot.browser.upwork import UpworkBrowser
from upworkbot.db.repository import JobRepository
from upworkbot.telegram.handlers import Handlers


def create_bot(
    token: str,
    repo: JobRepository,
    browser: UpworkBrowser,
    chat_id: int,
) -> Application:
    handlers = Handlers(repo=repo, browser=browser, chat_id=chat_id)

    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", handlers.start))
    app.add_handler(CommandHandler("status", handlers.status))
    app.add_handler(CommandHandler("jobs", handlers.jobs))
    app.add_handler(CommandHandler("accepted", handlers.accepted))
    app.add_handler(CallbackQueryHandler(handlers.callback_handler))

    return app

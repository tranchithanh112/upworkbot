"""
AI client module - no longer used directly.

Proposal and deliverable generation is handled by the Claude Code Routine.
The Routine IS Claude — it generates proposals inline and sends them via Telegram.

This module is kept only for the parse_proposal helper used when processing
Routine output stored in the database.
"""
import re


def parse_proposal(text: str, budget: float | None) -> tuple[str, float]:
    cover = ""
    bid = budget or 50.0

    cover_match = re.search(
        r"COVER_LETTER:\s*\n(.*?)(?:\nBID_AMOUNT:|\Z)", text, re.DOTALL
    )
    if cover_match:
        cover = cover_match.group(1).strip()
    else:
        cover = text.strip()

    bid_match = re.search(r"BID_AMOUNT:\s*\n?\s*\$?([0-9,.]+)", text)
    if bid_match:
        bid = float(bid_match.group(1).replace(",", ""))

    return cover, bid

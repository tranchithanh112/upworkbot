from typing import Any


def format_job_card(job: dict[str, Any], proposal: str, bid_amount: float) -> str:
    skills = job.get("skills", "")
    if isinstance(skills, list):
        skills = ", ".join(skills)

    budget_str = f"${job.get('budget', 'N/A')}"
    if job.get("budget_type"):
        budget_str += f" ({job['budget_type']})"

    client_info = []
    if job.get("client_country"):
        client_info.append(job["client_country"])
    if job.get("client_rating"):
        client_info.append(f"⭐ {job['client_rating']}")
    if job.get("client_spend"):
        client_info.append(f"${job['client_spend']} spent")
    client_str = " | ".join(client_info) if client_info else "N/A"

    desc = job.get("description", "")
    if len(desc) > 500:
        desc = desc[:497] + "..."

    return (
        f"📋 *New Writing Job*\n\n"
        f"*Title:* {_escape_md(job.get('title', ''))}\n"
        f"*Budget:* {budget_str}\n"
        f"*Skills:* {_escape_md(skills)}\n"
        f"*Client:* {_escape_md(client_str)}\n\n"
        f"📄 *Description:*\n{_escape_md(desc)}\n\n"
        f"📝 *Proposal:*\n{_escape_md(proposal)}\n\n"
        f"💰 *Suggested bid:* ${bid_amount:.0f}\n\n"
        f"🔗 [View on Upwork]({job.get('upwork_url', '')})"
    )


def format_deliverable_preview(job: dict[str, Any], deliverable: str) -> str:
    preview = deliverable
    if len(preview) > 2000:
        preview = preview[:1997] + "..."

    return (
        f"📦 *Deliverable Ready*\n\n"
        f"*Job:* {_escape_md(job.get('title', ''))}\n\n"
        f"*Content:*\n{_escape_md(preview)}"
    )


def format_status(stats: dict[str, int]) -> str:
    lines = ["📊 *Pipeline Status*\n"]
    for key, value in stats.items():
        label = key.replace("_", " ").title()
        lines.append(f"• {label}: {value}")
    return "\n".join(lines)


def format_job_list(jobs: list[dict[str, Any]]) -> str:
    if not jobs:
        return "No jobs found."

    lines = ["📋 *Recent Jobs*\n"]
    for job in jobs[:20]:
        state = job.get("state", "unknown")
        title = job.get("title", "Untitled")
        job_id = job.get("id", "")[:8]
        lines.append(f"• `{job_id}` [{state}] {_escape_md(title)}")
    return "\n".join(lines)


def _escape_md(text: str) -> str:
    if not text:
        return ""
    for char in ("_", "*", "[", "]", "(", ")", "~", "`", ">", "#", "+", "-", "=", "|", "{", "}", ".", "!"):
        text = text.replace(char, f"\\{char}")
    return text

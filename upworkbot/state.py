from enum import StrEnum


class JobState(StrEnum):
    NEW = "new"
    PROPOSAL_GENERATED = "proposal_generated"
    SENT_TO_USER = "sent_to_user"
    REJECTED = "rejected"
    USER_APPROVED = "user_approved"
    PROPOSAL_PAGE_OPENED = "proposal_page_opened"
    WAITING_ACCEPTANCE = "waiting_acceptance"
    EXPIRED = "expired"
    CLIENT_ACCEPTED = "client_accepted"
    DELIVERABLE_GENERATED = "deliverable_generated"
    DELIVERABLE_SENT = "deliverable_sent"
    DELIVERABLE_REJECTED = "deliverable_rejected"
    DELIVERABLE_APPROVED = "deliverable_approved"
    DELIVERY_PAGE_OPENED = "delivery_page_opened"
    DONE = "done"


TRANSITIONS: dict[str, list[str]] = {
    "new": ["proposal_generated"],
    "proposal_generated": ["sent_to_user"],
    "sent_to_user": ["user_approved", "rejected"],
    "user_approved": ["proposal_page_opened"],
    "proposal_page_opened": ["waiting_acceptance"],
    "waiting_acceptance": ["client_accepted", "expired"],
    "client_accepted": ["deliverable_generated"],
    "deliverable_generated": ["deliverable_sent"],
    "deliverable_sent": ["deliverable_approved", "deliverable_rejected"],
    "deliverable_rejected": ["deliverable_generated"],
    "deliverable_approved": ["delivery_page_opened"],
    "delivery_page_opened": ["done"],
}

TERMINAL_STATES = {JobState.REJECTED, JobState.EXPIRED, JobState.DONE}


def validate_transition(current: str, target: str) -> bool:
    allowed = TRANSITIONS.get(current, [])
    return target in allowed

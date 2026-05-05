import pytest

from upworkbot.state import TERMINAL_STATES, TRANSITIONS, JobState, validate_transition


class TestJobState:
    def test_all_states_in_transitions_or_terminal(self):
        all_referenced = set(TRANSITIONS.keys())
        for targets in TRANSITIONS.values():
            all_referenced.update(targets)
        for state in JobState:
            assert state.value in all_referenced, f"{state} not in transitions graph"

    def test_terminal_states_have_no_outgoing(self):
        for state in TERMINAL_STATES:
            assert state.value not in TRANSITIONS, f"{state} is terminal but has outgoing transitions"


class TestValidateTransition:
    @pytest.mark.parametrize(
        "current,target",
        [
            ("new", "proposal_generated"),
            ("proposal_generated", "sent_to_user"),
            ("sent_to_user", "user_approved"),
            ("sent_to_user", "rejected"),
            ("user_approved", "proposal_page_opened"),
            ("proposal_page_opened", "waiting_acceptance"),
            ("waiting_acceptance", "client_accepted"),
            ("waiting_acceptance", "expired"),
            ("client_accepted", "deliverable_generated"),
            ("deliverable_generated", "deliverable_sent"),
            ("deliverable_sent", "deliverable_approved"),
            ("deliverable_sent", "deliverable_rejected"),
            ("deliverable_rejected", "deliverable_generated"),
            ("deliverable_approved", "delivery_page_opened"),
            ("delivery_page_opened", "done"),
        ],
    )
    def test_valid_transitions(self, current: str, target: str):
        assert validate_transition(current, target) is True

    @pytest.mark.parametrize(
        "current,target",
        [
            ("new", "sent_to_user"),
            ("new", "done"),
            ("rejected", "new"),
            ("done", "new"),
            ("sent_to_user", "done"),
            ("waiting_acceptance", "done"),
            ("proposal_generated", "rejected"),
        ],
    )
    def test_invalid_transitions(self, current: str, target: str):
        assert validate_transition(current, target) is False

    def test_unknown_state_returns_false(self):
        assert validate_transition("nonexistent", "new") is False

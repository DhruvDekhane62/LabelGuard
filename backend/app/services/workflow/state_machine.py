"""Deterministic label version workflow state machine.

States: Draft -> Review -> Approved -> Released.
Reject returns to Draft. Escalate flags for an Admin.
Released versions are locked (immutable).
"""

from __future__ import annotations

from dataclasses import dataclass

WORKFLOW_STATES = ("Draft", "Review", "Approved", "Released")

ALLOWED_TRANSITIONS: dict[tuple[str, str], str] = {
    ("Draft", "submit_review"): "Review",
    ("Draft", "Review"): "Review",
    ("Review", "approve"): "Approved",
    ("Review", "Approved"): "Approved",
    ("Approved", "release"): "Released",
    ("Approved", "Released"): "Released",
    ("Review", "reject"): "Draft",
    ("Review", "Draft"): "Draft",
    ("Approved", "reject"): "Draft",
    ("Approved", "Draft"): "Draft",
}


class IllegalTransitionError(ValueError):
    """Raised when a workflow transition violates state machine rules."""


@dataclass(frozen=True)
class TransitionResult:
    from_state: str
    to_state: str
    escalated: bool


def apply_workflow_transition(
    current_state: str,
    action: str,
    current_escalated: bool = False,
) -> TransitionResult:
    """Validate and compute the next state or raise IllegalTransitionError."""
    if current_state == "Released":
        raise IllegalTransitionError(
            "LabelVersion is Released and locked (immutable); no further transitions are permitted."
        )

    normalized = action.strip()
    if normalized.lower() == "escalate":
        if current_state not in {"Draft", "Review", "Approved"}:
            raise IllegalTransitionError(f"Cannot escalate from state '{current_state}'.")
        return TransitionResult(
            from_state=current_state,
            to_state=current_state,
            escalated=True,
        )

    key = (current_state, normalized)
    if key not in ALLOWED_TRANSITIONS:
        # Try case-insensitive match for action keywords
        lower_map = {(s, a.lower()): t for (s, a), t in ALLOWED_TRANSITIONS.items()}
        if (current_state, normalized.lower()) not in lower_map:
            raise IllegalTransitionError(
                f"Illegal transition '{action}' from state '{current_state}'."
            )
        next_state = lower_map[(current_state, normalized.lower())]
    else:
        next_state = ALLOWED_TRANSITIONS[key]

    next_escalated = False if next_state == "Draft" else current_escalated
    return TransitionResult(
        from_state=current_state,
        to_state=next_state,
        escalated=next_escalated,
    )

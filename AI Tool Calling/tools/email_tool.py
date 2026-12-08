"""Simulated message draft tool for the Section 7 lab.

This module only prepares text for review. It never connects to an email
provider and never performs a real outbound action.
"""

from __future__ import annotations

from typing import Any


def create_email_draft(to: str, subject: str, body: str) -> dict[str, Any]:
    """Prepare a reviewable message draft without delivering it."""
    if not isinstance(to, str) or not isinstance(subject, str) or not isinstance(body, str):
        raise ValueError("Recipient, subject, and body must be strings.")

    recipient = to.strip()
    draft_subject = subject.strip()
    draft_body = body.strip()

    if not recipient:
        raise ValueError("Recipient is required.")
    if not draft_subject:
        draft_subject = "No subject"
    if not draft_body:
        raise ValueError("Draft body is required.")

    return {
        "status": "draft_prepared",
        "to": recipient,
        "subject": draft_subject,
        "body": draft_body,
        "delivered": False,
        "note": "This is only a simulated draft for the lab. Nothing was delivered.",
    }
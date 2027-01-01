"""Explain retained commands, which both components refuse to run."""
from datetime import datetime
import json


def command_details(payload: str) -> dict:
    """Read who sent a command and when. The text is untrusted, so it is shortened and cleaned."""
    try:
        data = json.loads(payload)
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        data = {}
    details = {}
    for name in ("command", "source", "job_id", "sent_at"):
        text = "".join(char if char.isprintable() else " " for char in str(data.get(name) or "")[:100])
        details[name] = text.strip()
    try:
        datetime.fromisoformat(details["sent_at"])
    except ValueError:
        details["sent_at"] = ""
    return details


def retained_warning(topic: str, details: dict, received_at: str = "") -> str:
    """Say which retained command was refused, where it came from and how old it is."""
    sent = details["sent_at"] or "unknown, the message has no valid sent_at and MQTT does not store the time"
    text = (f"Retained command was not run. Topic: {topic}. Command: {details['command'] or 'unknown'}. "
            f"Source: {details['source'] or 'unknown'}. Job: {details['job_id'] or 'unknown'}. Sent: {sent}.")
    if received_at:
        text += f" The same job was already received here at {received_at}."
    return text + " It stays at the broker until you clear it; see 'Retained commands' in README.md."

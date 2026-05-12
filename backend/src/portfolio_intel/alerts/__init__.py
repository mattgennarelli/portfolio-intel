"""Alert pipeline: dedupe → cluster → format → deliver (Telegram/email)."""

from .deliver import dispatch_alerts_for_day

__all__ = ["dispatch_alerts_for_day"]

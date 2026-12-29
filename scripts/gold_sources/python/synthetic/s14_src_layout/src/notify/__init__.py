"""Send notifications through pluggable channels."""

from notify.channels import Channel, EmailChannel, WebhookChannel
from notify.dispatch import Dispatcher

__all__ = ["Channel", "EmailChannel", "WebhookChannel", "Dispatcher"]

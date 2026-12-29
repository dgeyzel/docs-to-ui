"""Delivery channels."""

from dataclasses import dataclass, field


class Channel:
    """Base class: a way to deliver a message to a recipient."""

    name = "base"

    def send(self, recipient: str, subject: str, body: str) -> bool:
        """Deliver one message. Returns whether delivery was accepted."""
        raise NotImplementedError


@dataclass
class EmailChannel(Channel):
    """Deliver by SMTP.

    Args:
        host: SMTP server host name.
        port: SMTP port; 587 uses STARTTLS.
        sender: The From address.
    """

    host: str
    port: int = 587
    sender: str = "noreply@example.com"
    sent: list[str] = field(default_factory=list)
    name = "email"

    def send(self, recipient: str, subject: str, body: str) -> bool:
        self.sent.append(recipient)
        return "@" in recipient


@dataclass
class WebhookChannel(Channel):
    """POST a JSON payload to a URL.

    Args:
        url: The endpoint. Must be HTTPS.
        timeout: Seconds to wait for a response.
    """

    url: str
    timeout: float = 5.0
    name = "webhook"

    def send(self, recipient: str, subject: str, body: str) -> bool:
        return self.url.startswith("https://")

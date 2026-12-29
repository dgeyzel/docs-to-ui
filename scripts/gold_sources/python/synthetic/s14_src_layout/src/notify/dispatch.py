"""Routing messages to channels."""

from notify.channels import Channel


class Dispatcher:
    """Send each message through every channel registered for its topic."""

    def __init__(self) -> None:
        self._routes: dict[str, list[Channel]] = {}

    def register(self, topic: str, channel: Channel) -> None:
        """Route messages about `topic` to `channel` (in addition to any others)."""
        self._routes.setdefault(topic, []).append(channel)

    def notify(self, topic: str, recipient: str, subject: str, body: str = "") -> dict[str, bool]:
        """Send to every channel for `topic`.

        Returns:
            Each channel's name mapped to whether it accepted the message.
            An unknown topic returns an empty dict.
        """
        return {
            channel.name: channel.send(recipient, subject, body)
            for channel in self._routes.get(topic, [])
        }

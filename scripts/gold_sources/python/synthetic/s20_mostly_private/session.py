"""A login session tracker. Most of the class is private machinery."""

import secrets
import time


class SessionManager:
    """Create, look up and expire login sessions.

    Args:
        lifetime: Seconds a session stays valid after its last use.
    """

    def __init__(self, lifetime: int = 1800) -> None:
        self.lifetime = lifetime
        self._sessions: dict[str, tuple[int, float]] = {}
        self.__secret = secrets.token_bytes(16)

    def start(self, user_id: int) -> str:
        """Open a session for a user and return its ID."""
        session_id = self._new_id()
        self._sessions[session_id] = (user_id, self._now())
        return session_id

    def user_for(self, session_id: str) -> int | None:
        """The user of a live session, refreshing it; None if unknown or expired."""
        self._expire()
        entry = self._sessions.get(session_id)
        if entry is None:
            return None
        self._sessions[session_id] = (entry[0], self._now())
        return entry[0]

    def end(self, session_id: str) -> None:
        """Close a session. Unknown IDs are ignored."""
        self._sessions.pop(session_id, None)

    def _new_id(self) -> str:
        return secrets.token_urlsafe(24)

    def _now(self) -> float:
        return time.monotonic()

    def _expire(self) -> None:
        cutoff = self._now() - self.lifetime
        for session_id, (_, last_seen) in list(self._sessions.items()):
            if last_seen < cutoff:
                del self._sessions[session_id]

    def __len__(self) -> int:
        return len(self._sessions)

    def __contains__(self, session_id: object) -> bool:
        return session_id in self._sessions

    def __repr__(self) -> str:
        return f"<SessionManager {len(self)} sessions>"


def _hash_ip(ip: str) -> str:
    return ip.rsplit(".", 1)[0] + ".0"

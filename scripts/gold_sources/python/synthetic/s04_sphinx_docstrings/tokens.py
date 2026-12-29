"""API token helpers documented with Sphinx field lists."""

import hashlib
import hmac
import secrets
import time


def new_token(nbytes=32):
    """Create a random URL-safe token.

    :param nbytes: Number of random bytes before encoding.
    :type nbytes: int
    :returns: The token text, about 1.3 characters per byte.
    :rtype: str
    """
    return secrets.token_urlsafe(nbytes)


def sign(token, key, timestamp=None):
    """Attach a timestamp and an HMAC-SHA256 signature to a token.

    :param token: The token to sign.
    :type token: str
    :param key: Secret signing key.
    :type key: bytes
    :param timestamp: Unix time to embed. Defaults to now.
    :type timestamp: int or None
    :returns: ``"<token>.<timestamp>.<hexdigest>"``
    :rtype: str
    """
    ts = int(time.time()) if timestamp is None else timestamp
    digest = hmac.new(key, f"{token}.{ts}".encode(), hashlib.sha256).hexdigest()
    return f"{token}.{ts}.{digest}"


def verify(signed, key, max_age=3600):
    """Check a signed token and return the original token.

    :param signed: Output of :func:`sign`.
    :type signed: str
    :param key: The key used to sign it.
    :type key: bytes
    :param max_age: Oldest acceptable signature, in seconds.
    :type max_age: int
    :raises ValueError: If the signature is wrong or the token has expired.
    :returns: The unsigned token.
    :rtype: str
    """
    token, ts, digest = signed.rsplit(".", 2)
    expected = hmac.new(key, f"{token}.{ts}".encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(digest, expected):
        raise ValueError("bad signature")
    if time.time() - int(ts) > max_age:
        raise ValueError("token expired")
    return token


class TokenStore:
    """In-memory store of hashed tokens.

    :param hash_name: Name of a :mod:`hashlib` algorithm.
    :type hash_name: str
    """

    def __init__(self, hash_name="sha256"):
        self.hash_name = hash_name
        self._hashes = {}

    def put(self, user_id, token):
        """Remember a token for a user, storing only its hash.

        :param user_id: Owner of the token.
        :type user_id: int
        :param token: The plain token.
        :type token: str
        """
        self._hashes[user_id] = hashlib.new(self.hash_name, token.encode()).hexdigest()

    def check(self, user_id, token):
        """Whether the token matches the one stored for the user.

        :rtype: bool
        """
        stored = self._hashes.get(user_id)
        candidate = hashlib.new(self.hash_name, token.encode()).hexdigest()
        return stored is not None and hmac.compare_digest(stored, candidate)

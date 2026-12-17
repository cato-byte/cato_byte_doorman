"""Who is signed in. The browser only holds a random number; the tokens stay here, in memory.

A restart therefore signs everybody out. Most people do not notice: the identity provider still
knows them, and sends them back at once. It also means one gateway per application, not several.
"""

import asyncio
import secrets
import time
from dataclasses import dataclass, field


@dataclass
class Session:
    tokens: dict  # the reply of the identity provider
    tokens_end: float
    end: float
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)  # one renewal at a time


class Sessions:
    def __init__(self, hours):
        self.duration = hours * 3600
        self.sessions = {}

    def open(self, tokens):
        """Keep the tokens, and return the number that the browser must send back."""
        self.forget_old_ones()
        number = secrets.token_urlsafe(32)
        now = time.time()
        self.sessions[number] = Session(tokens, read_end(tokens), now + self.duration)
        return number

    def find(self, number):
        session = self.sessions.get(number)
        if session and session.end < time.time():
            self.close(number)
            return None
        return session

    def close(self, number):
        return self.sessions.pop(number, None)

    def forget_old_ones(self):
        now = time.time()
        self.sessions = {
            number: session for number, session in self.sessions.items() if session.end > now
        }


def read_end(tokens):
    """Return the time when the tokens end, one minute early to be safe."""
    return time.time() + int(tokens.get("expires_in", 300)) - 60

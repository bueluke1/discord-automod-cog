"""Message checks. Nothing in this file depends on discord.py."""

import re
import time
import unicodedata
from collections import defaultdict, deque
from dataclasses import dataclass, field

INVITE_RE = re.compile(
    r"(?<![\w.-])(?:https?://)?(?:www\.)?"
    r"(?:discord\.gg|discord(?:app)?\.com/invite)/[\w-]+",
    re.IGNORECASE,
)
INVISIBLE_RE = re.compile("[\u00ad\u200b-\u200f\u2060\ufeff]")


@dataclass
class Settings:
    """AutoMod settings for one server."""

    log_channel_id: int | None = None
    block_invites: bool = True
    block_words: bool = True
    block_mentions: bool = True
    block_spam: bool = True
    words: list[str] = field(default_factory=list)
    max_mentions: int = 5
    spam_messages: int = 6
    spam_seconds: int = 5
    exempt_role_ids: list[int] = field(default_factory=list)


def normalize(text: str) -> str:
    """Lowercase text and undo common tricks for dodging filters."""
    text = unicodedata.normalize("NFKC", text)
    return INVISIBLE_RE.sub("", text).casefold()


def has_invite(text: str) -> bool:
    return INVITE_RE.search(normalize(text)) is not None


def find_blocked_word(text: str, words: list[str]) -> str | None:
    """Return the first blocked entry in text. Only whole words match."""
    text = normalize(text)
    for word in words:
        target = normalize(word).strip()
        if target and re.search(rf"(?<!\w){re.escape(target)}(?!\w)", text):
            return word
    return None


def check_message(text: str, mention_count: int, settings: Settings) -> str | None:
    """Return why a message breaks the rules, or None if it is fine."""
    if settings.block_invites and has_invite(text):
        return "Discord invite link"
    if settings.block_words and find_blocked_word(text, settings.words):
        return "Blocked word or link"
    if settings.block_mentions and mention_count > settings.max_mentions:
        return f"Too many mentions ({mention_count})"
    return None


class SpamTracker:
    """Counts how many messages each member sent recently."""

    def __init__(self, clock=time.monotonic):
        self._clock = clock
        self._sent = defaultdict(deque)

    def hit(self, key, limit: int, seconds: int) -> bool:
        """Record a message. Return True once the member is over the limit."""
        now = self._clock()
        sent = self._sent[key]
        sent.append(now)
        while sent and now - sent[0] > seconds:
            sent.popleft()
        return len(sent) > limit

    def prune(self, max_age: int = 60) -> None:
        """Forget members who have been quiet, so memory use stays small."""
        now = self._clock()
        for key in [k for k, s in self._sent.items() if not s or now - s[-1] > max_age]:
            del self._sent[key]

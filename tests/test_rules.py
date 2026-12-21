import pytest

from automod.rules import (
    Settings,
    SpamTracker,
    check_message,
    find_blocked_word,
    has_invite,
)
from automod.storage import SettingsStore


@pytest.mark.parametrize(
    "text",
    [
        "join discord.gg/abc123",
        "https://discord.com/invite/abc",
        "HTTPS://DISCORDAPP.COM/INVITE/abc",
        "discord\u200b.gg/abc",
    ],
)
def test_invites_are_found(text):
    assert has_invite(text)


@pytest.mark.parametrize(
    "text",
    [
        "I like discord",
        "https://discord.com/channels/1/2",
        "notdiscord.gg/abc",
        "discord.gg",
    ],
)
def test_other_text_is_not_an_invite(text):
    assert not has_invite(text)


def test_only_whole_words_match():
    assert find_blocked_word("what a HAM!", ["ham"]) == "ham"
    assert find_blocked_word("hamster", ["ham"]) is None


def test_links_and_disguised_words_match():
    assert find_blocked_word("see https://scam.example/x", ["scam.example"])
    assert find_blocked_word("h\u200bam", ["ham"])
    assert find_blocked_word("ｈａｍ", ["ham"])


def test_mention_limit():
    settings = Settings(max_mentions=5)
    assert check_message("hi", 5, settings) is None
    assert check_message("hi", 6, settings)


def test_filters_can_be_turned_off():
    settings = Settings(
        block_invites=False, block_words=False, block_mentions=False, words=["ham"]
    )
    assert check_message("ham discord.gg/abc", 99, settings) is None


def test_spam_limit_resets_after_the_window():
    now = [0.0]
    tracker = SpamTracker(clock=lambda: now[0])
    assert [tracker.hit("a", 3, 5) for _ in range(4)] == [False, False, False, True]
    assert tracker.hit("b", 3, 5) is False
    now[0] = 6
    assert tracker.hit("a", 3, 5) is False


def test_prune_forgets_quiet_members():
    now = [0.0]
    tracker = SpamTracker(clock=lambda: now[0])
    tracker.hit("a", 3, 5)
    now[0] = 100
    tracker.prune()
    assert not tracker._sent


def test_settings_are_saved_per_server(tmp_path):
    path = str(tmp_path / "test.db")
    store = SettingsStore(path)
    store.get(1).words.append("ham")
    store.save(1)
    store.close()

    store = SettingsStore(path)
    assert store.get(1).words == ["ham"]
    assert store.get(2).words == []
    store.delete(1)
    assert store.get(1).words == []
    store.close()

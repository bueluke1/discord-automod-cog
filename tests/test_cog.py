"""Checks the cog against the real discord.py library, without connecting."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

discord = pytest.importorskip("discord")
from discord.ext import commands  # noqa: E402


def run_with_cog(monkeypatch, tmp_path, check):
    monkeypatch.setenv("AUTOMOD_DB", str(tmp_path / "test.db"))

    async def main():
        bot = commands.Bot(command_prefix="!", intents=discord.Intents.default())
        async with bot:
            await bot.load_extension("automod")
            await check(bot, bot.get_cog("AutoMod"))
            await bot.unload_extension("automod")

    asyncio.run(main())


def make_message(content, *, moderator=False):
    author = MagicMock(spec=discord.Member)
    author.id = 10
    author.bot = False
    author.roles = []
    author.mention = "<@10>"
    author.guild_permissions = discord.Permissions(manage_messages=moderator)
    return SimpleNamespace(
        author=author,
        content=content,
        guild=MagicMock(id=1),
        webhook_id=None,
        mentions=[],
        role_mentions=[],
        channel=MagicMock(send=AsyncMock()),
        delete=AsyncMock(),
    )


def test_commands_register(monkeypatch, tmp_path):
    async def check(bot, cog):
        group = bot.tree.get_command("automod")
        assert {c.name for c in group.commands} == {
            "status", "toggle", "logs", "addword",
            "removeword", "words", "limits", "exempt",
        }
        group.to_dict(bot.tree)

    run_with_cog(monkeypatch, tmp_path, check)


def test_invite_is_removed_but_not_for_moderators(monkeypatch, tmp_path):
    async def check(bot, cog):
        bad = make_message("discord.gg/abc")
        await cog.on_message(bad)
        bad.delete.assert_awaited_once()

        fine = make_message("hello")
        await cog.on_message(fine)
        fine.delete.assert_not_awaited()

        moderator = make_message("discord.gg/abc", moderator=True)
        await cog.on_message(moderator)
        moderator.delete.assert_not_awaited()

    run_with_cog(monkeypatch, tmp_path, check)

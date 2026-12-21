"""The discord.py cog: listens to messages and provides /automod commands."""

import logging
import os
from typing import Literal

import discord
from discord import app_commands
from discord.ext import commands, tasks

from .rules import SpamTracker, check_message, normalize
from .storage import SettingsStore

log = logging.getLogger(__name__)

MAX_WORDS = 200


class AutoMod(commands.Cog):
    """Removes invites, blocked words, mass mentions and spam."""

    automod = app_commands.Group(
        name="automod",
        description="Set up AutoMod for this server",
        guild_only=True,
        default_permissions=discord.Permissions(manage_guild=True),
    )

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.store = SettingsStore(os.getenv("AUTOMOD_DB", "automod.db"))
        self.spam = SpamTracker()

    async def cog_load(self):
        self.prune_spam.start()

    async def cog_unload(self):
        self.prune_spam.cancel()
        self.store.close()

    @tasks.loop(minutes=5)
    async def prune_spam(self):
        self.spam.prune()

    # Listeners

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        await self.moderate(message, count_spam=True)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message):
        if before.content != after.content:
            await self.moderate(after, count_spam=False)

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild):
        self.store.delete(guild.id)

    def is_exempt(self, message: discord.Message) -> bool:
        author = message.author
        if message.guild is None or author.bot or message.webhook_id:
            return True
        if not isinstance(author, discord.Member):
            return True
        if author.guild_permissions.manage_messages:
            return True
        exempt = self.store.get(message.guild.id).exempt_role_ids
        return any(role.id in exempt for role in author.roles)

    async def moderate(self, message: discord.Message, *, count_spam: bool):
        if self.is_exempt(message):
            return

        settings = self.store.get(message.guild.id)
        mentions = len(message.mentions) + len(message.role_mentions)
        reason = check_message(message.content, mentions, settings)

        if count_spam and settings.block_spam:
            spamming = self.spam.hit(
                (message.guild.id, message.author.id),
                settings.spam_messages,
                settings.spam_seconds,
            )
            if spamming and reason is None:
                reason = "Sending messages too fast"

        if reason:
            await self.remove(message, reason)

    async def remove(self, message: discord.Message, reason: str):
        try:
            await message.delete()
        except discord.NotFound:
            return
        except discord.HTTPException as error:
            log.warning("Could not delete a message in %s: %s", message.guild.id, error)
            return

        try:
            await message.channel.send(
                f"{message.author.mention}, your message was removed: {reason}.",
                delete_after=6,
                allowed_mentions=discord.AllowedMentions(users=[message.author]),
            )
        except discord.HTTPException:
            pass

        await self.send_log(message, reason)

    async def send_log(self, message: discord.Message, reason: str):
        channel_id = self.store.get(message.guild.id).log_channel_id
        channel = message.guild.get_channel(channel_id) if channel_id else None
        if channel is None:
            return

        embed = discord.Embed(
            title="Message removed",
            color=discord.Color.red(),
            timestamp=discord.utils.utcnow(),
        )
        embed.add_field(
            name="Member", value=f"{message.author.mention} (`{message.author.id}`)"
        )
        embed.add_field(name="Channel", value=message.channel.mention)
        embed.add_field(name="Reason", value=reason, inline=False)
        if message.content:
            embed.add_field(name="Message", value=message.content[:1000], inline=False)
        try:
            await channel.send(embed=embed)
        except discord.HTTPException as error:
            log.warning("Could not write to the log channel: %s", error)

    # Commands

    @staticmethod
    async def reply(interaction: discord.Interaction, text: str):
        await interaction.response.send_message(
            text, ephemeral=True, allowed_mentions=discord.AllowedMentions.none()
        )

    @automod.command(name="status", description="Show the current settings")
    async def status(self, interaction: discord.Interaction):
        s = self.store.get(interaction.guild_id)

        def state(on: bool) -> str:
            return "on" if on else "off"

        roles = ", ".join(f"<@&{role_id}>" for role_id in s.exempt_role_ids) or "none"
        logs = f"<#{s.log_channel_id}>" if s.log_channel_id else "not set"
        await self.reply(
            interaction,
            f"**Invites:** {state(s.block_invites)}\n"
            f"**Words:** {state(s.block_words)} ({len(s.words)} blocked)\n"
            f"**Mentions:** {state(s.block_mentions)} (max {s.max_mentions})\n"
            f"**Spam:** {state(s.block_spam)} "
            f"(max {s.spam_messages} messages in {s.spam_seconds}s)\n"
            f"**Exempt roles:** {roles}\n"
            f"**Log channel:** {logs}",
        )

    @automod.command(name="toggle", description="Turn a filter on or off")
    async def toggle(
        self,
        interaction: discord.Interaction,
        rule: Literal["invites", "words", "mentions", "spam"],
        enabled: bool,
    ):
        setattr(self.store.get(interaction.guild_id), f"block_{rule}", enabled)
        self.store.save(interaction.guild_id)
        await self.reply(
            interaction, f"The {rule} filter is now {'on' if enabled else 'off'}."
        )

    @automod.command(name="logs", description="Choose where removals are logged")
    async def logs(
        self, interaction: discord.Interaction, channel: discord.TextChannel
    ):
        self.store.get(interaction.guild_id).log_channel_id = channel.id
        self.store.save(interaction.guild_id)
        await self.reply(interaction, f"Removals will be logged in {channel.mention}.")

    @automod.command(name="addword", description="Block a word, phrase or link")
    async def addword(
        self, interaction: discord.Interaction, word: app_commands.Range[str, 2, 100]
    ):
        words = self.store.get(interaction.guild_id).words
        word = normalize(word).strip()
        if not word:
            return await self.reply(interaction, "That entry is empty.")
        if word in words:
            return await self.reply(interaction, "That is already blocked.")
        if len(words) >= MAX_WORDS:
            return await self.reply(interaction, f"The limit is {MAX_WORDS} entries.")
        words.append(word)
        self.store.save(interaction.guild_id)
        await self.reply(interaction, f"Blocked ||{word}||.")

    @automod.command(name="removeword", description="Unblock a word, phrase or link")
    async def removeword(self, interaction: discord.Interaction, word: str):
        words = self.store.get(interaction.guild_id).words
        word = normalize(word).strip()
        if word not in words:
            return await self.reply(interaction, "That is not on the list.")
        words.remove(word)
        self.store.save(interaction.guild_id)
        await self.reply(interaction, f"Unblocked ||{word}||.")

    @automod.command(name="words", description="List the blocked words")
    async def words(self, interaction: discord.Interaction):
        words = self.store.get(interaction.guild_id).words
        text = ", ".join(sorted(words)) or "No words are blocked yet."
        if len(text) > 1900:
            text = text[:1900] + "..."
        await self.reply(interaction, f"||{text}||" if words else text)

    @automod.command(name="limits", description="Change the mention and spam limits")
    async def limits(
        self,
        interaction: discord.Interaction,
        max_mentions: app_commands.Range[int, 1, 50] | None = None,
        spam_messages: app_commands.Range[int, 2, 50] | None = None,
        spam_seconds: app_commands.Range[int, 1, 60] | None = None,
    ):
        s = self.store.get(interaction.guild_id)
        if max_mentions is not None:
            s.max_mentions = max_mentions
        if spam_messages is not None:
            s.spam_messages = spam_messages
        if spam_seconds is not None:
            s.spam_seconds = spam_seconds
        self.store.save(interaction.guild_id)
        await self.reply(
            interaction,
            f"Limits: {s.max_mentions} mentions per message, "
            f"{s.spam_messages} messages in {s.spam_seconds}s.",
        )

    @automod.command(name="exempt", description="Let a role skip AutoMod, or undo it")
    async def exempt(self, interaction: discord.Interaction, role: discord.Role):
        roles = self.store.get(interaction.guild_id).exempt_role_ids
        if role.id in roles:
            roles.remove(role.id)
            text = f"{role.mention} is checked by AutoMod again."
        else:
            roles.append(role.id)
            text = f"{role.mention} now skips AutoMod."
        self.store.save(interaction.guild_id)
        await self.reply(interaction, text)

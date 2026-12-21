"""A minimal bot that runs only AutoMod. Needs DISCORD_TOKEN to be set."""

import os

import discord
from discord.ext import commands


class ExampleBot(commands.Bot):
    async def setup_hook(self):
        await self.load_extension("automod")
        await self.tree.sync()


intents = discord.Intents.default()
intents.message_content = True

if __name__ == "__main__":
    bot = ExampleBot(command_prefix=commands.when_mentioned, intents=intents)
    bot.run(os.environ["DISCORD_TOKEN"])

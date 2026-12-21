"""Drop-in AutoMod extension for discord.py bots."""

__version__ = "1.0.0"


async def setup(bot):
    # Imported here so automod.rules can be used and tested without discord.py.
    from .cog import AutoMod

    await bot.add_cog(AutoMod(bot))

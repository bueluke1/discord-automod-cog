# discord-automod-cog

Drop-in AutoMod for [discord.py](https://github.com/Rapptz/discord.py) bots. Copy one folder, load one extension, and set everything up with slash commands.

## What it removes

- **Invites:** `discord.gg` and `discord.com/invite` links
- **Blocked words:** words, phrases or links you choose. Only whole words match, so blocking "ham" leaves "hamster" alone.
- **Mass mentions:** more than 5 mentions in one message
- **Spam:** more than 6 messages in 5 seconds

Edited messages are checked too. Each server has its own settings, saved in a local SQLite file. Bots, webhooks and anyone with the Manage Messages permission are skipped.

## Add it to your bot

You need Python 3.10 or newer and discord.py 2.4 or newer.

1. Copy the `automod` folder next to your bot's main file.
2. In the [Discord Developer Portal](https://discord.com/developers/applications), turn on **Message Content Intent** for your bot, and set `intents.message_content = True` in your code.
3. Load the extension and sync your commands:

   ```python
   async def setup_hook(self):
       await self.load_extension("automod")
       await self.tree.sync()
   ```

4. Give the bot the View Channels, Send Messages, Embed Links and Manage Messages permissions.

To try it alone, set the `DISCORD_TOKEN` environment variable, then run:

```
pip install -r requirements.txt
python example_bot.py
```

## Commands

By default, only members with Manage Server can use these.

| Command | What it does |
| --- | --- |
| `/automod status` | Show the current settings |
| `/automod toggle` | Turn a filter on or off |
| `/automod logs` | Choose the channel where removals are logged |
| `/automod addword` | Block a word, phrase or link |
| `/automod removeword` | Unblock one |
| `/automod words` | List what is blocked |
| `/automod limits` | Change the mention and spam limits |
| `/automod exempt` | Let a role skip AutoMod, or undo it |

## Stored data

Settings are saved in `automod.db`. Set the `AUTOMOD_DB` environment variable to use another path. Message text is never saved to the database. If you set a log channel, removed messages are posted there. A server's settings are deleted when the bot leaves it.

## Contributing

Bug reports and pull requests are welcome. Run the tests with `python -m pytest` after installing `pytest`.

## License

[MIT](LICENSE)

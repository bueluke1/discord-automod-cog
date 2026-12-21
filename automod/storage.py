"""Saves each server's settings in a small SQLite file."""

import json
import sqlite3
from dataclasses import asdict, fields

from .rules import Settings


class SettingsStore:
    def __init__(self, path: str = "automod.db"):
        self._db = sqlite3.connect(path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS automod_settings "
            "(guild_id INTEGER PRIMARY KEY, data TEXT NOT NULL)"
        )
        self._db.commit()
        self._cache: dict[int, Settings] = {}

    def get(self, guild_id: int) -> Settings:
        if guild_id not in self._cache:
            row = self._db.execute(
                "SELECT data FROM automod_settings WHERE guild_id = ?", (guild_id,)
            ).fetchone()
            saved = json.loads(row[0]) if row else {}
            known = {f.name for f in fields(Settings)}
            self._cache[guild_id] = Settings(
                **{k: v for k, v in saved.items() if k in known}
            )
        return self._cache[guild_id]

    def save(self, guild_id: int) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO automod_settings (guild_id, data) VALUES (?, ?)",
            (guild_id, json.dumps(asdict(self.get(guild_id)))),
        )
        self._db.commit()

    def delete(self, guild_id: int) -> None:
        self._cache.pop(guild_id, None)
        self._db.execute("DELETE FROM automod_settings WHERE guild_id = ?", (guild_id,))
        self._db.commit()

    def close(self) -> None:
        self._db.close()

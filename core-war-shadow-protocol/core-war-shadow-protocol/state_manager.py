import asyncio
import json
import sqlite3
from typing import Optional

from models import GameState


class StateManager:
    """Persistent per-group game state using SQLite."""

    def __init__(self, database_path: str):
        self.database_path = database_path
        self.lock = asyncio.Lock()
        self._initialize()

    def _connect(self):
        conn = sqlite3.connect(self.database_path, timeout=30)
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _initialize(self):
        conn = self._connect()
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS games "
                "(chat_id INTEGER PRIMARY KEY, state_json TEXT NOT NULL)"
            )
            conn.commit()
        finally:
            conn.close()

    def _save_sync(self, chat_id, payload):
        conn = self._connect()
        try:
            conn.execute(
                """INSERT INTO games(chat_id, state_json)
                   VALUES (?, ?)
                   ON CONFLICT(chat_id)
                   DO UPDATE SET state_json=excluded.state_json""",
                (chat_id, payload),
            )
            conn.commit()
        finally:
            conn.close()

    async def save(self, game: GameState):
        payload = json.dumps(game.to_dict(), ensure_ascii=False)
        async with self.lock:
            await asyncio.to_thread(self._save_sync, game.chat_id, payload)

    def _load_sync(self, chat_id):
        conn = self._connect()
        try:
            row = conn.execute(
                "SELECT state_json FROM games WHERE chat_id=?",
                (chat_id,),
            ).fetchone()
            return row[0] if row else None
        finally:
            conn.close()

    async def load(self, chat_id: int) -> Optional[GameState]:
        async with self.lock:
            payload = await asyncio.to_thread(self._load_sync, chat_id)
        return GameState.from_dict(json.loads(payload)) if payload else None

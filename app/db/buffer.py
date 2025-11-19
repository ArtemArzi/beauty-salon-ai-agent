import aiosqlite
import time
from typing import List, Dict, Any
import structlog

logger = structlog.get_logger()

DB_PATH = "buffer.db"

async def init_db():
    """
    Initialize the SQLite buffer database.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id INTEGER NOT NULL,
                text TEXT NOT NULL,
                timestamp REAL NOT NULL
            )
        """)
        await db.commit()
    logger.info("SQLite buffer initialized", path=DB_PATH)

async def add_message(chat_id: int, text: str):
    """
    Add a message to the buffer.
    """
    timestamp = time.time()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO messages (chat_id, text, timestamp) VALUES (?, ?, ?)",
            (chat_id, text, timestamp)
        )
        await db.commit()
    logger.debug("Message buffered", chat_id=chat_id)

async def get_messages(chat_id: int) -> List[Dict[str, Any]]:
    """
    Retrieve all messages for a specific chat_id.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM messages WHERE chat_id = ? ORDER BY timestamp ASC",
            (chat_id,)
        ) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

async def clear_messages(chat_id: int):
    """
    Clear messages for a specific chat_id after processing.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM messages WHERE chat_id = ?", (chat_id,))
        await db.commit()
    logger.debug("Buffer cleared", chat_id=chat_id)

import httpx
from typing import List, Optional, Dict, Any
from app.core.config import settings
import structlog

logger = structlog.get_logger()

class TelegramService:
    def __init__(self):
        self.token = settings.TELEGRAM_BOT_TOKEN
        self.base_url = f"https://api.telegram.org/bot{self.token}"
        self.file_base_url = f"https://api.telegram.org/file/bot{self.token}"

    async def _request(self, method: str, endpoint: str, data: Dict = None) -> Dict:
        url = f"{self.base_url}/{endpoint}"
        async with httpx.AsyncClient() as client:
            try:
                response = await client.request(method, url, json=data)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error("Telegram API Error", status=e.response.status_code, body=e.response.text)
                # Don't raise immediately to avoid crashing the flow, just log
                return {"ok": False, "error": str(e)}
            except Exception as e:
                logger.error("Telegram Request Failed", error=str(e))
                return {"ok": False, "error": str(e)}

    async def send_message(self, chat_id: int, text: str, reply_markup: Optional[Dict] = None) -> Dict:
        """
        Send a text message to a user.
        """
        data = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML"
        }
        if reply_markup:
            data["reply_markup"] = reply_markup

        return await self._request("POST", "sendMessage", data=data)

    async def answer_callback(self, callback_query_id: str, text: Optional[str] = None) -> Dict:
        """
        Answer a callback query (stop loading animation).
        """
        data = {"callback_query_id": callback_query_id}
        if text:
            data["text"] = text

        return await self._request("POST", "answerCallbackQuery", data=data)

    async def send_slots_keyboard(self, chat_id: int, text: str, slots: List[Dict[str, Any]]) -> Dict:
        """
        Helper to send a message with slot selection buttons.
        slots expected format: [{"id": "...", "time": "10:00", "date": "2023-10-27"}]
        """
        # Construct Inline Keyboard
        buttons = []
        row = []
        for slot in slots:
            # Callback data format: "book:date:time" or similar
            callback_data = f"book:{slot['date']}:{slot['time']}"
            row.append({
                "text": slot['time'],
                "callback_data": callback_data
            })
            if len(row) == 4: # 4 buttons per row
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)

        reply_markup = {"inline_keyboard": buttons}
        return await self.send_message(chat_id, text, reply_markup=reply_markup)

    async def get_file_path(self, file_id: str) -> Optional[str]:
        """
        Get the path of a file from Telegram.
        """
        data = {"file_id": file_id}
        res = await self._request("POST", "getFile", data=data)
        if res.get("ok"):
            return res["result"].get("file_path")
        return None

    async def download_file(self, file_path: str) -> Optional[bytes]:
        """
        Download a file from Telegram.
        """
        url = f"{self.file_base_url}/{file_path}"
        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url)
                response.raise_for_status()
                return response.content
            except Exception as e:
                logger.error("Failed to download file", error=str(e), file_path=file_path)
                return None

telegram_service = TelegramService()

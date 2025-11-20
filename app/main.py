import os
from dotenv import load_dotenv

# ⚡ ВАЖНО: Загружаем .env ДО импорта LangChain модулей
# LangChain читает LANGCHAIN_* переменные из os.environ напрямую
load_dotenv()

from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from app.core.config import settings
from app.core.logging import setup_logging
from app.db.buffer import init_db, add_message, get_messages, clear_messages
from app.graph.workflow import app_graph
from app.services.telegram import telegram_service
from app.services.transcriber import transcriber_service
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
import structlog
from contextlib import asynccontextmanager
import asyncio
from typing import Dict, Optional

from app.db.supabase import get_supabase_client, get_or_create_client_v2
from app.state.schema import TenantContext, UserContext, BookingDraft

setup_logging()
logger = structlog.get_logger()

# In-memory storage for debounce tasks
debounce_tasks: Dict[int, asyncio.Task] = {}
DEBOUNCE_TIME = 2.0

# Initialize graph with memory (for state persistence across turns)
memory = MemorySaver()

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    await init_db()

    # Log LangSmith configuration
    langsmith_enabled = os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true"
    langsmith_project = os.getenv("LANGCHAIN_PROJECT", "default")
    logger.info(
        "Application startup complete",
        langsmith_tracing=langsmith_enabled,
        langsmith_project=langsmith_project if langsmith_enabled else None
    )

    yield
    # Shutdown
    logger.info("Application shutdown")

app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan
)

async def load_context(user_id: int, user_name: str, chat_id: int) -> Optional[Dict]:
    """
    Loads user and tenant context from Supabase (Single Tenant Mode).
    """
    try:
        # 1. Определяем ID салона из конфига
        tenant_id = settings.FIXED_TENANT_ID
        if not tenant_id:
             logger.error("FIXED_TENANT_ID is not set in config")
             return None

        supabase = await get_supabase_client()

        # 2. Получаем данные салона (Информация об арендаторе)
        # Нам нужны токены YClients, которые хранятся в таблице tenants_v2.
        tenant_res = await supabase.from_("tenants_v2").select("*").eq("id", tenant_id).single().execute()

        if not tenant_res.data:
             logger.error("Tenant not found in DB", tenant_id=tenant_id)
             return None

        tenant_data = tenant_res.data
        tenant_metadata = tenant_data.get("metadata", {}) or {}

        # Construct TenantContext
        tenant_context = TenantContext(
            tenant_id=tenant_data.get("id"),
            yclients_salon_id=tenant_data.get("yclients_salon_id"),
            partner_token=tenant_metadata.get("yclients_partner_token"),
            user_token=tenant_metadata.get("yclients_user_token")
        )

        # 3. Находим или создаем клиента (Клиент Информация)
        # Используем функцию get_or_create_client_v2 с жестко заданным p_tenant_id
        client_data = await get_or_create_client_v2(
             tenant_id=tenant_id,
             channel="telegram",
             external_id=str(user_id),
             first_name=user_name,
             username=f"tg_{user_id}"
        )

        if not client_data:
             logger.error("Failed to get/create client")
             return None

        user_context = UserContext(
            user_id=client_data.get("client_id"),
            telegram_id=user_id,
            phone=client_data.get("phone"), # May be None initially
            name=client_data.get("first_name") or user_name
        )

        # Check for critical data
        # Note: We don't check for partner_token/user_token strictly here if we want to allow setup,
        # but for production they should be there.
        if not tenant_context.yclients_salon_id:
             logger.error("Missing YClients Salon ID", tenant_id=tenant_context.tenant_id)
             await telegram_service.send_message(chat_id, "Извините, бот для этого салона еще не настроен (не указан ID салона).")
             return None

        return {"tenant": tenant_context, "user": user_context}

    except Exception as e:
        logger.error("Failed to load context from Supabase", error=str(e), exc_info=True)
        return None

async def process_chat(chat_id: int, user_id: int, user_name: str):
    """
    Process buffered messages for a chat.
    """
    try:
        await asyncio.sleep(DEBOUNCE_TIME)

        rows = await get_messages(chat_id)
        if not rows:
            return

        text = "\n".join([r["text"] for r in rows])
        logger.info("Processing batch", chat_id=chat_id, text=text)

        # 1. Load REAL context from Supabase
        context = await load_context(user_id, user_name, chat_id)
        if not context:
            # Error message is sent inside load_context
            return

        # 2. Invoke Graph with the loaded context
        # Pass tenant_id/user_id in config for checkpointer
        config = {
            "configurable": {
                "thread_id": str(chat_id),
                "tenant_id": context["tenant"].tenant_id,
                "user_id": context["user"].user_id
            }
        }
        inputs = {
            "messages": [HumanMessage(content=text)],
            "tenant": context["tenant"],
            "user": context["user"],
            "booking": BookingDraft(),
        }

        result = await app_graph.ainvoke(inputs, config=config)

        # 3. Send Response
        if result.get("messages"):
            last_message = result["messages"][-1]
            if last_message.content:
                response_text = last_message.content

                # Check for UI Payload (Rich Interface)
                # Assuming state is returned in result or accessible.
                # Standard LangGraph .invoke returns the final state.
                state = result

                ui_payload = state.get("ui_payload")
                if ui_payload and ui_payload.get("type") == "slots_keyboard":
                     await telegram_service.send_slots_keyboard(
                        chat_id,
                        text=response_text,
                        slots=ui_payload["data"]
                    )
                else:
                    await telegram_service.send_message(chat_id, response_text)

        # 4. Clear buffer
        await clear_messages(chat_id)

    except Exception as e:
        logger.error("Error processing chat", chat_id=chat_id, error=str(e), exc_info=True)
        try:
            await telegram_service.send_message(chat_id, "Произошла внутренняя ошибка. Я уже сообщил разработчикам. Пожалуйста, попробуйте еще раз чуть позже.")
        except Exception as send_e:
            logger.error("Failed to send error message to user", chat_id=chat_id, error=str(send_e))
    finally:
        debounce_tasks.pop(chat_id, None)

@app.get("/")
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME}

@app.post("/webhook")
async def telegram_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Handle incoming Telegram updates.
    """
    try:
        payload = await request.json()
        logger.info("Webhook received", payload=payload)

        user_message = payload.get("message") or payload.get("callback_query", {}).get("message")
        if not user_message:
            return {"status": "ok", "detail": "Not a message or callback query"}

        chat_id = user_message["chat"]["id"]
        user_id = user_message["from"]["id"]
        user_name = user_message["from"].get("first_name", "")

        text_content = ""
        is_callback = False

        if "callback_query" in payload:
            callback_query = payload["callback_query"]
            text_content = callback_query.get("data", "")
            callback_query_id = callback_query["id"]
            logger.info("Callback query received", chat_id=chat_id, data=text_content)
            await telegram_service.answer_callback(callback_query_id)
            is_callback = True

        elif "message" in payload:
            message = payload["message"]
            if message.get("text"):
                text_content = message["text"]

                # --- Dumb Pre-check (Anti-Spam) ---
                if len(text_content) > 2000:
                    logger.warning("Message too long, rejected", chat_id=chat_id, len=len(text_content))
                    return {"status": "ok", "detail": "Message too long"}

            elif message.get("voice"):
                # Voice Handling
                voice = message["voice"]
                file_id = voice["file_id"]
                logger.info("Voice detected", file_id=file_id)

                file_path = await telegram_service.get_file_path(file_id)
                if file_path:
                    voice_data = await telegram_service.download_file(file_path)
                    if voice_data:
                        transcribed_text = await transcriber_service.transcribe_audio(voice_data)
                        if transcribed_text:
                            text_content = f"[Voice]: {transcribed_text}"
                            logger.info("Voice transcribed", text=text_content)
                        else:
                             await telegram_service.send_message(chat_id, "Извините, не удалось распознать голосовое сообщение. Пожалуйста, напишите текстом.")
                    else:
                         logger.error("Failed to download voice file")
                else:
                     logger.error("Failed to get voice file path")

        if text_content:
            await add_message(chat_id, text_content)

            if chat_id in debounce_tasks and not is_callback:
                debounce_tasks[chat_id].cancel()

            # Process immediately for callbacks, or with debounce for text
            task = asyncio.create_task(process_chat(chat_id, user_id, user_name))
            debounce_tasks[chat_id] = task

        return {"status": "ok"}

    except Exception as e:
        logger.error("Webhook processing error", error=str(e), exc_info=True)
        return {"status": "error", "detail": str(e)}

@app.post("/yclients-webhook")
async def yclients_webhook(request: Request, background_tasks: BackgroundTasks):
    """
    Handle incoming YClients webhooks.
    """
    try:
        payload = await request.json()
        # Import here to avoid circular imports or path issues if possible,
        # but better to import at top if path is correct.
        # Assuming running as `uvicorn app.main:app` from root.
        from background.guardian import process_yclients_webhook

        background_tasks.add_task(process_yclients_webhook, payload)
        return {"status": "ok"}
    except Exception as e:
        logger.error("YClients webhook error", error=str(e))
        return {"status": "error"}

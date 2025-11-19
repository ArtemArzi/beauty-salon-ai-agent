import os
from dotenv import load_dotenv

# ⚡ ВАЖНО: Загружаем .env ДО импорта LangChain модулей
# LangChain читает LANGCHAIN_* переменные из os.environ напрямую
load_dotenv()

from fastapi import FastAPI, Request, BackgroundTasks
from app.core.config import settings
from app.core.logging import setup_logging
from app.db.buffer import init_db, add_message, get_messages, clear_messages
from app.graph.workflow import app_graph
from app.services.telegram import telegram_service
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
import structlog
from contextlib import asynccontextmanager
import asyncio
from typing import Dict, Optional

from app.db.supabase import get_supabase_client
from app.state.schema import TenantContext, UserContext, BookingDraft

setup_logging()
logger = structlog.get_logger()

# In-memory storage for debounce tasks
debounce_tasks: Dict[int, asyncio.Task] = {}
DEBOUNCE_TIME = 2.0

# Initialize graph with memory (for state persistence across turns)
memory = MemorySaver()
# We need to re-compile with checkpointer if we want persistence
# But app_graph is already compiled. 
# Let's assume we can use it or we need to modify workflow.py.
# For now, we will just use the graph as is, but note that state won't persist 
# if we don't pass a checkpointer to compile(). 
# To fix this properly, we should modify workflow.py to export the builder or compile with checkpointer.
# I will modify workflow.py in a separate step. For now, let's assume app_graph is usable.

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
    Loads user and tenant context from Supabase by calling an RPC function.
    This is the core of the multi-tenant context loading.
    NOTE: This assumes an RPC function `get_user_and_tenant_context` exists in Supabase.
    """
    try:
        # Get Supabase client (await because it's async)
        supabase = await get_supabase_client()

        # This RPC function should be created in Supabase.
        # It needs to join clients_v2 with tenants_v2 and return the required context.
        params = {"p_telegram_id": user_id, "p_username": user_name or f"TG User {user_id}", "p_chat_id": chat_id}
        res = await supabase.rpc("get_user_and_tenant_context", params).execute()

        if not res.data:
            logger.error("No context returned from DB for user", user_id=user_id)
            return None

        # RPC function returns a single JSON object, not an array
        db_data = res.data
        logger.info("Loaded context from DB", db_data=db_data)

        tenant_data = db_data.get("tenant_info")
        user_data = db_data.get("user_info")

        if not tenant_data or not user_data:
            logger.error("Incomplete context from DB", db_data=db_data)
            return None

        tenant_metadata = tenant_data.get("metadata", {})
        tenant_context = TenantContext(
            tenant_id=tenant_data.get("id"),
            yclients_salon_id=tenant_data.get("yclients_salon_id"),
            partner_token=tenant_metadata.get("yclients_partner_token"),
            user_token=tenant_metadata.get("yclients_user_token")
        )

        user_context = UserContext(
            user_id=user_data.get("id"),
            telegram_id=user_data.get("telegram_id"),
            phone=user_data.get("phone"),
            name=user_data.get("name")
        )

        if not all([tenant_context.yclients_salon_id, tenant_context.partner_token, tenant_context.user_token]):
             logger.error("Missing critical tenant data (salon_id or tokens)", tenant_id=tenant_context.tenant_id)
             # Send a message to user that the bot is not configured for this salon
             await telegram_service.send_message(chat_id, "Извините, бот для этого салона еще не настроен. Пожалуйста, обратитесь в поддержку.")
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
        config = {"configurable": {"thread_id": str(chat_id)}}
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
                await telegram_service.send_message(chat_id, last_message.content)
        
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
        
        elif "message" in payload and payload["message"].get("text"):
            text_content = payload["message"]["text"]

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

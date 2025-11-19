#!/usr/bin/env python3
"""
Тест интеграции с LangSmith.
Запускает простой workflow и проверяет, что трейсы отправляются в LangSmith.
"""
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

async def test_langsmith():
    """Тестирует LangSmith трейсинг"""

    # Проверяем переменные окружения
    tracing_enabled = os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true"
    api_key = os.getenv("LANGCHAIN_API_KEY")
    project = os.getenv("LANGCHAIN_PROJECT", "beauty-salon-bot")

    print("🔍 LangSmith Configuration:")
    print(f"   LANGCHAIN_TRACING_V2: {tracing_enabled}")
    print(f"   LANGCHAIN_API_KEY: {'✅ Set' if api_key else '❌ Not set'}")
    print(f"   LANGCHAIN_PROJECT: {project}")
    print()

    if not tracing_enabled:
        print("⚠️  LangSmith tracing is disabled. Set LANGCHAIN_TRACING_V2=true in .env")
        return

    if not api_key:
        print("⚠️  LANGCHAIN_API_KEY not set. Get it from https://smith.langchain.com/settings")
        return

    print("✅ LangSmith is configured!")
    print()
    print("🚀 Running test workflow...")
    print()

    # Импортируем graph после загрузки .env
    from app.graph.builder import create_graph
    from app.state.schema import AgentState, TenantContext, UserContext
    from langchain_core.messages import HumanMessage

    # Создаем тестовый контекст
    tenant = TenantContext(
        tenant_id="test-tenant",
        yclients_salon_id=123456,
        partner_token="test-partner-token",
        user_token="test-user-token"
    )

    user = UserContext(
        user_id="test-user",
        phone="79991234567",
        name="Тестовый Клиент"
    )

    # Создаем graph
    graph = create_graph()

    # Тестовый запрос
    initial_state = AgentState(
        messages=[HumanMessage(content="Привет! Хочу записаться на маникюр завтра в 14:00")],
        tenant=tenant,
        user=user
    )

    print("📝 Test request: 'Привет! Хочу записаться на маникюр завтра в 14:00'")
    print()

    # Запускаем graph
    result = await graph.ainvoke(initial_state)

    print("✅ Workflow completed!")
    print()
    print(f"📊 Check your traces at: https://smith.langchain.com/o/default/projects/p/{project}")
    print()
    print("Response:", result.get("messages", [])[-1].content if result.get("messages") else "No response")

if __name__ == "__main__":
    asyncio.run(test_langsmith())

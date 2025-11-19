#!/usr/bin/env python3
"""
Простой тест LangSmith трейсинга.
Отправляет один LLM запрос и проверяет появился ли trace.
"""
import os
import asyncio
from dotenv import load_dotenv

load_dotenv()

async def main():
    print("=" * 60)
    print("🧪 ПРОСТОЙ ТЕСТ LANGSMITH ТРЕЙСИНГА")
    print("=" * 60)
    print()

    # Проверяем настройки
    tracing = os.getenv("LANGCHAIN_TRACING_V2", "false")
    api_key = os.getenv("LANGCHAIN_API_KEY", "")
    project = os.getenv("LANGCHAIN_PROJECT", "default")

    print(f"📋 Конфигурация:")
    print(f"   LANGCHAIN_TRACING_V2: {tracing}")
    print(f"   LANGCHAIN_API_KEY: {api_key[:30]}..." if len(api_key) > 30 else f"   LANGCHAIN_API_KEY: {api_key}")
    print(f"   LANGCHAIN_PROJECT: {project}")
    print()

    if tracing.lower() != "true":
        print("❌ Трейсинг выключен! Установите LANGCHAIN_TRACING_V2=true в .env")
        return

    if not api_key:
        print("❌ API ключ не установлен! Добавьте LANGCHAIN_API_KEY в .env")
        return

    print("✅ Трейсинг включен!")
    print()

    # Простой LLM вызов
    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage

        print("🤖 Отправляем LLM запрос...")

        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.0
        )

        # Асинхронный вызов
        response = await llm.ainvoke([
            HumanMessage(content="Скажи 'LangSmith работает!'")
        ])

        print(f"✅ LLM ответил: {response.content}")
        print()
        print("=" * 60)
        print("🎉 ТЕСТ ЗАВЕРШЕН!")
        print("=" * 60)
        print()
        print(f"📊 Проверьте trace в LangSmith:")
        print(f"   https://smith.langchain.com/")
        print()
        print("💡 Советы:")
        print("   - Подождите 10-30 секунд (может быть задержка)")
        print("   - Обновите страницу в браузере")
        print(f"   - Убедитесь что выбран проект: '{project}'")
        print("   - Поищите trace по тексту: 'LangSmith работает'")
        print()

    except Exception as e:
        print(f"❌ ОШИБКА: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(main())

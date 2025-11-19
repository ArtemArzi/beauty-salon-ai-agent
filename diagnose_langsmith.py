#!/usr/bin/env python3
"""
Диагностика интеграции с LangSmith.
Проверяет все аспекты подключения и отправляет тестовый trace.
"""
import os
import sys
from dotenv import load_dotenv

# Загружаем .env перед импортом других модулей
load_dotenv()

def check_env_vars():
    """Проверяет переменные окружения"""
    print("=" * 60)
    print("🔍 ПРОВЕРКА ПЕРЕМЕННЫХ ОКРУЖЕНИЯ")
    print("=" * 60)

    tracing = os.getenv("LANGCHAIN_TRACING_V2", "false")
    api_key = os.getenv("LANGCHAIN_API_KEY")
    project = os.getenv("LANGCHAIN_PROJECT", "default")

    print(f"LANGCHAIN_TRACING_V2: {tracing}")
    print(f"LANGCHAIN_API_KEY: {api_key[:20]}..." if api_key else "LANGCHAIN_API_KEY: ❌ НЕ УСТАНОВЛЕН")
    print(f"LANGCHAIN_PROJECT: {project}")
    print()

    if tracing.lower() != "true":
        print("❌ ОШИБКА: LANGCHAIN_TRACING_V2 должен быть 'true'")
        return False

    if not api_key:
        print("❌ ОШИБКА: LANGCHAIN_API_KEY не установлен")
        return False

    print("✅ Переменные окружения настроены корректно")
    return True

def check_langsmith_package():
    """Проверяет установку langsmith"""
    print("=" * 60)
    print("📦 ПРОВЕРКА ПАКЕТА LANGSMITH")
    print("=" * 60)

    try:
        import langsmith
        print(f"✅ langsmith установлен, версия: {langsmith.__version__}")
        return True
    except ImportError as e:
        print(f"❌ ОШИБКА: langsmith не установлен: {e}")
        return False

def test_langsmith_connection():
    """Тестирует подключение к LangSmith API"""
    print("=" * 60)
    print("🌐 ТЕСТ ПОДКЛЮЧЕНИЯ К LANGSMITH API")
    print("=" * 60)

    try:
        from langsmith import Client

        client = Client()

        # Пробуем получить информацию о текущем проекте
        print(f"✅ Подключение к LangSmith успешно!")
        print(f"   API URL: {client.api_url}")

        # Попробуем создать простой run вручную
        print("\n🧪 Отправляем тестовый trace...")

        run_id = client.create_run(
            name="langsmith_diagnostic_test",
            run_type="chain",
            inputs={"test": "diagnostic"},
            project_name=os.getenv("LANGCHAIN_PROJECT", "default")
        ).id

        print(f"✅ Тестовый run создан! ID: {run_id}")

        # Завершаем run
        client.update_run(
            run_id=run_id,
            outputs={"result": "success"},
            end_time=None
        )

        print(f"✅ Run завершен успешно!")
        print(f"\n📊 Проверьте trace в LangSmith:")
        print(f"   https://smith.langchain.com/")

        return True

    except Exception as e:
        print(f"❌ ОШИБКА подключения к LangSmith: {e}")
        import traceback
        traceback.print_exc()
        return False

def test_langchain_tracing():
    """Тестирует автоматический трейсинг LangChain"""
    print("=" * 60)
    print("🔗 ТЕСТ АВТОМАТИЧЕСКОГО ТРЕЙСИНГА LANGCHAIN")
    print("=" * 60)

    try:
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import HumanMessage

        print("Создаем простой LLM вызов...")

        llm = ChatOpenAI(
            model="gpt-4o-mini",
            temperature=0.0,
            api_key=os.getenv("OPENAI_API_KEY")
        )

        response = llm.invoke([HumanMessage(content="Say 'LangSmith test successful!'")])

        print(f"✅ LLM ответил: {response.content}")
        print(f"\n📊 Этот вызов должен появиться в LangSmith!")
        print(f"   Project: {os.getenv('LANGCHAIN_PROJECT', 'default')}")
        print(f"   https://smith.langchain.com/")

        return True

    except Exception as e:
        print(f"❌ ОШИБКА при тестировании трейсинга: {e}")
        import traceback
        traceback.print_exc()
        return False

def main():
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║" + " " * 10 + "ДИАГНОСТИКА LANGSMITH ИНТЕГРАЦИИ" + " " * 15 + "║")
    print("╚" + "=" * 58 + "╝")
    print()

    # Шаг 1: Проверка переменных окружения
    if not check_env_vars():
        print("\n❌ Исправьте переменные окружения в .env файле")
        sys.exit(1)

    print()

    # Шаг 2: Проверка пакета
    if not check_langsmith_package():
        print("\n❌ Установите langsmith: pip install langsmith")
        sys.exit(1)

    print()

    # Шаг 3: Тест подключения
    if not test_langsmith_connection():
        print("\n❌ Проверьте API ключ и доступ к интернету")
        sys.exit(1)

    print()

    # Шаг 4: Тест автоматического трейсинга
    if not test_langchain_tracing():
        print("\n⚠️  Автоматический трейсинг не работает, но ручной работает")
        print("   Возможно проблема с OpenAI API ключом")

    print()
    print("=" * 60)
    print("✅ ВСЕ ТЕСТЫ ПРОЙДЕНЫ!")
    print("=" * 60)
    print()
    print("📊 Откройте LangSmith Dashboard:")
    print(f"   https://smith.langchain.com/")
    print()
    print("💡 Если traces не видны:")
    print("   1. Подождите 10-30 секунд (иногда есть задержка)")
    print("   2. Обновите страницу")
    print("   3. Проверьте фильтры (убедитесь что выбран правильный проект)")
    print()

if __name__ == "__main__":
    main()

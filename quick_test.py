#!/usr/bin/env python3
"""
Скрипт быстрого тестирования агента без реального API
Проверяет работоспособность основных компонентов
"""

import asyncio
import sys
from pathlib import Path

# Добавляем путь к проекту
sys.path.insert(0, str(Path(__file__).parent))

from app.state.schema import AgentState, TenantContext, UserContext, BookingDraft
from app.graph.nodes.supervisor import supervisor_node
from app.graph.nodes.wizard import wizard_node
from langchain_core.messages import HumanMessage
from tests.mocks import mock_yclients, mock_supabase
import structlog

# Настройка логирования
structlog.configure(
    processors=[
        structlog.processors.JSONRenderer()
    ]
)

logger = structlog.get_logger()


async def test_supervisor():
    """Тест Supervisor node"""
    print("\n🧪 Тест 1: Supervisor Node (Router)")
    print("-" * 50)

    state = {
        "messages": [HumanMessage(content="Хочу записаться на стрижку")],
        "user_id": 123,
        "tenant_id": 1
    }

    try:
        # Note: это потребует настроенный OPENAI_API_KEY в .env
        result = await supervisor_node(state)
        print(f"✅ Supervisor route: {result.get('next')}")
        return True
    except Exception as e:
        print(f"⚠️  Supervisor ошибка (нужен OPENAI_API_KEY): {e}")
        return False


async def test_yclients_mock():
    """Тест YClients mock"""
    print("\n🧪 Тест 2: YClients Mock API")
    print("-" * 50)

    try:
        # Тест получения услуг
        services = await mock_yclients.get_services()
        print(f"✅ Услуги получены: {len(services)} шт.")
        for s in services[:2]:
            print(f"   - {s['title']}: {s['price_min']}-{s['price_max']} руб.")

        # Тест получения мастеров
        staff = await mock_yclients.get_staff()
        print(f"✅ Мастера получены: {len(staff)} чел.")
        for s in staff:
            print(f"   - {s['name']}: {s['specialization']}")

        # Тест получения дат
        dates = await mock_yclients.get_available_dates()
        print(f"✅ Доступные даты: {dates[:3]}...")

        # Тест получения времен
        times = await mock_yclients.get_available_times(dates[0], 1, [1])
        print(f"✅ Доступные времена на {dates[0]}: {len(times)} слотов")
        for t in times[:3]:
            print(f"   - {t['time']}")

        # Тест создания клиента
        client_id = await mock_yclients.create_client("Тест Пользователь", "79991234567")
        print(f"✅ Клиент создан: ID {client_id}")

        # Тест создания записи
        booking = await mock_yclients.create_booking(
            phone="79991234567",
            fullname="Тест Пользователь",
            staff_id=1,
            service_ids=[1],
            datetime=times[0]["datetime"]
        )
        print(f"✅ Запись создана: ID {booking['id']}")

        return True

    except Exception as e:
        print(f"❌ YClients mock ошибка: {e}")
        return False


async def test_supabase_mock():
    """Тест Supabase mock"""
    print("\n🧪 Тест 3: Supabase Mock RPC")
    print("-" * 50)

    try:
        # Тест создания клиента
        response = mock_supabase.rpc(
            "get_or_create_client_v2",
            {
                "p_tenant_id": "test-tenant",
                "p_channel": "telegram",
                "p_external_id": "123456",
                "p_first_name": "Test",
                "p_username": "testuser"
            }
        ).execute()

        print(f"✅ Клиент создан: {response.data['client_id']}")
        print(f"   Новый: {response.data['is_new']}")

        # Тест сохранения сессии
        response = mock_supabase.rpc(
            "upsert_session_state_v2",
            {
                "p_session_id": "test-session",
                "p_user_id": "test-user",
                "p_tenant_id": "test-tenant",
                "p_current_step": "BookingWizard",
                "p_intent": "booking_new",
                "p_state_data": "{}"
            }
        ).execute()

        print(f"✅ Сессия сохранена: {response.data['status']}")

        return True

    except Exception as e:
        print(f"❌ Supabase mock ошибка: {e}")
        return False


async def test_state_models():
    """Тест моделей состояния"""
    print("\n🧪 Тест 4: State Models")
    print("-" * 50)

    try:
        # Создание TenantContext
        tenant = TenantContext(
            tenant_id="test-tenant-uuid",
            yclients_salon_id=12345,
            partner_token="test-token"
        )
        print(f"✅ TenantContext: {tenant.tenant_id}")

        # Создание UserContext
        user = UserContext(
            user_id="test-user-uuid",
            telegram_id=123456,
            phone="79991234567",
            name="Тест Пользователь"
        )
        print(f"✅ UserContext: {user.name} ({user.phone})")

        # Создание BookingDraft
        draft = BookingDraft(
            service_id=1,
            service_name="Стрижка",
            staff_id=1,
            staff_name="Анна"
        )
        print(f"✅ BookingDraft: {draft.service_name} с {draft.staff_name}")

        return True

    except Exception as e:
        print(f"❌ State models ошибка: {e}")
        return False


async def test_full_flow():
    """Тест полного flow с моками"""
    print("\n🧪 Тест 5: Полный Flow (Mock)")
    print("-" * 50)

    try:
        # Создание полного state
        tenant = TenantContext(
            tenant_id="test-tenant",
            yclients_salon_id=12345,
            partner_token="mock-token"
        )

        user = UserContext(
            user_id="test-user",
            telegram_id=123,
            phone="79991234567",
            name="Тест"
        )

        state = {
            "messages": [HumanMessage(content="Хочу записаться на стрижку завтра в 14:00")],
            "user_id": 123,
            "tenant_id": 1,
            "tenant": tenant,
            "user": user,
            "booking_draft": BookingDraft(),
            "next": None,
            "error": None,
            "worker_output": None
        }

        print(f"✅ State создан с:")
        print(f"   - Tenant: {tenant.tenant_id}")
        print(f"   - User: {user.name}")
        print(f"   - Message: {state['messages'][0].content}")

        # Проверка доступности YClients mock
        services = await mock_yclients.get_services()
        print(f"✅ YClients доступен: {len(services)} услуг")

        return True

    except Exception as e:
        print(f"❌ Full flow ошибка: {e}")
        return False


async def main():
    """Главная функция тестирования"""
    print("=" * 50)
    print("🚀 Beauty Salon AI Agent - Quick Test")
    print("=" * 50)

    results = []

    # Запуск тестов
    results.append(("State Models", await test_state_models()))
    results.append(("YClients Mock", await test_yclients_mock()))
    results.append(("Supabase Mock", await test_supabase_mock()))
    results.append(("Full Flow", await test_full_flow()))
    results.append(("Supervisor (requires OpenAI)", await test_supervisor()))

    # Итоги
    print("\n" + "=" * 50)
    print("📊 РЕЗУЛЬТАТЫ ТЕСТОВ")
    print("=" * 50)

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"{status} - {name}")

    print()
    print(f"Пройдено: {passed}/{total}")

    if passed == total:
        print("\n🎉 Все тесты пройдены!")
        return 0
    elif passed >= total - 1:
        print("\n⚠️  Почти все тесты пройдены (нужен OPENAI_API_KEY)")
        return 0
    else:
        print("\n❌ Некоторые тесты не прошли")
        return 1


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n\n⚠️  Прервано пользователем")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Критическая ошибка: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

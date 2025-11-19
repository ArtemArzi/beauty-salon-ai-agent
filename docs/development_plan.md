# План Разработки AI-агента для Бьюти-салонов

Этот документ описывает этапы разработки SaaS-решения для автоматизации записи в салоны красоты.

## Этап 1: Настройка и Фундамент

Цель: Подготовить окружение, настроить базы данных и базовый веб-сервер.

### 1.1. Инициализация проекта
- [ ] Создать структуру директорий (`app/`, `background/`, `docs/` и т.д.).
- [ ] Создать `.gitignore` и `requirements.txt`.
- [ ] Настроить виртуальное окружение.

### 1.2. Конфигурация и Логирование
- [ ] Реализовать `app/core/config.py` (Pydantic Settings для `.env`).
- [ ] Настроить `app/core/logging.py` (structlog, JSON формат).

### 1.3. Базы Данных
- [ ] Настроить клиент Supabase (`app/db/supabase.py`).
- [ ] Реализовать локальный буфер SQLite (`app/db/buffer.py`) с `aiosqlite`.
- [ ] Создать таблицы и RPC функции в Supabase (согласно `docs/02_Database_and_State.md`).

### 1.4. Базовый Webhook Handler
- [ ] Создать `app/main.py` с FastAPI.
- [ ] Реализовать эндпоинт `/webhook` для Telegram.
- [ ] Реализовать логику сохранения входящих сообщений в SQLite буфер.

## Этап 2: Внешние Интеграции (Services)

Цель: Реализовать клиенты для взаимодействия с внешними API.

### 2.1. YClients Client
- [ ] Реализовать `app/services/yclients.py`.
- [ ] Методы чтения: `get_available_dates`, `get_available_times`, `get_services`, `get_staff`.
- [ ] Методы записи: `search_client`, `create_client`, `create_booking`.
- [ ] Обработка ошибок и типизация (Pydantic models).

### 2.2. Telegram Service
- [ ] Реализовать `app/services/telegram.py`.
- [ ] Методы: `send_message`, `send_slots_keyboard`, `answer_callback`.

## Этап 3: Логика Агента (LangGraph)

Цель: Реализовать "мозги" бота, граф состояний и воркеры.

### 3.1. State & Models
- [ ] Определить Pydantic модели в `app/state/schema.py` (`AgentState`, `BookingDraft`, `ParserResult` и т.д.).

### 3.2. Supervisor (Router)
- [ ] Реализовать `app/graph/nodes/supervisor.py`.
- [ ] Настроить промпт для классификации интентов.
- [ ] Реализовать логику извлечения параметров.

### 3.3. Workers (Исполнители)
- [ ] **Booking Wizard:** `app/graph/nodes/wizard.py` (сбор параметров).
- [ ] **Slot Hunter:** `app/graph/nodes/slot_hunter.py` (поиск слотов, fuzzy search).
- [ ] **Booking Manager:** `app/graph/nodes/booking_manager.py` (отмена/перенос).
- [ ] **Wishlist & Advisor:** `app/graph/nodes/wishlist.py`, `app/graph/nodes/advisor.py`.

### 3.4. Speaker (Generator)
- [ ] Реализовать `app/graph/nodes/speaker.py`.
- [ ] Настроить промпт для генерации финального ответа.

### 3.5. Сборка Графа
- [ ] Реализовать `app/graph/workflow.py`.
- [ ] Настроить переходы (Conditional Edges).
- [ ] Интегрировать граф в `app/main.py` (чтение из буфера -> запуск графа).

## Этап 4: Фоновые Задачи и Тестирование

Цель: Реализовать асинхронные процессы и стабилизировать систему.

### 4.1. Background Tasks
- [ ] **Wishlist Checker:** `background/wishlist_checker.py` (мониторинг слотов).
- [ ] **Booking Guardian:** `background/guardian.py` (обработка вебхуков YClients).

### 4.2. Тестирование и Отладка
- [ ] Написать тесты для воркеров.
- [ ] Провести интеграционное тестирование с реальными API (или моками).
- [ ] Настроить логирование траекторий (`log_trajectory_step_v2`).

## Этап 5: Деплой
- [ ] Подготовить Dockerfile (опционально).
- [ ] Инструкции по развертыванию.

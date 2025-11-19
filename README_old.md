# 🤖 Beauty Salon AI Agent

AI-агент для автоматизации записи в бьюти-салоны. Проект на Python с использованием LangGraph, FastAPI, и интеграцией с Telegram, YClients, и Supabase.

## 🚀 Быстрый Старт

### 1. Установка Зависимостей

```bash
# Создайте виртуальное окружение
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate  # Windows

# Установите зависимости
pip install -r requirements.txt
```

### 2. Настройка Окружения

#### Вариант A: Автоматическая настройка (рекомендуется)

```bash
python setup_test_env.py
```

Скрипт проведет вас через процесс настройки и создаст `.env` файл.

#### Вариант B: Ручная настройка

```bash
# Скопируйте пример
cp .env.test .env

# Отредактируйте .env и добавьте ключи
nano .env  # или любой другой редактор
```

### 3. Получение API Ключей

#### 🤖 OpenAI API Key (ОБЯЗАТЕЛЬНО)

1. Перейдите на https://platform.openai.com/api-keys
2. Войдите или зарегистрируйтесь
3. Нажмите "Create new secret key"
4. Скопируйте ключ (формат: `sk-proj-...`)
5. Вставьте в `.env`:
   ```
   OPENAI_API_KEY=sk-proj-ваш-ключ-здесь
   ```

#### 📱 Telegram Bot Token (ОБЯЗАТЕЛЬНО)

1. Откройте Telegram и найдите [@BotFather](https://t.me/BotFather)
2. Отправьте команду `/newbot`
3. Следуйте инструкциям (выберите имя и username)
4. Скопируйте токен (формат: `123456789:ABC...`)
5. Вставьте в `.env`:
   ```
   TELEGRAM_BOT_TOKEN=123456789:ваш-токен-здесь
   ```

#### 🗄️ Supabase (для production)

1. Перейдите на https://supabase.com/
2. Создайте новый проект
3. Перейдите в Settings → API
4. Скопируйте:
   - Project URL → `SUPABASE_URL`
   - `anon` public key → `SUPABASE_KEY`

**Для тестирования можно использовать моковые значения** - см. `.env.test`

#### 💅 YClients (для production)

Получите `YCLIENTS_PARTNER_TOKEN` у владельца салона.

**Для тестирования можно использовать моковые значения**.

---

## 🧪 Тестирование

### Быстрый Тест (без реальных API)

```bash
python quick_test.py
```

Этот скрипт проверит:
- ✅ Модели состояния (TenantContext, UserContext, BookingDraft)
- ✅ YClients Mock API
- ✅ Supabase Mock RPC
- ✅ Полный flow с моками
- ⚠️ Supervisor (требует OPENAI_API_KEY)

### Pytest Тесты

```bash
# Все тесты
pytest tests/

# С выводом
pytest tests/ -v

# Конкретный файл
pytest tests/test_integration.py -v
```

### Проверка Конфигурации

```bash
# Проверить .env
cat .env

# Проверить, что все ключи на месте
python -c "from app.core.config import settings; print(f'OpenAI: {settings.OPENAI_API_KEY[:10]}...')"
```

---

## 🏃 Запуск Сервера

### Локальный Сервер

```bash
uvicorn app.main:app --reload --port 8000
```

Сервер будет доступен на http://localhost:8000

Документация API: http://localhost:8000/docs

### Настройка Webhook (для Telegram)

#### Шаг 1: Запустите ngrok

```bash
ngrok http 8000
```

Скопируйте HTTPS URL (например: `https://abc123.ngrok-free.app`)

#### Шаг 2: Установите Webhook

```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/setWebhook?url=<NGROK_URL>/webhook"
```

Пример:
```bash
curl "https://api.telegram.org/bot123456789:ABC.../setWebhook?url=https://abc123.ngrok-free.app/webhook"
```

Ответ должен быть: `{"ok":true,"result":true,"description":"Webhook was set"}`

#### Шаг 3: Проверьте Webhook

```bash
curl "https://api.telegram.org/bot<YOUR_BOT_TOKEN>/getWebhookInfo"
```

---

## 🔍 Observability & Debugging (LangSmith)

Для отладки и мониторинга workflow используется **LangSmith**.

### Быстрая настройка

1. Получите API ключ на https://smith.langchain.com/
2. Добавьте в `.env`:
   ```bash
   LANGCHAIN_TRACING_V2=true
   LANGCHAIN_API_KEY=lsv2_pt_...
   LANGCHAIN_PROJECT=beauty-salon-bot
   ```
3. Запустите тест:
   ```bash
   python test_langsmith.py
   ```

**Что вы увидите:**
- 📊 Визуальные трейсы всех запросов (Wizard → SlotHunter → Speaker)
- ⏱️ Latency каждого шага
- 💰 Стоимость LLM вызовов
- ❌ Ошибки с stack traces
- 🔄 Time-travel debugging (откатить state назад)

Подробнее: [docs/LANGSMITH_SETUP.md](docs/LANGSMITH_SETUP.md)

---

## 🧪 Ручное Тестирование (без Telegram)

Вы можете тестировать бота напрямую через HTTP:

```bash
# Простое сообщение
curl -X POST http://localhost:8000/webhook \
  -H 'Content-Type: application/json' \
  -d '{
    "message": {
      "message_id": 1,
      "from": {"id": 123, "first_name": "Test"},
      "chat": {"id": 123, "type": "private"},
      "text": "Хочу записаться на стрижку"
    }
  }'

# Callback (нажатие на кнопку)
curl -X POST http://localhost:8000/webhook \
  -H 'Content-Type: application/json' \
  -d '{
    "callback_query": {
      "id": "123",
      "from": {"id": 123},
      "message": {"chat": {"id": 123}},
      "data": "book:2025-11-20:14:00"
    }
  }'
```

---

## 📁 Структура Проекта

```
agent_b2c2/
├── app/                      # Основное приложение
│   ├── core/                 # Конфигурация и логирование
│   ├── db/                   # Supabase и SQLite
│   ├── services/             # YClients и Telegram API
│   ├── graph/                # LangGraph nodes
│   │   └── nodes/            # Воркеры (supervisor, wizard, etc.)
│   ├── state/                # Модели состояния
│   └── main.py               # FastAPI entry point
├── background/               # Фоновые задачи
├── tests/                    # Тесты
│   ├── mocks.py              # Mock объекты для тестирования
│   └── test_integration.py   # Интеграционные тесты
├── docs/                     # Документация
├── .env.test                 # Пример конфигурации
├── setup_test_env.py         # Скрипт настройки
├── quick_test.py             # Быстрый тест
└── README.md                 # Этот файл
```

---

## 🔑 Минимальная Конфигурация для Теста

Для локального тестирования достаточно только:

```env
# .env
OPENAI_API_KEY=sk-proj-ваш-ключ
TELEGRAM_BOT_TOKEN=123456:ваш-токен
TELEGRAM_WEBHOOK_SECRET=любая-строка
SUPABASE_URL=http://localhost:54321
SUPABASE_KEY=mock-key
YCLIENTS_PARTNER_TOKEN=mock-token
LLM_MODEL=gpt-4o-mini
LOG_LEVEL=DEBUG
```

Остальные сервисы будут использовать моки.

---

## 🐛 Troubleshooting

### Ошибка: "OPENAI_API_KEY not found"

```bash
# Проверьте .env
cat .env | grep OPENAI_API_KEY

# Убедитесь, что файл называется .env (не .env.test)
ls -la | grep env
```

### Ошибка: "Module not found"

```bash
# Переустановите зависимости
pip install -r requirements.txt

# Проверьте активацию виртуального окружения
which python  # должен быть путь к venv
```

### Бот не отвечает в Telegram

1. Проверьте webhook:
   ```bash
   curl "https://api.telegram.org/bot<TOKEN>/getWebhookInfo"
   ```

2. Проверьте логи сервера:
   ```bash
   # Посмотрите вывод uvicorn
   ```

3. Проверьте, что ngrok работает:
   ```bash
   curl <NGROK_URL>/
   # должен вернуть {"status": "ok"}
   ```

---

## 📚 Дополнительная Документация

- `docs/01_Architecture_and_Stack.md` - Архитектура
- `docs/02_Database_and_State.md` - База данных
- `docs/03_External_Integrations.md` - API интеграции
- `docs/04_Agent_Logic.md` - Логика агента
- `docs/05_Setup_and_Env.md` - Настройка окружения
- `CHANGELOG.md` - История изменений

---

## 🎯 Следующие Шаги

1. ✅ Получите API ключи (OpenAI, Telegram)
2. ✅ Запустите `python quick_test.py`
3. ✅ Запустите `uvicorn app.main:app --reload`
4. ✅ Настройте ngrok и webhook
5. ✅ Протестируйте бота в Telegram
6. 🚀 Настройте production (Supabase, YClients)

---

## 💡 Полезные Команды

```bash
# Запуск тестов
pytest tests/ -v

# Запуск сервера с логами
uvicorn app.main:app --reload --log-level debug

# Проверка кода
python -m py_compile app/**/*.py

# Форматирование
black app/ tests/

# Проверка типов
mypy app/
```

---

## 📞 Поддержка

Если возникли проблемы:
1. Проверьте `.env` конфигурацию
2. Запустите `python quick_test.py`
3. Проверьте логи сервера
4. Посмотрите документацию в `docs/`

---

## 📄 Лицензия

Proprietary - Beauty Salon AI Agent

---

**Готово к тестированию! 🚀**

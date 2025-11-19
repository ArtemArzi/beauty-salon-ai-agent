# ⚡ Быстрый Старт за 5 Минут

## 🎯 Цель
Запустить и протестировать агента локально за 5 минут.

---

## 📋 Чеклист

### 1️⃣ Установка (1 мин)

```bash
cd agent_b2c2
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2️⃣ Получение Ключей (2 мин)

#### OpenAI API Key
1. Откройте: https://platform.openai.com/api-keys
2. Создайте ключ
3. Скопируйте (начинается с `sk-proj-`)

#### Telegram Bot Token
1. Напишите [@BotFather](https://t.me/BotFather) в Telegram
2. Отправьте: `/newbot`
3. Следуйте инструкциям
4. Скопируйте токен (формат: `123456789:ABC...`)

### 3️⃣ Создание .env (30 сек)

```bash
cat > .env << EOF
OPENAI_API_KEY=sk-proj-ВАШ_КЛЮЧ_ЗДЕСЬ
TELEGRAM_BOT_TOKEN=ВАШ_ТОКЕН_ЗДЕСЬ
TELEGRAM_WEBHOOK_SECRET=my-secret-123
SUPABASE_URL=http://localhost:54321
SUPABASE_KEY=mock-key
YCLIENTS_PARTNER_TOKEN=mock-token
LLM_MODEL=gpt-4o-mini
LOG_LEVEL=DEBUG
EOF
```

### 4️⃣ Проверка (30 сек)

```bash
python quick_test.py
```

Должно быть: ✅ 4/5 тестов пройдены (5-й требует OpenAI key)

### 5️⃣ Запуск (1 мин)

```bash
# Терминал 1: Запуск сервера
uvicorn app.main:app --reload

# Терминал 2: Тест
curl http://localhost:8000/
# Ответ: {"status":"ok","app":"BeautyAgent"}
```

---

## 🧪 Быстрое Тестирование

### Вариант A: Через curl (без Telegram)

```bash
curl -X POST http://localhost:8000/webhook \
  -H 'Content-Type: application/json' \
  -d '{
    "message": {
      "chat": {"id": 123},
      "text": "Хочу записаться"
    }
  }'
```

### Вариант B: Через Telegram (рекомендуется)

#### 1. Установите ngrok
```bash
# Mac
brew install ngrok

# Linux
snap install ngrok

# Или скачайте: https://ngrok.com/download
```

#### 2. Запустите ngrok
```bash
ngrok http 8000
```

Скопируйте HTTPS URL (например: `https://abc123.ngrok-free.app`)

#### 3. Установите webhook
```bash
NGROK_URL="ваш_ngrok_url"
BOT_TOKEN="ваш_telegram_token"

curl "https://api.telegram.com/bot${BOT_TOKEN}/setWebhook?url=${NGROK_URL}/webhook"
```

#### 4. Протестируйте
1. Найдите вашего бота в Telegram
2. Отправьте: "Привет"
3. Бот должен ответить!

---

## ❓ Что-то не работает?

### Ошибка: "OPENAI_API_KEY not found"
```bash
# Проверьте .env
cat .env | grep OPENAI

# Должна быть строка:
# OPENAI_API_KEY=sk-proj-...
```

### Ошибка: "Module not found"
```bash
# Переустановите зависимости
pip install -r requirements.txt
```

### Бот не отвечает
```bash
# 1. Проверьте webhook
BOT_TOKEN="ваш_токен"
curl "https://api.telegram.org/bot${BOT_TOKEN}/getWebhookInfo"

# 2. Проверьте логи uvicorn
# Должны быть сообщения "Webhook received"
```

---

## 📊 Что Дальше?

После успешного запуска:

1. **Изучите код**: начните с `app/main.py`
2. **Прочитайте документацию**: `docs/`
3. **Настройте production**: реальные Supabase и YClients
4. **Добавьте функции**: редактируйте `app/graph/nodes/`

---

## 🆘 Помощь

- 📚 Полная документация: `README.md`
- 🔧 Настройка: `docs/05_Setup_and_Env.md`
- 🧪 Тесты: `pytest tests/ -v`
- 💬 Логи: смотрите вывод `uvicorn`

---

**Время: ~5 минут | Сложность: Легко | Статус: Готово к тесту 🚀**

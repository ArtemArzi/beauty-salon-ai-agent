#!/bin/bash
# Скрипт для установки Telegram webhook

# Ваши данные
BOT_TOKEN="7176665944:AAFMaGhoUI1xllwjdppCxe3-H5coZKnyC84"
NGROK_URL="https://6a574a46b177.ngrok-free.app"

echo "🔧 Установка Telegram Webhook"
echo "================================"
echo ""
echo "Bot Token: ${BOT_TOKEN:0:20}..."
echo "Ngrok URL: $NGROK_URL"
echo ""

# Проверка доступности сервера
echo "1️⃣ Проверка локального сервера..."
if curl -s http://localhost:8000/ | grep -q "ok"; then
    echo "✅ Локальный сервер работает"
else
    echo "❌ Локальный сервер не отвечает"
    echo "   Запустите: uvicorn app.main:app --reload"
    exit 1
fi

# Проверка ngrok
echo ""
echo "2️⃣ Проверка ngrok..."
if curl -s "$NGROK_URL/" | grep -q "ok"; then
    echo "✅ Ngrok работает"
else
    echo "❌ Ngrok не отвечает"
    echo "   Запустите: ngrok http 8000"
    exit 1
fi

# Проверка токена бота
echo ""
echo "3️⃣ Проверка токена бота..."
BOT_INFO=$(curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getMe")
if echo "$BOT_INFO" | grep -q '"ok":true'; then
    BOT_USERNAME=$(echo "$BOT_INFO" | grep -o '"username":"[^"]*"' | cut -d'"' -f4)
    echo "✅ Токен валидный - бот: @$BOT_USERNAME"
else
    echo "❌ Токен невалидный"
    echo "   Проверьте BOT_TOKEN"
    exit 1
fi

# Установка webhook
echo ""
echo "4️⃣ Установка webhook..."
WEBHOOK_RESULT=$(curl -s "https://api.telegram.org/bot${BOT_TOKEN}/setWebhook?url=${NGROK_URL}/webhook")

if echo "$WEBHOOK_RESULT" | grep -q '"ok":true'; then
    echo "✅ Webhook установлен успешно!"
else
    echo "❌ Ошибка установки webhook"
    echo "$WEBHOOK_RESULT"
    exit 1
fi

# Проверка webhook
echo ""
echo "5️⃣ Проверка webhook..."
WEBHOOK_INFO=$(curl -s "https://api.telegram.org/bot${BOT_TOKEN}/getWebhookInfo")
echo "$WEBHOOK_INFO" | python3 -m json.tool

echo ""
echo "================================"
echo "🎉 Готово!"
echo ""
echo "Теперь напишите своему боту в Telegram: @$BOT_USERNAME"
echo "Отправьте сообщение: Привет"
echo ""
echo "Смотрите логи в терминале с uvicorn"

# **05\. Настройка и Запуск (Setup & Env)**

## **Обзор**

Этот документ содержит инструкции по настройке локального окружения разработки.  
Здесь описаны переменные окружения (.env) и зависимости (requirements.txt), необходимые для запуска проекта.

## **1\. Переменные Окружения (.env)**

Создай файл .env в корне проекта (рядом с main.py).  
Внимание: Никогда не добавляй .env в Git\! Добавь его в .gitignore.  
\# \--- Application \---  
\# Режим работы: development / production  
APP\_ENV=development  
LOG\_LEVEL=DEBUG

\# \--- Supabase (База Данных) \---  
\# URL твоего проекта Supabase (из настроек API)  
SUPABASE\_URL=\[https://your-project-ref.supabase.co\](https://your-project-ref.supabase.co)  
\# Service Role Key (нужен для обхода RLS и выполнения админских RPC)  
\# ВАЖНО: Не используй Anon Key, так как вся логика идет через RPC от имени сервиса.  
SUPABASE\_SERVICE\_KEY=eyJhbGciOiJIUzI1NiIsInR...

\# \--- AI & LLM \---  
\# Ключ от OpenRouter или OpenAI  
OPENAI\_API\_KEY=sk-or-v1-...  
\# Имя модели (можно менять, например, на x-ai/grok-beta)  
LLM\_MODEL=gpt-4o-mini

\# \--- Telegram \---  
\# Токен бота (от @BotFather)  
TELEGRAM\_BOT\_TOKEN=123456789:AAH...  
\# Секрет для защиты вебхука (произвольная строка, например UUID)  
\# Используется в URL: \[https://your-domain.com/webhook/\](https://your-domain.com/webhook/){TELEGRAM\_WEBHOOK\_SECRET}  
TELEGRAM\_WEBHOOK\_SECRET=my-super-secret-webhook-key

\# \--- YClients (Global Config) \---  
\# Здесь можно хранить мастер-токен партнера, если он общий для всех.  
\# Но чаще токены салонов хранятся в БД (tenants\_v2).  
\# YCLIENTS\_PARTNER\_TOKEN=... 

\# \--- Redis (Опционально, если переедем с SQLite) \---  
\# REDIS\_URL=redis://localhost:6379/0

## **2\. Зависимости (requirements.txt)**

Список Python-библиотек для работы.  
Создай файл requirements.txt в корне.  
\# Web Framework  
fastapi==0.109.0  
uvicorn\[standard\]==0.27.0  
httpx==0.26.0           \# Асинхронный HTTP клиент

\# AI & Graph  
langchain==0.1.0  
langchain-openai==0.0.5 \# Или langchain-anthropic / langchain-community  
langgraph==0.0.10       \# Оркестрация графов  
pydantic==2.5.3         \# Валидация данных (v2)

\# Database  
supabase==2.3.0         \# Клиент Supabase  
aiosqlite==0.19.0       \# Асинхронный SQLite (для буфера)

\# Utilities  
python-dotenv==1.0.1    \# Загрузка .env  
python-dateutil==2.8.2  \# Работа с датами  
rapidfuzz==3.6.1        \# Fuzzy Search (нечеткий поиск)  
structlog==24.1.0       \# Структурированное логирование (JSON logs)

## **3\. Инструкция по запуску (Local Dev)**

### **Шаг 1: Подготовка**

1. Клонируй репозиторий.  
2. Создай виртуальное окружение:  
   python \-m venv venv  
   source venv/bin/activate  \# Mac/Linux  
   \# venv\\Scripts\\activate   \# Windows

3. Установи зависимости:  
   pip install \-r requirements.txt

### **Шаг 2: Настройка БД**

1. Убедись, что файл docs/02\_Database\_and\_State.md выполнен (таблицы и RPC созданы в Supabase).  
2. Добавь тестового тенанта в таблицу tenants\_v2 через SQL Editor в Supabase (или дашборд), чтобы было с чем работать. Получи его UUID.

### **Шаг 3: Запуск сервера**

Запусти FastAPI сервер с авто-перезагрузкой:

uvicorn app.main:app \--reload \--port 8000

Сервер будет доступен по адресу: http://127.0.0.1:8000.  
Документация API (Swagger): http://127.0.0.1:8000/docs.

### **Шаг 4: Туннель (ngrok)**

Чтобы Telegram мог присылать вебхуки на твой локальный комп, нужен туннель.

1. Установи [ngrok](https://ngrok.com/).  
2. Запусти: ngrok http 8000\.  
3. Скопируй HTTPS ссылку (например, https://abc-123.ngrok-free.app).

### **Шаг 5: Регистрация Вебхука**

Выполни GET-запрос в браузере (или через Postman), подставив свой токен и URL от ngrok:

\[https://api.telegram.org/bot\](https://api.telegram.org/bot)\<YOUR\_BOT\_TOKEN\>/setWebhook?url=\<NGROK\_URL\>/webhook/\<TELEGRAM\_WEBHOOK\_SECRET\>

*Ответ должен быть: "Webhook was set".*

## **4\. Структура Git**

Файл .gitignore:

\# Python  
\_\_pycache\_\_/  
\*.py\[cod\]  
venv/  
.env

\# Local DB  
buffer.db

\# IDE  
.vscode/  
.idea/  

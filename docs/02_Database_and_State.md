# **02\. Базы Данных и Состояние Агента (State)**

## **Обзор**

Этот документ описывает слой данных приложения.

1. **SQLite:** Используется как временный буфер для входящих сообщений (debounce), чтобы склеивать разрозненные фразы пользователя.  
2. **Supabase (PostgreSQL):** Долговременное хранилище. Работа с ним ведется **только** через RPC-функции для безопасности и атомарности.  
3. **LangGraph State:** Структура данных в оперативной памяти (Pydantic), которая является "кровеносной системой" агента и передается между узлами графа.

## **1\. Локальный Буфер (SQLite)**

Файл: buffer.db (создается автоматически в корне проекта при запуске).  
Библиотека: aiosqlite.  
**Задача:** Хранить входящие сообщения в течение 2-3 секунд ("окно тишины").

### **Схема таблицы message\_buffer**

CREATE TABLE IF NOT EXISTS message\_buffer (  
    id INTEGER PRIMARY KEY AUTOINCREMENT,  
    chat\_id INTEGER NOT NULL,           \-- Telegram Chat ID  
    user\_id INTEGER NOT NULL,           \-- Telegram User ID  
    text TEXT,                          \-- Текст сообщения  
    message\_id INTEGER,                 \-- ID сообщения в TG (для reply)  
    is\_voice BOOLEAN DEFAULT 0,         \-- Флаг голосового (для будущих фич)  
    created\_at REAL DEFAULT (unixepoch()) \-- Timestamp получения  
);

**Логика работы:**

* **INSERT:** При каждом вебхуке от Telegram.  
* **SELECT:** Процесс-"лидер" выбирает все строки по chat\_id, сортируя по created\_at.  
* **DELETE:** После успешной склейки текста и отправки в Граф, строки удаляются.

## **2\. Основная База (Supabase)**

Используем клиент supabase-py. Прямые SQL-запросы (SELECT \* FROM ...) запрещены архитектурой, кроме чтения справочников. Все мутации — через RPC.

### **Ключевые таблицы (Reference)**

* **tenants\_v2**: Конфигурация салонов.  
  * id (uuid): Внутренний ID тенанта.  
  * yclients\_salon\_id (int): ID филиала в YClients (company\_id).  
  * metadata (jsonb): Хранит partner\_token, user\_token (YClients).  
* **clients\_v2**: Привязка Telegram \<-\> YClients.  
  * id (uuid): Внутренний ID клиента.  
  * telegram\_chat\_id (bigint): ID чата.  
  * yclients\_client\_id (int): ID клиента в CRM.  
  * phone (text): Телефон.  
* **active\_sessions\_v2**: Текущее состояние диалога.  
  * session\_id (uuid).  
  * state\_data (jsonb): Полный дамп AgentState.  
* **user\_ltm\_v2**: Долгосрочная память (Long Term Memory).  
  * preferred\_staff\_id (int).  
  * preferred\_service\_id (int).  
* **wishlist\_v2**: Лист ожидания.  
  * item\_type (service/staff), date\_from, date\_to, status.

### **RPC Функции (Interface)**

Python-код вызывает их как методы: response \= await supabase.rpc('func\_name', params).execute().

#### **A. Вход и Сессия**

* **get\_or\_create\_client\_v2**  
  * *Args:* p\_tenant\_id, p\_channel ('telegram'), p\_external\_id (tg\_id), p\_first\_name, p\_username.  
  * *Returns:* { "client\_id": uuid, "is\_new": bool }.  
* **upsert\_session\_state\_v2**  
  * *Args:* p\_session\_id, p\_user\_id, p\_tenant\_id, p\_current\_step, p\_intent, p\_state\_data (JSON dump стейта).  
  * *Usage:* Вызывать после каждого шага агента для сохранения прогресса (checkpoint).  
* **close\_session\_v2**  
  * *Args:* p\_session\_id, p\_final\_status ('completed'/'abandoned'), p\_summary.  
  * *Usage:* Вызывать после успешной записи или отмены.

#### **B. Данные пользователя**

* **update\_user\_profile\_v2**  
  * *Args:* p\_user\_id, p\_tenant\_id, preferred\_staff\_id, preferred\_service\_id.  
  * *Usage:* Обновлять, если юзер явно сказал "хочу только к Ане".  
* **upsert\_wishlist\_item\_v2**  
  * *Args:* p\_user\_id, p\_tenant\_id, p\_item\_type, p\_date\_from, p\_date\_to.  
  * *Usage:* Воркер Wishlist Manager, если слотов нет.

#### **C. Логирование**

* **log\_trajectory\_step\_v2**  
  * *Args:* p\_session\_id, p\_step\_type ('router'/'worker'), p\_payload (json), p\_step\_order (int).  
  * *Usage:* Для отладки логики бота (Trajectory Evals).

## **3\. LangGraph Agent State (Pydantic)**

Это структура данных, которая "живет" в памяти во время исполнения графа.  
Все модели наследуются от pydantic.BaseModel.

### **Вспомогательные модели**

from typing import Optional, List, Literal, Dict, Any  
from pydantic import BaseModel, Field

\# 1\. Контекст Бронирования (Черновик)  
class BookingDraft(BaseModel):  
    service\_id: Optional\[int\] \= None       \# ID услуги в YClients  
    service\_name: Optional\[str\] \= None     \# Название (для человека)  
    staff\_id: Optional\[int\] \= None         \# ID мастера (0 или None \= любой)  
    staff\_name: Optional\[str\] \= None       \# Имя мастера  
      
    \# Даты и время  
    date: Optional\[str\] \= None             \# YYYY-MM-DD (выбранная дата)  
    time: Optional\[str\] \= None             \# HH:MM (выбранное время)  
    datetime: Optional\[str\] \= None         \# ISO 8601 (YYYY-MM-DDTHH:mm:ss) для API  
      
    \# Результаты поиска (Slot Hunter)  
    found\_slots: List\[Dict\[str, Any\]\] \= \[\] \# Список слотов от YClients

\# 2\. Намерения и Парсинг (от Supervisor)  
class ParserResult(BaseModel):  
    intent: Literal\[  
        "booking\_new",   
        "booking\_cancel",   
        "booking\_reschedule",   
        "join\_wishlist",   
        "consultation",   
        "smalltalk"  
    \]  
    confidence: float \= 0.0  
    missing\_fields: List\[str\] \= \[\]         \# Чего не хватает: \["date", "service"\]  
    completeness: Literal\["complete", "incomplete"\]

\# 3\. Данные Тенанта (Салона)  
class TenantContext(BaseModel):  
    tenant\_id: str                         \# UUID Supabase  
    yclients\_salon\_id: int                 \# ID филиала YClients (company\_id)  
    timezone: str \= "Europe/Moscow"  
    partner\_token: Optional\[str\] \= None    \# Токен для API YClients  
    user\_token: Optional\[str\] \= None       \# Токен пользователя YClients

\# 4\. Данные Пользователя  
class UserContext(BaseModel):  
    user\_id: str                           \# UUID Supabase  
    telegram\_id: int  
    name: Optional\[str\]  
    username: Optional\[str\]  
    phone: Optional\[str\]  
    yclients\_id: Optional\[int\]             \# ID клиента в YClients  
      
    \# LTM (Предпочтения)  
    preferred\_staff\_id: Optional\[int\]  
    preferred\_service\_id: Optional\[int\]

### **Главный State (AgentState)**

Это объект, который передается в workflow.compile().

class AgentState(BaseModel):  
    \# История диалога (стандарт LangChain)  
    messages: List\[Dict\[str, Any\]\] \= \[\]      
      
    \# Текущий шаг (для восстановления контекста)  
    current\_step: str \= "start"              
      
    \# Контексты  
    tenant: TenantContext  
    user: UserContext  
      
    \# Логика агента  
    parser: Optional\[ParserResult\] \= None  
    booking: BookingDraft \= Field(default\_factory=BookingDraft)  
      
    \# UI Флаги  
    show\_slots\_buttons: bool \= False       \# Триггер для Speaker: показать кнопки  
    error\_message: Optional\[str\] \= None    \# Если API вернул ошибку  
      
    \# Метаданные  
    dialog\_id: str                         \# session\_id

## **4\. Маппинг данных (YClients \<-\> App)**

Соответствие полей API YClients (yclients\_endpoint.txt) и нашего AgentState:

| Поле в YClients API | Поле в AgentState | Примечание |
| :---- | :---- | :---- |
| company\_id (path) | state.tenant.yclients\_salon\_id | Обязателен для всех запросов |
| staff\_id | state.booking.staff\_id | Для book\_dates/book\_times. Если "любой", API может требовать 0 или игнор поля. |
| service\_ids\[\] | state.booking.service\_id | API принимает массив, мы пока шлем один ID. |
| date | state.booking.date | Формат YYYY-MM-DD. |
| datetime | state.booking.datetime | Полный ISO формат для book\_record. |
| phone | state.user.phone | Критически важен для book\_record и поиска клиента. |
| Authorization | state.tenant.partner\_token | Bearer токен. |
| User | state.tenant.user\_token | User токен в заголовке. |

## **Инструкция для реализации**

1. **Pydantic:** Используй pydantic версии 2.x (model\_dump вместо dict).  
2. **Сериализация:** Перед сохранением в Supabase (JSONB) конвертируй стейт:  
   state\_json \= state.model\_dump(mode='json')

3. **Безопасность:** Никогда не логируй токены (partner\_token, user\_token) в текстовые файлы логов, но храни их в AgentState в памяти для работы API-клиента.
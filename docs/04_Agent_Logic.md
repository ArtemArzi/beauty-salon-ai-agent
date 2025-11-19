# **04\. Логика Агента (LangGraph Logic)**

## **Обзор**

Этот документ описывает интеллектуальную часть системы (app/graph/).  
Здесь определены промпты для LLM и детерминированная логика (if/else) для переходов между состояниями.  
Архитектура Графа:  
Supervisor (Start) \-\> Router \-\> Worker \-\> Speaker \-\> End

## **1\. Supervisor (Router)**

Файл: app/graph/nodes/supervisor.py  
Модель: OpenAI gpt-4o-mini или x-ai/grok-beta (быстрые и дешевые).  
**Задача:** Классифицировать намерение пользователя и извлечь параметры, даже если они размазаны по диалогу.

### **System Prompt**

Ты — SUPERVISOR для бота салона красоты.  
Твоя задача: Проанализировать сообщение клиента \+ историю диалога и вернуть JSON.

ТЕКУЩИЙ КОНТЕКСТ:  
Салон: {tenant\_name}  
Клиент: {user\_name}  
История последних действий: {recent\_history}

ДОПУСТИМЫЕ INTENTS:  
\- booking\_new: Хочет записаться (новая запись)  
\- booking\_cancel: Отменить существующую запись  
\- booking\_reschedule: Перенести запись  
\- join\_wishlist: Записаться в лист ожидания  
\- consultation: Узнать цены, услуги, адрес  
\- smalltalk: Приветствие, спам, не относится к делу

ПРАВИЛА ИЗВЛЕЧЕНИЯ:  
1\. Нормализуй даты. Если клиент пишет "завтра", верни дату в формате YYYY-MM-DD.  
2\. Если клиент пишет "как обычно", используй:  
   \- service\_id: {preferred\_service\_id}  
   \- staff\_id: {preferred\_staff\_id}  
3\. Если клиент не указал мастера, staff\_id \= null (или 0).  
4\. НЕ придумывай данные. Если даты нет — ставь null.

ВЫХОД (JSON):  
{  
  "intent": "booking\_new",  
  "confidence": 0.9,  
  "parameters": {  
    "service": "стрижка",  
    "staff\_name": "Аня",  
    "date": "2025-11-25",  
    "time": "14:00"  
  },  
  "missing\_fields": \["service"\], // Список того, чего не хватает для брони  
  "completeness": "incomplete"   // complete | incomplete  
}

### **Логика Роутинга (Conditional Edge)**

После выполнения Supervisor, граф делает переход:

| Условие | Куда идем |
| :---- | :---- |
| intent \== "smalltalk" | \-\> **Speaker** (сгенерировать ответ) |
| intent \== "booking\_new" И completeness \== "incomplete" | \-\> **Booking Wizard** |
| intent \== "booking\_new" И completeness \== "complete" | \-\> **Slot Hunter** |
| intent \== "booking\_cancel" | \-\> **Booking Manager** |
| intent \== "join\_wishlist" | \-\> **Wishlist Manager** |
| intent \== "consultation" | \-\> **Advisor** |

## **2\. Booking Wizard (Worker)**

Файл: app/graph/nodes/wizard.py  
Тип: Детерминированный код (Python).  
**Задача:** Собрать недостающие параметры. Работает в цикле: Wizard \-\> Speaker \-\> User Input \-\> Supervisor \-\> Wizard.

**Алгоритм:**

1. Проверить state.parser.missing\_fields.  
2. **Если нет услуги (service):**  
   * Вызвать yclients.get\_services().  
   * Сформировать сообщение: "Какую процедуру делаем?".  
   * Сформировать кнопки: Топ-5 услуг или Категории.  
3. **Если нет мастера (staff):**  
   * Вызвать yclients.get\_staff().  
   * Сформировать сообщение: "К кому запишемся?".  
   * Кнопки: Мастера \+ "Любой мастер".  
4. **Если нет даты (date):**  
   * Сформировать сообщение: "На какой день?".  
   * Кнопки: "Сегодня", "Завтра", "На этой неделе".  
5. **Обновление State:** Записать сформированный вопрос и кнопки в state.ui.

## **3\. Slot Hunter (Worker)**

Файл: app/graph/nodes/slot\_hunter.py  
Тип: Детерминированный код \+ Fuzzy Search.  
**Задача:** Найти слоты в YClients на основе параметров.

**Алгоритм:**

1. **Fuzzy Search:**  
   * Если service\_id пуст, но есть текст "ногти" \-\> найти ближайшую услугу в списке YClients (библиотека rapidfuzz).  
   * Если совпадение \< 40% \-\> вернуть ошибку "Не поняла услугу".  
   * То же самое для мастера.  
2. **Поиск Дат:**  
   * Вызвать yclients.get\_available\_dates(date\_from, date\_to).  
   * Берем топ-2 ближайших доступных дня.  
3. **Поиск Времен:**  
   * Для найденных дней вызвать yclients.get\_available\_times().  
   * Фильтрация: если есть preferred\_time (утро/вечер) \-\> оставить только подходящее.  
   * Оставить топ-3 слота.  
4. **Результат:**  
   * **Успех:** Записать слоты в state.booking.found\_slots. Установить флаг show\_slots\_buttons \= True.  
   * **Неудача:** Записать статус no\_slots. Передать управление в Wishlist Manager (опционально).

## **4\. Booking Manager (Worker)**

**Файл:** app/graph/nodes/booking\_manager.py

**Задача:** Отмена или перенос.

**Алгоритм:**

1. Найти текущие записи клиента через yclients.get\_records(phone=user.phone).  
2. Если записей нет \-\> Сообщение "У вас нет активных записей".  
3. Если записи есть \-\> Показать с кнопками "Отменить".  
4. При нажатии "Отменить" \-\> yclients.delete\_record().

## **5\. Speaker (Generator)**

Файл: app/graph/nodes/speaker.py  
Модель: OpenAI gpt-4o-mini / x-ai.  
**Задача:** Превратить сухой результат работы Воркеров в человеческий текст.

### **System Prompt**

Ты — заботливый администратор салона красоты.  
Твоя задача: Сформировать финальный ответ клиенту на основе JSON-данных от системы.

ВХОДНЫЕ ДАННЫЕ:  
Тип ответа: {response\_type} (offer\_slots | ask\_question | error | success)  
Контекст: {worker\_output}

ПРАВИЛА:  
1\. Тон: Дружелюбный, уважительный, "на вы", но без официоза.  
2\. Краткость: Пиши емко. Не лей воду.  
3\. Факты:  
   \- Если тип offer\_slots: Напиши "Нашла свободные окошки к \[Мастер\] на \[Услуга\]:". Сами слоты НЕ перечисляй текстом, они будут показаны кнопками.  
   \- Если тип success: "Записала вас\! Ждем \[Дата\] в \[Время\]".  
4\. Эмодзи: Используй 1-2 уместных эмодзи (🌿, ✨, 📅).

ЧЕРНОВИК СООБЩЕНИЯ:  
{text\_for\_ai}

## **6\. Сборка Графа (Workflow)**

**Файл:** app/graph/workflow.py

from langgraph.graph import StateGraph, END

def build\_graph():  
    workflow \= StateGraph(AgentState)

    \# Добавляем узлы  
    workflow.add\_node("supervisor", supervisor\_node)  
    workflow.add\_node("wizard", wizard\_node)  
    workflow.add\_node("slot\_hunter", slot\_hunter\_node)  
    workflow.add\_node("booking\_manager", booking\_manager\_node)  
    workflow.add\_node("wishlist", wishlist\_node)  
    workflow.add\_node("advisor", advisor\_node)  
    workflow.add\_node("speaker", speaker\_node)

    \# Точка входа  
    workflow.set\_entry\_point("supervisor")

    \# Условные переходы от Supervisor  
    workflow.add\_conditional\_edges(  
        "supervisor",  
        route\_supervisor, \# Функция-роутер  
        {  
            "wizard": "wizard",  
            "slot\_hunter": "slot\_hunter",  
            "booking\_manager": "booking\_manager",  
            "wishlist": "wishlist",  
            "advisor": "advisor",  
            "speaker": "speaker"  
        }  
    )

    \# Возврат к Speaker от всех воркеров  
    workflow.add\_edge("wizard", "speaker")  
    workflow.add\_edge("slot\_hunter", "speaker")  
    workflow.add\_edge("booking\_manager", "speaker")  
    workflow.add\_edge("wishlist", "speaker")  
    workflow.add\_edge("advisor", "speaker")

    \# Финал  
    workflow.add\_edge("speaker", END)

    return workflow.compile()  

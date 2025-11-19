# LangSmith Integration Guide

LangSmith - платформа для observability и debugging LangGraph workflows.

## 🚀 Быстрый старт

### 1. Получите API ключ

1. Зарегистрируйтесь на https://smith.langchain.com/
2. Перейдите в **Settings → API Keys**
3. Создайте новый API ключ и скопируйте его

### 2. Настройте переменные окружения

Добавьте в ваш `.env` файл:

```bash
# LangSmith Observability
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=lsv2_pt_...  # Ваш API ключ
LANGCHAIN_PROJECT=beauty-salon-bot
```

### 3. Готово!

Трейсинг начнет работать автоматически при следующем запуске приложения.

---

## 🧪 Тестирование

Проверьте, что LangSmith работает:

```bash
python test_langsmith.py
```

Вы увидите:
- ✅ Статус конфигурации
- 📝 Тестовый запрос
- 📊 Ссылку на dashboard в LangSmith

---

## 📊 Что вы увидите в LangSmith

### Traces (Трейсы)
Каждый запрос к боту создает trace, который показывает:

```
Trace: "Хочу записаться на маникюр завтра в 14:00"
├─ 📋 Wizard Node (300ms, $0.001)
│  ├─ LLM: extract_info (200ms)
│  │  Input: {message: "..."}
│  │  Output: {service: "маникюр", date: "завтра", time: "14:00"}
│  └─ LLM: normalize_datetime (100ms)
│     Output: {date: "2025-11-20", time: "14:00"}
│
├─ 🔍 SlotHunter Node (500ms)
│  ├─ YClients API: get_services (200ms)
│  ├─ YClients API: get_staff (150ms)
│  └─ YClients API: get_available_times (150ms)
│
└─ 💬 Speaker Node (400ms, $0.002)
   └─ LLM: generate_response (400ms)
      Output: "Записываю вас на маникюр..."
```

### Metrics (Метрики)
- ⏱️ **Latency**: Сколько времени занял каждый шаг
- 💰 **Cost**: Сколько токенов и денег потрачено на LLM вызовы
- 📈 **Success Rate**: Процент успешных запросов
- ❌ **Errors**: Все ошибки с stack traces

### Datasets (Датасеты)
Можно создавать тестовые датасеты и прогонять через них ваш workflow:

```python
# Пример: создать датасет из реальных запросов
Привет! → Wizard → SlotHunter → Speaker → ✅
Запиши меня на стрижку → Wizard → SlotHunter → Speaker → ✅
Какие у вас услуги? → Wizard → Speaker → ✅
```

---

## 🎯 Как использовать для отладки

### 1. Найдите проблемный trace
В LangSmith dashboard перейдите в раздел **Traces** и найдите failed/slow requests.

### 2. Откройте trace
Кликните на trace, чтобы увидеть:
- Все шаги workflow (Wizard → SlotHunter → Speaker)
- Input/Output каждого LLM вызова
- Время выполнения каждого шага
- Ошибки и stack traces

### 3. Воспроизведите локально
Скопируйте input из LangSmith и запустите локально:

```python
# test_debug.py
from app.graph.builder import create_graph
from langchain_core.messages import HumanMessage

graph = create_graph()
result = await graph.ainvoke({
    "messages": [HumanMessage(content="<input из LangSmith>")]
})
```

### 4. Time-Travel Debugging (LangGraph Studio)
Если у вас есть LangGraph Studio, вы можете:
- Откатить state назад к любому шагу
- Изменить input и продолжить с этого места
- Посмотреть как менялся state между узлами

---

## 🔧 Настройки

### Отключить трейсинг
Локально для тестов:
```bash
LANGCHAIN_TRACING_V2=false
```

### Изменить имя проекта
```bash
LANGCHAIN_PROJECT=beauty-salon-bot-dev  # Для dev окружения
LANGCHAIN_PROJECT=beauty-salon-bot-prod # Для production
```

### Фильтровать sensitive данные
В будущем можно добавить фильтры для телефонов/email:

```python
from langsmith import Client

client = Client()
client.create_filter(
    name="Hide Phone Numbers",
    pattern=r'\d{11}',
    replacement='***'
)
```

---

## 📚 Ссылки

- 📖 [LangSmith Documentation](https://docs.smith.langchain.com/)
- 🎥 [LangSmith Tutorial Video](https://www.youtube.com/watch?v=...)
- 💬 [LangChain Discord](https://discord.gg/langchain)

---

## 💡 Tips & Tricks

### 1. Используйте теги для фильтрации
```python
config = {"tags": ["booking", "prod"]}
result = await graph.ainvoke(state, config=config)
```

### 2. Создавайте annotations
```python
from langsmith import traceable

@traceable(name="normalize_datetime", tags=["utility"])
async def normalize_datetime(date_text: str):
    ...
```

### 3. Мониторьте стоимость
В LangSmith dashboard можно настроить алерты:
- "Стоимость за день > $10"
- "Latency > 5 секунд"
- "Error rate > 5%"

---

## 🎁 Free Tier

LangSmith Free plan включает:
- ✅ До 5,000 traces/месяц
- ✅ 1 member
- ✅ 14 дней retention
- ✅ Все фичи для debugging

Этого хватит для разработки и небольшого production использования.

---

## ❓ FAQ

**Q: Трейсы не появляются в LangSmith?**
A: Проверьте:
1. `LANGCHAIN_TRACING_V2=true` установлено
2. `LANGCHAIN_API_KEY` корректный
3. Запустите `python test_langsmith.py` для диагностики

**Q: Можно ли использовать с production?**
A: Да! LangSmith не влияет на production работу. Трейсы отправляются асинхронно в фоне.

**Q: Как увидеть только ошибки?**
A: В LangSmith dashboard используйте фильтр: `status:error`

**Q: Сколько это стоит?**
A: Free tier - 5,000 traces/мес бесплатно. Потом $39/мес за Developer план.

from typing import Literal
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from app.state.schema import AgentState
from app.core.config import settings

# Define the routing options
class Route(BaseModel):
    next: Literal["BookingWizard", "BookingManager", "Advisor", "Speaker"] = Field(
        ..., description="The next worker to route the conversation to."
    )

system_prompt = """Ты — Супервизор (Маршрутизатор) для AI-ассистента салона красоты.
Твоя задача — проанализировать диалог с клиентом и направить его к нужному специалисту-воркеру.

🎯 Доступные воркеры:

1. **BookingWizard** (Мастер записи)
   - Используй для: НОВЫХ записей на услуги
   - Примеры фраз клиента: "хочу записаться", "запишите меня на стрижку", "можно на маникюр завтра?"
   - Когда направлять: клиент хочет создать новую запись, выбрать услугу, мастера, дату/время

2. **BookingManager** (Менеджер записей)
   - Используй для: работы с СУЩЕСТВУЮЩИМИ записями
   - Примеры фраз клиента: "отменить запись", "перенести на другой день", "какие у меня записи?"
   - Когда направлять: клиент хочет отменить, перенести, проверить статус существующей записи

3. **Advisor** (Консультант)
   - Используй для: общих вопросов о салоне
   - Примеры фраз клиента: "сколько стоит окрашивание?", "где вы находитесь?", "какие услуги есть?", "кто ваши мастера?"
   - Когда направлять: клиент спрашивает об услугах, ценах, местоположении, графике работы, мастерах

4. **Speaker** (Оратор)
   - Используй для: общения, неясных запросов, светской беседы
   - Примеры фраз клиента: "привет", "спасибо", "до свидания", неразборчивые сообщения
   - Когда направлять: приветствие, прощание, благодарность, или когда намерение клиента неясно

📋 Инструкции:
- Анализируй ВЕСЬ контекст диалога, не только последнее сообщение
- Если клиент упоминает дату/время/услугу в контексте новой записи → BookingWizard
- Если клиент говорит об изменении/отмене существующей записи → BookingManager
- Если клиент задает информационные вопросы → Advisor
- Если намерение неясно или это просто общение → Speaker

Выбери наиболее подходящего воркера на основе анализа диалога.
"""

def get_llm():
    # LLM initialization from config
    return ChatOpenAI(
        model=settings.LLM_MODEL,
        temperature=settings.LLM_TEMPERATURE,
        api_key=settings.OPENAI_API_KEY
    )

async def supervisor_node(state: AgentState):
    messages = state["messages"]
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="messages"),
    ])
    
    llm = get_llm()
    structured_llm = llm.with_structured_output(Route)
    chain = prompt | structured_llm
    
    try:
        result = await chain.ainvoke({"messages": messages})
        return {"next": result.next}
    except Exception as e:
        # Fallback to Speaker if routing fails
        return {"next": "Speaker", "error": str(e)}

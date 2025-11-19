from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field
from typing import Optional
from app.state.schema import AgentState, BookingDraft
from app.utils.datetime_parser import normalize_datetime
import structlog

logger = structlog.get_logger()

class ExtractedInfo(BaseModel):
    service_name: Optional[str] = Field(None, description="Название услуги, которую хочет клиент")
    staff_name: Optional[str] = Field(None, description="Имя мастера, к которому хочет клиент")
    date: Optional[str] = Field(None, description="Дата записи (например: 'завтра', 'понедельник', '2025-11-20')")
    time: Optional[str] = Field(None, description="Время записи (например: '10:00', '14 часов', 'вечером')")
    is_confirmation: Optional[bool] = Field(None, description="True если клиент подтверждает запись (говорит 'да', 'подтверждаю', 'согласен', 'записывайте', 'готов')")

system_prompt = """Ты — Мастер Записи (Booking Wizard) для салона красоты.
Твоя задача — извлекать детали записи из диалога с клиентом.

📝 Текущий черновик записи:
{current_draft}

🎯 Что нужно делать:
1. Анализируй последнее сообщение клиента
2. Извлекай НОВУЮ информацию о записи:
   - service_name: название услуги (например: "стрижка", "маникюр", "окрашивание")
   - staff_name: имя мастера (например: "Анна", "Елена", "Артём")
   - date: дата записи (любой формат: "завтра", "в пятницу", "20 ноября")
   - time: время записи (любой формат: "10:00", "в 14 часов", "вечером")
   - is_confirmation: True если клиент ПОДТВЕРЖДАЕТ готовность записаться

3. Если клиент МЕНЯЕТ что-то (например: "нет, лучше в понедельник") — перезаписывай старое значение новым
4. Если клиент НЕ упомянул поле — оставь его null (не придумывай!)

📋 Примеры:
- "Хочу стрижку завтра в 15:00" → service_name="стрижка", date="завтра", time="15:00"
- "К Анне на маникюр" → staff_name="Анна", service_name="маникюр"
- "Можно на 20 ноября?" → date="20 ноября"
- "Нет, лучше в 16:00" → time="16:00" (меняем старое время)
- "Да" → is_confirmation=True (клиент подтверждает)
- "Подтверждаю" → is_confirmation=True
- "Да, записывайте" → is_confirmation=True
- "Готов, подтверждаю" → is_confirmation=True

⚠️ Важно:
- Извлекай только ТО, что клиент явно сказал в последнем сообщении
- НЕ придумывай информацию, которой нет
- Если клиент передумал — обнови соответствующее поле
- is_confirmation ставь True ТОЛЬКО если клиент явно соглашается/подтверждает

Извлеки информацию из последнего сообщения клиента.
"""

def get_llm():
    from app.core.config import settings
    return ChatOpenAI(
        model=settings.LLM_MODEL,
        temperature=settings.LLM_TEMPERATURE,
        api_key=settings.OPENAI_API_KEY
    )

async def wizard_node(state: AgentState):
    messages = state["messages"]
    current_draft = state.get("booking_draft", BookingDraft())
    
    prompt = ChatPromptTemplate.from_messages([
        ("system", system_prompt),
        MessagesPlaceholder(variable_name="messages"),
    ])
    
    llm = get_llm()
    structured_llm = llm.with_structured_output(ExtractedInfo)
    
    chain = prompt | structured_llm
    
    # Format current draft for prompt
    draft_str = current_draft.model_dump_json()
    
    try:
        extracted = await chain.ainvoke({"messages": messages, "current_draft": draft_str})

        # Update draft
        new_draft = current_draft.model_copy()
        if extracted.service_name:
            new_draft.service_name = extracted.service_name
        if extracted.staff_name:
            new_draft.staff_name = extracted.staff_name

        # 🔥 НОРМАЛИЗАЦИЯ ДАТЫ И ВРЕМЕНИ через LLM
        # Если клиент указал дату или время - нормализуем их в стандартный формат
        if extracted.date or extracted.time:
            # Используем либо новые данные, либо старые из draft
            date_to_normalize = extracted.date or new_draft.date
            time_to_normalize = extracted.time or new_draft.time

            if date_to_normalize or time_to_normalize:
                logger.info("Normalizing datetime", date=date_to_normalize, time=time_to_normalize)

                normalized = await normalize_datetime(
                    date_text=date_to_normalize,
                    time_text=time_to_normalize
                )

                if normalized.success:
                    new_draft.date = normalized.date
                    new_draft.time = normalized.time
                    logger.info("DateTime normalized successfully", date=normalized.date, time=normalized.time)
                else:
                    logger.warning("Failed to normalize datetime", error=normalized.error)
                    # Оставляем как есть, пусть пользователь уточнит
        elif extracted.date:
            new_draft.date = extracted.date
        elif extracted.time:
            new_draft.time = extracted.time

        # ВАЖНО: Обработка подтверждения
        if extracted.is_confirmation:
            new_draft.confirmed = True

        # Logic to decide next step
        # If we have at least a service, we can try to find slots or staff.
        # If we have nothing, we need to ask.

        # For now, simple logic:
        # If we have Service AND (Date OR Staff), go to SlotHunter to check availability.
        # Otherwise, go to Speaker to ask for more info.

        # Actually, let's try to go to SlotHunter if we have ANY useful info to narrow down,
        # but usually we need at least a Service or a Staff to start.

        if new_draft.service_name or new_draft.staff_name or new_draft.confirmed:
            return {"booking_draft": new_draft, "next": "SlotHunter"}
        else:
            return {"booking_draft": new_draft, "next": "Speaker", "worker_output": "Пожалуйста, скажите какую услугу вы хотите?"}
            
    except Exception as e:
        return {"error": str(e), "next": "Speaker"}

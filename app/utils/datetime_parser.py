"""
DateTime Parser with LLM Tool
Парсит человеческие описания даты/времени и преобразует в стандартные форматы.
"""
from datetime import datetime, timedelta
from typing import Optional
from pydantic import BaseModel, Field
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from app.core.config import settings
from zoneinfo import ZoneInfo
import structlog

logger = structlog.get_logger()


class NormalizedDateTime(BaseModel):
    """Результат нормализации даты и времени"""
    date: str = Field(..., description="Дата в формате YYYY-MM-DD")
    time: str = Field(..., description="Время в формате HH:MM")
    success: bool = Field(..., description="Успешно ли распарсилось")
    error: Optional[str] = Field(None, description="Ошибка если не удалось распарсить")


async def normalize_datetime(
    date_text: Optional[str] = None,
    time_text: Optional[str] = None,
    timezone_str: str = "Europe/Moscow"
) -> NormalizedDateTime:
    """
    Нормализует человеческое описание даты и времени в стандартные форматы,
    учитывая часовой пояс салона.

    Args:
        date_text: Описание даты ("завтра", "20 ноября", "в пятницу", "2025-11-20")
        time_text: Описание времени ("10:00", "вечером", "14 часов", "полдень")
        timezone_str: Часовой пояс (например, "Europe/Moscow")

    Returns:
        NormalizedDateTime с полями date (YYYY-MM-DD) и time (HH:MM)
    """
    try:
        tz = ZoneInfo(timezone_str)
        current_datetime = datetime.now(tz)
    except Exception as e:
        logger.error(f"Invalid timezone {timezone_str}, falling back to UTC", error=str(e))
        current_datetime = datetime.now(ZoneInfo("UTC"))
        timezone_str = "UTC"

    # Контекст для LLM
    context_info = f"""
Текущая дата и время (в часовом поясе {timezone_str}): {current_datetime.strftime('%Y-%m-%d %H:%M')}
День недели: {current_datetime.strftime('%A')} (Monday, Tuesday, etc.)
Текущий год: {current_datetime.year}
Текущий месяц: {current_datetime.strftime('%B')} ({current_datetime.month})
"""

    system_prompt = f"""Ты — эксперт по парсингу дат и времени на русском языке.

{context_info}

🎯 Твоя задача:
Преобразовать человеческое описание даты и времени в стандартные форматы:
- Дата: YYYY-MM-DD (например: 2025-11-20)
- Время: HH:MM в 24-часовом формате (например: 14:00)

📋 Правила для дат:
- "завтра" → дата следующего дня (относительно текущей даты {current_datetime.strftime('%Y-%m-%d')})
- "послезавтра" → через 2 дня
- "сегодня" → текущая дата ({current_datetime.strftime('%Y-%m-%d')})
- "20 ноября" → 2025-11-20 (используй текущий год если год не указан)
- "в пятницу" → ближайшая пятница от текущей даты
- "через неделю" → через 7 дней
- "в следующий понедельник" → следующий понедельник после текущей даты
- Если дата уже в формате YYYY-MM-DD → оставь как есть

📋 Правила для времени:
- "10:00" или "10" → 10:00
- "14 часов" → 14:00
- "вечером" → 18:00 (типичное время вечера)
- "утром" → 10:00 (типичное время утра)
- "днём" или "обед" → 13:00
- "полдень" → 12:00
- "полночь" → 00:00
- "14:30" → 14:30
- "пол третьего" → 14:30
- "без пятнадцати три" → 14:45

⚠️ Важно:
- Всегда возвращай точные форматы: YYYY-MM-DD и HH:MM
- Если год не указан - используй текущий год
- Для относительных дат считай от текущей даты в указанном часовом поясе
- Время ВСЕГДА в 24-часовом формате
- Если не можешь распарсить - верни success=False с описанием ошибки

Распарси следующее:
Дата: {date_text or 'не указана'}
Время: {time_text or 'не указано'}
"""

    try:
        llm = ChatOpenAI(
            model=settings.LLM_MODEL,
            temperature=0.0,  # Детерминированный результат
            api_key=settings.OPENAI_API_KEY
        )

        structured_llm = llm.with_structured_output(NormalizedDateTime)

        result = await structured_llm.ainvoke(system_prompt)

        logger.info(
            "DateTime normalized",
            input_date=date_text,
            input_time=time_text,
            output_date=result.date,
            output_time=result.time,
            timezone=timezone_str,
            success=result.success
        )

        return result

    except Exception as e:
        logger.error("Failed to normalize datetime", error=str(e), exc_info=True)
        return NormalizedDateTime(
            date=current_datetime.strftime('%Y-%m-%d'),
            time="10:00",
            success=False,
            error=f"Ошибка парсинга: {str(e)}"
        )

from typing import TypedDict, Annotated, Sequence, Optional, List, Dict, Any
from langchain_core.messages import BaseMessage
import operator
from pydantic import BaseModel

class BookingDraft(BaseModel):
    service_id: Optional[int] = None
    service_name: Optional[str] = None
    staff_id: Optional[int] = None
    staff_name: Optional[str] = None
    date: Optional[str] = None  # YYYY-MM-DD (для отображения)
    time: Optional[str] = None  # HH:MM (для отображения)
    datetime: Optional[str] = None  # ISO 8601 формат для YClients API: "2025-11-20T14:00:00+03:00"
    confirmed: bool = False


class TenantContext(BaseModel):
    """Tenant (Salon) context loaded from Supabase"""
    tenant_id: str  # UUID
    yclients_salon_id: int  # company_id for YClients API
    partner_token: Optional[str] = None
    user_token: Optional[str] = None
    timezone: str = "Europe/Moscow" # Default timezone


class UserContext(BaseModel):
    """User context loaded from Supabase"""
    user_id: str  # UUID in Supabase
    telegram_id: int  # Telegram user_id
    phone: Optional[str] = None
    name: Optional[str] = None
    yclients_id: Optional[int] = None


class AgentState(TypedDict):
    # Standard LangGraph messages list with append reducer
    messages: Annotated[Sequence[BaseMessage], operator.add]

    # Flow control
    next: Optional[str]

    # Context - Legacy (for backward compatibility)
    user_id: int
    tenant_id: int

    # Rich Context Objects
    tenant: Optional[TenantContext]
    user: Optional[UserContext]

    # Business Logic State
    booking_draft: BookingDraft

    # UI Payload for Rich Interface (e.g., Keyboard buttons)
    ui_payload: Optional[Dict[str, Any]]

    # Error handling
    error: Optional[str]

    # Temporary storage for worker results to be passed to Speaker
    worker_output: Optional[str]

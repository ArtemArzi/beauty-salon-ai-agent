import pytest
from app.state.schema import BookingDraft
from langchain_core.messages import HumanMessage
from unittest.mock import MagicMock, patch

@pytest.mark.asyncio
async def test_wizard_logic_flow():
    # Test BookingDraft model behavior
    draft = BookingDraft(service_name="nails")
    assert draft.service_name == "nails"
    assert draft.confirmed is False
    
    # Test update
    draft.date = "tomorrow"
    assert draft.date == "tomorrow"

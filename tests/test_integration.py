"""
Integration tests for Beauty Salon AI Agent
Testing the full flow from webhook to response
"""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from app.main import app
from app.state.schema import AgentState, TenantContext, UserContext, BookingDraft
from app.graph.nodes.supervisor import supervisor_node
from app.graph.nodes.wizard import wizard_node
from langchain_core.messages import HumanMessage


class TestYClientsIntegration:
    """Test YClients API integration"""

    @pytest.mark.asyncio
    async def test_yclients_client_initialization(self):
        """Test YClients client can be initialized"""
        from app.services.yclients import YClientsClient

        client = YClientsClient(company_id=12345, partner_token="test_token")
        assert client.company_id == 12345
        assert client.partner_token == "test_token"

    @pytest.mark.asyncio
    async def test_search_client_with_mock(self):
        """Test client search with mocked API response"""
        from app.services.yclients import YClientsClient

        client = YClientsClient(company_id=12345)

        # Mock the _request method
        with patch.object(client, '_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = {
                'data': [{'id': 123, 'name': 'Test User', 'phone': '79991234567'}]
            }

            result = await client.search_client("79991234567")
            assert result == 123


class TestSupabaseIntegration:
    """Test Supabase RPC integration"""

    @pytest.mark.asyncio
    async def test_get_or_create_client_mock(self):
        """Test get_or_create_client_v2 with mock"""
        from app.db.supabase import get_or_create_client_v2, supabase

        # Mock supabase.rpc
        with patch.object(supabase, 'rpc') as mock_rpc:
            mock_response = MagicMock()
            mock_response.data = {'client_id': 'test-uuid', 'is_new': True}
            mock_rpc.return_value.execute.return_value = mock_response

            result = await get_or_create_client_v2(
                tenant_id='tenant-uuid',
                channel='telegram',
                external_id='123456',
                first_name='Test',
                username='testuser'
            )

            assert result['client_id'] == 'test-uuid'
            assert result['is_new'] is True


class TestGraphNodes:
    """Test LangGraph nodes"""

    @pytest.mark.asyncio
    async def test_supervisor_routing_booking(self):
        """Test supervisor routes booking intent correctly"""
        state = {
            "messages": [HumanMessage(content="I want to book a haircut")],
            "user_id": 123,
            "tenant_id": 1
        }

        # Mock LLM response
        with patch('app.graph.nodes.supervisor.get_llm') as mock_get_llm:
            mock_llm = MagicMock()
            mock_chain = AsyncMock()
            mock_chain.ainvoke.return_value = MagicMock(next="BookingWizard")
            mock_llm.with_structured_output.return_value = mock_chain
            mock_get_llm.return_value = mock_llm

            result = await supervisor_node(state)
            assert result["next"] == "BookingWizard"

    @pytest.mark.asyncio
    async def test_wizard_extracts_service(self):
        """Test wizard node extracts service from message"""
        state = {
            "messages": [HumanMessage(content="I need a haircut")],
            "user_id": 123,
            "tenant_id": 1,
            "booking_draft": BookingDraft()
        }

        # Mock LLM response
        with patch('app.graph.nodes.wizard.get_llm') as mock_get_llm:
            mock_llm = MagicMock()
            mock_chain = AsyncMock()

            # Mock extracted info
            extracted_info = MagicMock()
            extracted_info.service_name = "haircut"
            extracted_info.staff_name = None
            extracted_info.date = None
            extracted_info.time = None

            mock_chain.ainvoke.return_value = extracted_info
            mock_llm.with_structured_output.return_value = mock_chain
            mock_get_llm.return_value = mock_llm

            result = await wizard_node(state)
            assert result["booking_draft"].service_name == "haircut"


class TestWebhookFlow:
    """Test full webhook to response flow"""

    @pytest.mark.asyncio
    async def test_health_check(self):
        """Test health check endpoint"""
        from fastapi.testclient import TestClient

        client = TestClient(app)
        response = client.get("/")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    @pytest.mark.asyncio
    async def test_telegram_webhook_message(self):
        """Test telegram webhook processes message"""
        from fastapi.testclient import TestClient

        client = TestClient(app)

        # Mock telegram update
        update = {
            "update_id": 123456,
            "message": {
                "message_id": 1,
                "from": {"id": 123, "first_name": "Test"},
                "chat": {"id": 123, "type": "private"},
                "text": "Hello"
            }
        }

        response = client.post("/webhook", json=update)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


class TestContextLoading:
    """Test tenant and user context loading"""

    def test_tenant_context_creation(self):
        """Test TenantContext model"""
        tenant = TenantContext(
            tenant_id="test-uuid",
            yclients_salon_id=12345,
            partner_token="test_token"
        )

        assert tenant.tenant_id == "test-uuid"
        assert tenant.yclients_salon_id == 12345
        assert tenant.partner_token == "test_token"

    def test_user_context_creation(self):
        """Test UserContext model"""
        user = UserContext(
            user_id="user-uuid",
            telegram_id=123456,
            phone="79991234567",
            name="Test User"
        )

        assert user.user_id == "user-uuid"
        assert user.telegram_id == 123456
        assert user.phone == "79991234567"


@pytest.fixture
def sample_state():
    """Fixture for sample AgentState"""
    return {
        "messages": [HumanMessage(content="I want to book")],
        "user_id": 123,
        "tenant_id": 1,
        "tenant": TenantContext(
            tenant_id="tenant-uuid",
            yclients_salon_id=12345
        ),
        "user": UserContext(
            user_id="user-uuid",
            telegram_id=123,
            phone="79991234567"
        ),
        "booking_draft": BookingDraft(),
        "next": None,
        "error": None,
        "worker_output": None
    }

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
from app.db.buffer import init_db

@pytest.mark.asyncio
class TestYClientsIntegration:
    """Test YClients API integration"""

    async def test_yclients_client_initialization(self):
        """Test YClients client can be initialized"""
        from app.services.yclients import YClientsClient

        client = YClientsClient(company_id=12345, partner_token="test_token", user_token="user_token")
        assert client.company_id == 12345
        assert client.partner_token == "test_token"
        assert client.user_token == "user_token"

    async def test_search_client_with_mock(self):
        """Test client search with mocked API response"""
        from app.services.yclients import YClientsClient

        client = YClientsClient(company_id=12345, partner_token="test", user_token="test")

        # Mock the _request method
        with patch.object(client, '_request', new_callable=AsyncMock) as mock_request:
            mock_request.return_value = {
                'data': [{'id': 123, 'name': 'Test User', 'phone': '79991234567'}]
            }

            result = await client.search_client("79991234567")
            assert result == 123

@pytest.mark.asyncio
class TestSupabaseIntegration:
    """Test Supabase RPC integration"""

    async def test_get_or_create_client_mock(self):
        """Test get_or_create_client_v2 with mock"""

        with patch('app.db.supabase.get_supabase_client') as mock_get_client:
             mock_client = MagicMock()
             mock_get_client.return_value = mock_client

             mock_response = MagicMock()
             mock_response.data = {'client_id': 'test-uuid', 'is_new': True}

             mock_builder = MagicMock()
             mock_builder.execute = AsyncMock(return_value=mock_response)

             mock_client.rpc.return_value = mock_builder

             from app.db.supabase import get_or_create_client_v2

             result = await get_or_create_client_v2(
                 tenant_id='tenant-uuid',
                 channel='telegram',
                 external_id='123456',
                 first_name='Test',
                 username='testuser'
             )

             assert result['client_id'] == 'test-uuid'
             assert result['is_new'] is True

@pytest.mark.asyncio
class TestGraphNodes:
    """Test LangGraph nodes"""

    async def test_supervisor_routing_booking(self):
        """Test supervisor routes booking intent correctly"""
        state = {
            "messages": [HumanMessage(content="I want to book a haircut")],
            "user_id": 123,
            "tenant_id": 1
        }

        # We will patch ChatPromptTemplate to intercept the chain creation
        # The code does: chain = prompt | structured_llm
        # If we make prompt a mock, prompt | ... can return a mock chain.

        with patch('app.graph.nodes.supervisor.ChatPromptTemplate') as mock_prompt_cls:
             mock_prompt = MagicMock()
             mock_prompt_cls.from_messages.return_value = mock_prompt

             mock_chain = MagicMock()
             # prompt | anything -> mock_chain
             mock_prompt.__or__.return_value = mock_chain

             # Result object
             mock_result_obj = MagicMock()
             mock_result_obj.next = "BookingWizard"

             mock_chain.ainvoke = AsyncMock(return_value=mock_result_obj)

             # We still need to mock get_llm so it doesn't try to hit OpenAI
             with patch('app.graph.nodes.supervisor.get_llm') as mock_get_llm:
                  result = await supervisor_node(state)
                  assert result["next"] == "BookingWizard"

    async def test_wizard_extracts_service(self):
        """Test wizard node extracts service from message"""
        state = {
            "messages": [HumanMessage(content="I need a haircut")],
            "user_id": 123,
            "tenant_id": 1,
            "booking_draft": BookingDraft()
        }

        # Same strategy for Wizard
        with patch('app.graph.nodes.wizard.ChatPromptTemplate') as mock_prompt_cls:
             mock_prompt = MagicMock()
             mock_prompt_cls.from_messages.return_value = mock_prompt

             mock_chain = MagicMock()
             mock_prompt.__or__.return_value = mock_chain

             extracted_info = MagicMock()
             extracted_info.service_name = "haircut"
             extracted_info.staff_name = None
             extracted_info.date = None
             extracted_info.time = None
             extracted_info.is_confirmation = False

             mock_chain.ainvoke = AsyncMock(return_value=extracted_info)

             with patch('app.graph.nodes.wizard.get_llm'):
                 with patch('app.graph.nodes.wizard.normalize_datetime', new_callable=AsyncMock) as mock_norm:
                      mock_norm.return_value.success = False

                      result = await wizard_node(state)
                      assert result["booking_draft"].service_name == "haircut"


@pytest.mark.asyncio
class TestWebhookFlow:
    """Test full webhook to response flow"""

    async def test_health_check(self, client):
        response = await client.get("/")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    async def test_telegram_webhook_message(self, client):
        """Test telegram webhook processes message"""

        with patch('app.main.add_message', new_callable=AsyncMock) as mock_add:
             with patch.dict('app.main.debounce_tasks', {}, clear=True):
                  update = {
                      "update_id": 123456,
                      "message": {
                          "message_id": 1,
                          "from": {"id": 123, "first_name": "Test"},
                          "chat": {"id": 123, "type": "private"},
                          "text": "Hello"
                      }
                  }

                  response = await client.post("/webhook", json=update)
                  assert response.status_code == 200
                  assert response.json()["status"] == "ok"
                  mock_add.assert_awaited_once()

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

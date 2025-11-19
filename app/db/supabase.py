from supabase._async.client import create_client as create_async_client, AsyncClient
from app.core.config import settings
from typing import Dict, Any, Optional, List
import structlog
import json

logger = structlog.get_logger()

# Note: We create a client per request/function call.
# For a production app, you might manage a single global client instance
# created at startup and closed at shutdown.
async def get_supabase_client() -> AsyncClient:
    """
    Create and return an async Supabase client instance.
    """
    url: str = settings.SUPABASE_URL
    key: str = settings.SUPABASE_KEY
    return await create_async_client(url, key)

# The global client is removed to avoid issues with async initialization.
# Each function will get its own client instance.

# --- RPC Wrappers (согласно 02_Database_and_State.md) ---

async def get_or_create_client_v2(
    tenant_id: str,
    channel: str,
    external_id: str,
    first_name: Optional[str] = None,
    username: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get or create a client in the database.
    """
    try:
        supabase = await get_supabase_client()
        response = await supabase.rpc(
            'get_or_create_client_v2',
            {
                'p_tenant_id': tenant_id,
                'p_channel': channel,
                'p_external_id': external_id,
                'p_first_name': first_name,
                'p_username': username
            }
        ).execute()

        logger.info("Client retrieved/created", client_id=response.data.get('client_id'))
        return response.data
    except Exception as e:
        logger.error("Failed to get/create client", error=str(e))
        raise


async def upsert_session_state_v2(
    session_id: str,
    user_id: str,
    tenant_id: str,
    current_step: str,
    intent: Optional[str],
    state_data: Dict[str, Any]
) -> Dict[str, Any]:
    """
    Insert or update session state.
    """
    try:
        supabase = await get_supabase_client()
        response = await supabase.rpc(
            'upsert_session_state_v2',
            {
                'p_session_id': session_id,
                'p_user_id': user_id,
                'p_tenant_id': tenant_id,
                'p_current_step': current_step,
                'p_intent': intent,
                'p_state_data': json.dumps(state_data)
            }
        ).execute()

        logger.debug("Session state saved", session_id=session_id)
        return response.data
    except Exception as e:
        logger.error("Failed to save session state", error=str(e), session_id=session_id)
        raise


async def close_session_v2(
    session_id: str,
    final_status: str,
    summary: Optional[str] = None
) -> Dict[str, Any]:
    """
    Close a session.
    """
    try:
        supabase = await get_supabase_client()
        response = await supabase.rpc(
            'close_session_v2',
            {
                'p_session_id': session_id,
                'p_final_status': final_status,
                'p_summary': summary
            }
        ).execute()

        logger.info("Session closed", session_id=session_id, status=final_status)
        return response.data
    except Exception as e:
        logger.error("Failed to close session", error=str(e), session_id=session_id)
        raise


async def update_user_profile_v2(
    user_id: str,
    tenant_id: str,
    preferred_staff_id: Optional[int] = None,
    preferred_service_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Update user profile with preferences.
    """
    try:
        supabase = await get_supabase_client()
        response = await supabase.rpc(
            'update_user_profile_v2',
            {
                'p_user_id': user_id,
                'p_tenant_id': tenant_id,
                'p_preferred_staff_id': preferred_staff_id,
                'p_preferred_service_id': preferred_service_id
            }
        ).execute()

        logger.debug("User profile updated", user_id=user_id)
        return response.data
    except Exception as e:
        logger.error("Failed to update user profile", error=str(e), user_id=user_id)
        raise


async def upsert_wishlist_item_v2(
    user_id: str,
    tenant_id: str,
    item_type: str,
    date_from: str,
    date_to: str,
    service_id: Optional[int] = None,
    staff_id: Optional[int] = None
) -> Dict[str, Any]:
    """
    Add or update a wishlist item.
    """
    try:
        supabase = await get_supabase_client()
        response = await supabase.rpc(
            'upsert_wishlist_item_v2',
            {
                'p_user_id': user_id,
                'p_tenant_id': tenant_id,
                'p_item_type': item_type,
                'p_date_from': date_from,
                'p_date_to': date_to,
                'p_service_id': service_id,
                'p_staff_id': staff_id
            }
        ).execute()

        logger.info("Wishlist item added", user_id=user_id, item_type=item_type)
        return response.data
    except Exception as e:
        logger.error("Failed to add wishlist item", error=str(e), user_id=user_id)
        raise


async def log_trajectory_step_v2(
    session_id: str,
    step_type: str,
    payload: Dict[str, Any],
    step_order: int
) -> Dict[str, Any]:
    """
    Log a trajectory step for debugging and evaluation.
    """
    try:
        supabase = await get_supabase_client()
        response = await supabase.rpc(
            'log_trajectory_step_v2',
            {
                'p_session_id': session_id,
                'p_step_type': step_type,
                'p_payload': json.dumps(payload),
                'p_step_order': step_order
            }
        ).execute()

        logger.debug("Trajectory step logged", session_id=session_id, step_type=step_type)
        return response.data
    except Exception as e:
        logger.error("Failed to log trajectory step", error=str(e), session_id=session_id)
        raise

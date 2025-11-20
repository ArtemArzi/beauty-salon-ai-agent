import json
from typing import Optional, Any, Dict, Sequence, Tuple
from datetime import datetime, timedelta, timezone
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import BaseCheckpointSaver, Checkpoint, CheckpointMetadata, CheckpointTuple
from app.db.supabase import upsert_session_state_v2, get_supabase_client
import structlog

logger = structlog.get_logger()

class SupabaseCheckpointer(BaseCheckpointSaver):
    """
    A checkpoint saver that stores state in Supabase.
    """
    def __init__(self, tenant_id: Optional[str] = None):
        super().__init__()
        self.tenant_id = tenant_id

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: Optional[Dict[str, Any]] = None,
    ) -> RunnableConfig:
        """
        Save a checkpoint to the database.
        """
        thread_id = config["configurable"]["thread_id"]
        # Determine the current step and intent (simplified)
        # You might want to extract this from metadata or the checkpoint itself
        current_step = metadata.get("step", "unknown")

        # Attempt to extract user_id from configuration or metadata if available
        # Assuming thread_id is the chat_id, which is linked to user.
        # Ideally, we should pass user_id in config.

        # Serialization
        # LangGraph checkpoints are dictionaries. We can serialize them directly.
        # Note: upsert_session_state_v2 takes p_state_data as JSON.

        state_data = {
            "checkpoint": checkpoint,
            "metadata": metadata,
            # We could also store specific parts of the state if needed for querying
            # "messages": ...
        }

        # We need the tenant_id. It should be in the config or initialized.
        # If not provided, we might default or skip.
        tenant_id = self.tenant_id or config["configurable"].get("tenant_id")
        user_id = config["configurable"].get("user_id") # We should pass this in main.py

        if not tenant_id:
             # If we don't have tenant_id, we might fail or log.
             # For now, logging warning.
             # logger.warning("No tenant_id provided for checkpointing", thread_id=thread_id)
             pass

        # We'll use the RPC provided.
        # upsert_session_state_v2(session_id, user_id, tenant_id, current_step, intent, state_data)
        # Since we might not have user_id/tenant_id here easily without passing them in config,
        # we need to ensure main.py passes them.

        if user_id and tenant_id:
             await upsert_session_state_v2(
                 session_id=thread_id,
                 user_id=str(user_id),
                 tenant_id=tenant_id,
                 current_step=str(current_step),
                 intent=None, # logic to determine intent could go here
                 state_data=state_data
             )

        return config

    async def aget_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
        """
        Load a checkpoint from the database.
        """
        thread_id = config["configurable"]["thread_id"]

        try:
            supabase = await get_supabase_client()
            # We need to select from active_sessions_v2
            res = await supabase.from_("active_sessions_v2").select("state_data, updated_at").eq("session_id", thread_id).single().execute()

            if not res.data:
                return None

            data = res.data
            state_data = json.loads(data["state_data"]) if isinstance(data["state_data"], str) else data["state_data"]

            checkpoint = state_data.get("checkpoint")
            metadata = state_data.get("metadata")

            # TTL Check
            updated_at_str = data["updated_at"]
            # Parse updated_at (ISO format)
            updated_at = datetime.fromisoformat(updated_at_str.replace('Z', '+00:00'))

            if datetime.now(timezone.utc) - updated_at > timedelta(hours=4):
                 logger.info("Session expired, clearing context", thread_id=thread_id)
                 # TTL Logic: Clear booking draft, keep user context.
                 # We modify the checkpoint before returning it.
                 # Assuming checkpoint["channel_values"] holds the state.
                 if checkpoint and "channel_values" in checkpoint:
                      # This structure depends on LangGraph version.
                      # Usually it's channel_values['booking'] ...
                      # Let's try to find the booking key.
                      if "booking" in checkpoint["channel_values"]:
                           # Reset booking
                           # We can't easily import BookingDraft here to get an empty one without circular imports maybe?
                           # Or just set to dict or None.
                           # Let's assume we can just clear it.
                           checkpoint["channel_values"]["booking"] = {}

                      # Add system message
                      # checkpoint["channel_values"]["messages"].append(...)
                      pass

            return CheckpointTuple(config, checkpoint, metadata, (checkpoint["id"],))

        except Exception as e:
            logger.error("Failed to load checkpoint", error=str(e))
            return None

    # Synchronous methods are required by abstract class but we use async in async graph
    def put(self, config: RunnableConfig, checkpoint: Checkpoint, metadata: CheckpointMetadata, new_versions: Optional[Dict[str, Any]] = None) -> RunnableConfig:
        raise NotImplementedError("Use aput for async checkpointer")

    def get_tuple(self, config: RunnableConfig) -> Optional[CheckpointTuple]:
         raise NotImplementedError("Use aget_tuple for async checkpointer")

from app.state.schema import AgentState, BookingDraft
from app.db.supabase import upsert_wishlist_item_v2
from datetime import datetime, timedelta
import structlog

logger = structlog.get_logger()


async def wishlist_node(state: AgentState):
    """
    Wishlist Manager Worker
    Adds user to waiting list when desired slots are not available.

    Logic:
    1. Extract service/staff/date preferences from booking draft
    2. Save to Supabase wishlist_v2 table via RPC
    3. Background worker (wishlist_checker.py) will monitor and notify
    """

    user_id = state.get("user_id")
    tenant_id = state.get("tenant_id")
    booking_draft: BookingDraft = state.get("booking_draft", BookingDraft())

    # Determine wishlist parameters
    service_id = booking_draft.service_id
    staff_id = booking_draft.staff_id
    requested_date = booking_draft.date

    # Determine date range for wishlist
    if requested_date:
        # User specified a date - search around that date (±3 days)
        try:
            target_date = datetime.strptime(requested_date, "%Y-%m-%d")
            date_from = (target_date - timedelta(days=3)).strftime("%Y-%m-%d")
            date_to = (target_date + timedelta(days=3)).strftime("%Y-%m-%d")
        except ValueError:
            # Fallback if date parsing fails
            date_from = datetime.now().strftime("%Y-%m-%d")
            date_to = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
    else:
        # No specific date - search next 2 weeks
        date_from = datetime.now().strftime("%Y-%m-%d")
        date_to = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")

    # Determine item type
    if service_id and not staff_id:
        item_type = "service"
    elif staff_id and not service_id:
        item_type = "staff"
    else:
        item_type = "service"  # Default

    try:
        # Save to wishlist
        result = await upsert_wishlist_item_v2(
            user_id=str(user_id),
            tenant_id=str(tenant_id),
            item_type=item_type,
            date_from=date_from,
            date_to=date_to,
            service_id=service_id,
            staff_id=staff_id
        )

        logger.info(
            "Wishlist item created",
            user_id=user_id,
            service_id=service_id,
            staff_id=staff_id,
            date_range=f"{date_from} to {date_to}"
        )

        # Build user-friendly message
        service_name = booking_draft.service_name or "your desired service"
        staff_name = booking_draft.staff_name or "any available master"

        worker_output = (
            f"I've added you to the waiting list for {service_name} "
            f"with {staff_name} between {date_from} and {date_to}. "
            f"\n\nWe'll notify you as soon as a slot becomes available!"
        )

        return {
            "next": "Speaker",
            "worker_output": worker_output
        }

    except Exception as e:
        logger.error("Failed to add wishlist item", error=str(e), user_id=user_id)
        return {
            "next": "Speaker",
            "error": "Failed to add you to the waiting list. Please try again later."
        }

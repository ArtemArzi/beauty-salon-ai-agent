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

    user_context = state.get("user")
    tenant_context = state.get("tenant")
    booking_draft: BookingDraft = state.get("booking_draft", BookingDraft())

    if not user_context or not tenant_context:
        logger.error("Missing context in Wishlist Node")
        return {"next": "Speaker", "error": "System error: Missing context."}

    user_id = user_context.user_id
    tenant_id = tenant_context.tenant_id

    # Determine wishlist parameters
    service_id = booking_draft.service_id
    staff_id = booking_draft.staff_id
    requested_date = booking_draft.date

    # Determine date range for wishlist
    if requested_date:
        # User specified a date - search around that date (±3 days) or just that date?
        # Spec says "Upsert... date_from=...".
        # Let's assume strict date if user provided one, or range if loose.
        # But logic here says +/- 3 days. Let's stick to logic or spec.
        # Spec: "Logic (SlotHunter -> WishlistNode) ... date_from=..."
        # Let's use the date provided as date_from and date_to to be specific if they wanted that date.
        # If user said "tomorrow", maybe they are flexible?
        # Let's stick to existing logic (range) as it's more "Smart".
        try:
            target_date = datetime.strptime(requested_date, "%Y-%m-%d")
            date_from = (target_date - timedelta(days=0)).strftime("%Y-%m-%d") # From that date
            date_to = (target_date + timedelta(days=7)).strftime("%Y-%m-%d")   # + week?
            # Let's match the existing file logic which was +/- 3 days, but maybe stricter?
            # "I can't do today" -> "Add to waitlist for today?"
            # Let's set date_from = requested_date, date_to = requested_date + 3
            date_from = requested_date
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
        service_name = booking_draft.service_name or "услугу"
        staff_name = f"к мастеру {booking_draft.staff_name}" if booking_draft.staff_name else "к любому мастеру"

        # "Мест нет, но я добавила вас в лист ожидания. Напишу, как только освободится окошко!"
        worker_output = (
            "К сожалению, на это время мест нет. "
            f"Но я добавила вас в лист ожидания ({service_name} {staff_name} с {date_from}). "
            "Напишу вам сразу, как только освободится окошко!"
        )

        return {
            "next": "Speaker",
            "worker_output": worker_output
        }

    except Exception as e:
        logger.error("Failed to add wishlist item", error=str(e), user_id=user_id)
        return {
            "next": "Speaker",
            "error": "Не удалось добавить вас в лист ожидания. Попробуйте позже."
        }

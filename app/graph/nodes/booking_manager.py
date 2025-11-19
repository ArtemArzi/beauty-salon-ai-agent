from app.state.schema import AgentState
from app.services.yclients import YClientsClient
from typing import List, Dict, Any
import structlog

logger = structlog.get_logger()


async def booking_manager_node(state: AgentState):
    """
    Booking Manager Worker
    Handles cancellation and rescheduling of existing appointments.

    Logic:
    1. Get user's phone from state
    2. Fetch active bookings from YClients
    3. If user wants to cancel: show list and confirm
    4. If user wants to reschedule: cancel old + route to wizard for new
    """

    user_id = state.get("user_id")
    tenant_id = state.get("tenant_id")

    # Get context from state
    tenant = state.get("tenant")
    user = state.get("user")

    if not tenant or not tenant.yclients_salon_id:
        logger.error("No tenant context found")
        return {
            "next": "Speaker",
            "error": "Configuration error: tenant not found"
        }

    if not user or not user.phone:
        logger.error("No user phone found")
        return {
            "next": "Speaker",
            "error": "Cannot manage bookings: phone number not found"
        }

    user_phone = user.phone
    company_id = tenant.yclients_salon_id
    client = YClientsClient(company_id=company_id, partner_token=tenant.partner_token)

    try:
        # Get user's active bookings
        records = await client.get_records(phone=user_phone)

        if not records:
            return {
                "next": "Speaker",
                "worker_output": "You don't have any active appointments."
            }

        # Filter for upcoming/active records (not past or cancelled)
        # YClients record statuses: confirmed, cancelled, completed, etc.
        active_records = [
            r for r in records
            if r.get('status') not in ['cancelled', 'completed']
        ]

        if not active_records:
            return {
                "next": "Speaker",
                "worker_output": "You don't have any upcoming appointments."
            }

        # Format records for display
        records_text = format_records_for_user(active_records)

        # Check if user already specified what to do
        # This is simplified - in real app, we'd parse user intent from messages
        last_message = state["messages"][-1].content.lower() if state.get("messages") else ""

        if "cancel" in last_message or "отмен" in last_message:
            # User wants to cancel
            # In real implementation, we'd:
            # 1. Ask which appointment (if multiple)
            # 2. Confirm cancellation
            # 3. Call delete_record()

            if len(active_records) == 1:
                record_id = active_records[0].get('id')
                success = await client.delete_record(record_id)

                if success:
                    return {
                        "next": "Speaker",
                        "worker_output": f"Your appointment has been cancelled successfully. Record ID: {record_id}"
                    }
                else:
                    return {
                        "next": "Speaker",
                        "error": "Failed to cancel the appointment. Please try again or contact support."
                    }
            else:
                # Multiple records - need to ask which one
                return {
                    "next": "Speaker",
                    "worker_output": f"You have multiple appointments:\n\n{records_text}\n\nPlease specify which one you'd like to cancel (by date/time)."
                }

        elif "reschedule" in last_message or "перенес" in last_message:
            # User wants to reschedule
            return {
                "next": "Speaker",
                "worker_output": f"To reschedule, I'll first cancel your current appointment and then help you book a new one.\n\nYour current appointments:\n{records_text}\n\nShall I proceed with cancellation? (yes/no)"
            }

        else:
            # Show available appointments
            return {
                "next": "Speaker",
                "worker_output": f"Here are your upcoming appointments:\n\n{records_text}\n\nWould you like to cancel or reschedule any of them?"
            }

    except Exception as e:
        logger.error("Booking manager error", error=str(e), user_id=user_id)
        return {
            "next": "Speaker",
            "error": str(e)
        }


def format_records_for_user(records: List[Dict[str, Any]]) -> str:
    """
    Format booking records for display to user.

    Args:
        records: List of YClients booking records

    Returns:
        Formatted string
    """
    lines = []
    for idx, record in enumerate(records, 1):
        date = record.get('datetime', 'N/A')  # Actual field depends on YClients API
        service = record.get('services', [{}])[0].get('title', 'Service') if record.get('services') else 'Service'
        staff = record.get('staff', {}).get('name', 'Staff') if record.get('staff') else 'Staff'

        lines.append(f"{idx}. {date} - {service} with {staff}")

    return "\n".join(lines)

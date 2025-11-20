from app.state.schema import AgentState, BookingDraft
from app.services.yclients import YClientsClient
from app.core.config import settings
from typing import List, Optional, Dict, Any
from datetime import datetime
from zoneinfo import ZoneInfo
import structlog

logger = structlog.get_logger()

# Simple fuzzy matcher (placeholder for more complex logic)
def find_best_match(query: str, items: List[dict], key: str) -> Optional[dict]:
    if not query:
        return None
    query = query.lower()
    for item in items:
        if query in item[key].lower():
            return item
    return None

async def slot_hunter_node(state: AgentState):
    draft: BookingDraft = state.get("booking_draft")
    if not draft:
        return {"next": "Speaker", "worker_output": "No booking draft found."}

    # Get tenant context from state
    tenant = state.get("tenant")
    if not tenant or not tenant.yclients_salon_id:
        logger.error("No tenant context found in state")
        return {
            "next": "Speaker",
            "error": "Configuration error: tenant not found"
        }

    timezone_str = tenant.timezone if hasattr(tenant, 'timezone') else "Europe/Moscow"

    # Initialize YClients client with tenant's details
    company_id = tenant.yclients_salon_id
    client = YClientsClient(
        company_id=company_id,
        partner_token=tenant.partner_token,
        user_token=tenant.user_token
    )

    try:
        # 1. Resolve Service
        if draft.service_name and not draft.service_id:
            services = await client.get_services()
            # Convert to dict for matcher
            services_dict = [s.model_dump() for s in services]
            match = find_best_match(draft.service_name, services_dict, "title")
            if match:
                draft.service_id = match["id"]
                draft.service_name = match["title"] # Correct the name
            else:
                return {"next": "Speaker", "worker_output": f"I couldn't find a service named '{draft.service_name}'. We have: {', '.join([s.title for s in services[:5]])}..."}

        # 2. Resolve Staff
        if draft.staff_name and not draft.staff_id:
            staff = await client.get_staff()
            staff_dict = [s.model_dump() for s in staff]
            match = find_best_match(draft.staff_name, staff_dict, "name")
            if match:
                draft.staff_id = match["id"]
                draft.staff_name = match["name"]
            else:
                 return {"next": "Speaker", "worker_output": f"I couldn't find a staff member named '{draft.staff_name}'."}

        # 3. Check Availability
        # Case A: Have Service, need Dates
        if draft.service_id and not draft.date:
            dates = await client.get_available_dates(service_ids=[draft.service_id], staff_id=draft.staff_id)
            if not dates:
                # Module 5: Waitlist logic
                # If no dates available, route to Wishlist
                return {
                    "next": "Wishlist",
                    "worker_output": "No dates available."
                }
            return {
                "booking_draft": draft,
                "next": "Speaker",
                "worker_output": f"Available dates for {draft.service_name}: {', '.join(dates[:5])}"
            }

        # Case B: Have Service + Date, need Times
        if draft.service_id and draft.date and not draft.time:

            target_staff_id = draft.staff_id or 0

            if not target_staff_id:
                 # If no staff selected, ask to select master or try find anyone
                 # For now, listing staff available on this date if possible, or just ask user.
                 staff_list = await client.get_staff(service_ids=[draft.service_id])
                 return {
                    "booking_draft": draft,
                    "next": "Speaker",
                    "worker_output": f"Who would you like to book with? Available staff: {', '.join([s.name for s in staff_list])}"
                 }

            times = await client.get_available_times(draft.date, target_staff_id, [draft.service_id])

            if not times:
                 return {
                     "next": "Wishlist",
                     "worker_output": "No times available on this date."
                 }

            # Module 4: Rich UI Payload
            # Instead of just returning text, we populate ui_payload

            # times is a list of TimeSlot objects (time, seance_length, etc.)
            # Format for UI: [{"id": "...", "time": "10:00", "date": "..."}]
            slots_data = []
            for t in times:
                slots_data.append({
                    "id": str(t.time), # using time as ID for simplicity
                    "time": t.time,
                    "date": draft.date
                })

            return {
                "booking_draft": draft,
                "next": "Speaker",
                "worker_output": f"Slots found. Show keyboard.",
                "ui_payload": {
                    "type": "slots_keyboard",
                    "data": slots_data
                }
            }

        # Case C: Have Everything -> Ready to Book (or confirm)
        if draft.service_id and draft.date and draft.time:
            # Если клиент уже подтвердил - создаем запись!
            if draft.confirmed:
                # Получаем user context для телефона и имени
                user = state.get("user")
                if not user or not user.phone:
                    return {
                        "booking_draft": draft,
                        "next": "Speaker",
                        "error": "Для записи нужен номер телефона. Пожалуйста, укажите ваш телефон."
                    }

                # Module 7.2: Race Condition Protection (Re-validation)
                # Check: Call get_available_times again specifically for this slot.
                try:
                    logger.info("Re-validating slot", date=draft.date, staff=draft.staff_id, time=draft.time)
                    valid_times = await client.get_available_times(draft.date, draft.staff_id, [draft.service_id])

                    is_still_available = any(t.time == draft.time for t in valid_times)

                    if not is_still_available:
                        logger.warning("Slot taken during race condition check", draft=draft)
                        # Find what is left
                        available_slots_text = ", ".join([t.time for t in valid_times[:5]])
                        msg = f"Упс, пока мы общались, слот на {draft.time} уже заняли 😔."
                        if valid_times:
                             msg += f" Вот что осталось: {available_slots_text}"
                             # Reset time so user can pick again
                             draft.time = None
                             draft.confirmed = False

                             # Also offer keyboard again
                             slots_data = [{"id": str(t.time), "time": t.time, "date": draft.date} for t in valid_times]

                             return {
                                 "booking_draft": draft,
                                 "next": "Speaker",
                                 "worker_output": msg,
                                 "ui_payload": {
                                     "type": "slots_keyboard",
                                     "data": slots_data
                                 }
                             }
                        else:
                             msg += " На этот день больше нет мест."
                             return {
                                 "next": "Wishlist", # Offer waitlist
                                 "worker_output": msg
                             }

                except Exception as e:
                     logger.error("Re-validation failed", error=str(e))
                     # If check fails, should we block? Probably safer to try booking or fail.
                     # Let's try to proceed to create_booking, API will reject if taken.
                     pass

                # Создаем запись через YClients API
                try:
                    logger.info("Creating booking", draft=draft.model_dump(), user_phone=user.phone)

                    if draft.datetime:
                        iso_datetime = draft.datetime
                    else:
                        # Module 7.1: Timezone Awareness
                        # Generate ISO datetime from date + time + timezone
                        # We use the tenant timezone from context
                        # "2025-11-20T10:00:00" + offset
                        # We need proper conversion.

                        dt_str = f"{draft.date} {draft.time}"
                        dt_naive = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
                        tz = ZoneInfo(timezone_str)
                        dt_aware = dt_naive.replace(tzinfo=tz)
                        iso_datetime = dt_aware.isoformat()

                    logger.info("Using datetime for booking", iso_datetime=iso_datetime)

                    booking_result = await client.create_booking(
                        phone=user.phone,
                        fullname=user.name or "Клиент",
                        staff_id=draft.staff_id,
                        service_ids=[draft.service_id],
                        datetime=iso_datetime
                    )

                    logger.info("Booking created successfully", booking_id=booking_result.get('id'))

                    return {
                        "booking_draft": BookingDraft(),  # Очищаем черновик
                        "next": "Speaker",
                        "worker_output": f"✅ Отлично! Вы записаны на {draft.service_name} к {draft.staff_name} на {draft.date} в {draft.time}!\n\nЖдём вас! 😊"
                    }

                except Exception as e:
                    logger.error("Failed to create booking", error=str(e), exc_info=True)
                    return {
                        "booking_draft": draft,
                        "next": "Speaker",
                        "error": f"Не удалось создать запись: {str(e)}. Попробуйте еще раз или обратитесь к администратору."
                    }

            # Если еще не подтвердил - просим подтверждение
            else:
                return {
                    "booking_draft": draft,
                    "next": "Speaker",
                    "worker_output": f"Записываю вас на {draft.service_name} к {draft.staff_name} на {draft.date} в {draft.time}. Подтверждаете?"
                }

        return {"next": "Speaker", "worker_output": "Проверяю расписание..."}

    except Exception as e:
        logger.error("SlotHunter Error", error=str(e))
        return {"next": "Speaker", "error": str(e)}

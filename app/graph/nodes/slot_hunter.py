from app.state.schema import AgentState, BookingDraft
from app.services.yclients import YClientsClient
from app.core.config import settings
from typing import List, Optional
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
            return {
                "booking_draft": draft,
                "next": "Speaker",
                "worker_output": f"Available dates for {draft.service_name}: {', '.join(dates[:5])}"
            }
            
        # Case B: Have Service + Date, need Times
        if draft.service_id and draft.date and not draft.time:
            # We need a staff_id for get_available_times usually, or we iterate.
            # If staff not selected, YClients might require one or we pick 'any'.
            # For simplicity, if no staff, we might need to ask or pick first available.
            # Let's assume we need to ask for staff OR pick one.
            # But wait, get_available_times usually takes staff_id.
            
            target_staff_id = draft.staff_id or 0 # 0 might mean 'any' in some APIs, or we need to fetch for all.
            
            # If no staff selected, maybe we should ask user or just show times for 'any'.
            # Let's assume we list times for the first available staff or similar.
            # For this MVP, let's just say "Please select a master" if missing, OR try to find times for any.
            
            if not target_staff_id:
                 # Try to find a staff that works on this date
                 staff_list = await client.get_staff(service_ids=[draft.service_id])
                 # This is getting complex. Let's just ask for staff if missing for now.
                 # Or better, return available staff for this date.
                 return {
                    "booking_draft": draft,
                    "next": "Speaker",
                    "worker_output": f"Who would you like to book with? Available staff: {', '.join([s.name for s in staff_list])}"
                 }
            
            times = await client.get_available_times(draft.date, target_staff_id, [draft.service_id])
            return {
                "booking_draft": draft,
                "next": "Speaker",
                "worker_output": f"Available times on {draft.date}: {', '.join([t.time for t in times])}"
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

                # Создаем запись через YClients API
                try:
                    logger.info("Creating booking", draft=draft.model_dump(), user_phone=user.phone)

                    # Формируем ISO datetime для YClients API
                    # Если есть готовый ISO datetime - используем его
                    # Иначе генерируем из date + time + timezone
                    if draft.datetime:
                        iso_datetime = draft.datetime
                    else:
                        # Генерируем ISO datetime из date и time
                        # Формат: "2025-11-20T10:00:00+03:00"
                        # Предполагаем timezone Europe/Moscow (+03:00)
                        iso_datetime = f"{draft.date}T{draft.time}:00+03:00"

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

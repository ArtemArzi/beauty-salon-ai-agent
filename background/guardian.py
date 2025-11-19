import structlog
from app.services.telegram import telegram_service

logger = structlog.get_logger()

async def process_yclients_webhook(payload: dict):
    """
    Handle webhooks from YClients (e.g. booking status change).
    """
    resource = payload.get("resource")
    status = payload.get("status")
    data = payload.get("data", {})
    
    logger.info("YClients Webhook", resource=resource, status=status)
    
    if resource == "record" and status == "update":
        # Check if status changed to cancelled or similar
        # This depends on YClients webhook format
        # For now, just log
        pass
        
    # Example: Notify user if booking is cancelled by admin
    # user_phone = data.get("client", {}).get("phone")
    # Find user_id by phone (needs DB)
    # await telegram_service.send_message(user_id, "Your booking was updated.")

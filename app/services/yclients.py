import httpx
from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from app.core.config import settings
import structlog

logger = structlog.get_logger()

# --- Models ---

class YService(BaseModel):
    id: int
    title: str
    price_min: float
    price_max: float
    duration: int # in seconds or minutes? usually seconds in API, but let's assume seconds for now
    category_id: int

class YStaff(BaseModel):
    id: int
    name: str
    specialization: str
    avatar: Optional[str] = None

class YDate(BaseModel):
    date: str # YYYY-MM-DD
    
class YTime(BaseModel):
    time: str # HH:MM
    datetime: str # ISO format

class YClient(BaseModel):
    id: int
    name: str
    phone: str
    email: Optional[str] = None

# --- Client ---

class YClientsClient:
    def __init__(self, company_id: int, partner_token: str, user_token: str = None):
        if not partner_token:
            raise ValueError("YClients partner_token is required")

        self.company_id = company_id
        self.partner_token = partner_token
        # Fallback to partner_token for user_token to maintain old (buggy) behavior if not provided
        self.user_token = user_token or partner_token 
        self.base_url = "https://api.yclients.com/api/v1"
        
        self.headers = {
            "Authorization": f"Bearer {self.partner_token}, User {self.user_token}",
            "Accept": "application/vnd.yclients.v2+json",
            "Content-Type": "application/json"
        }
        
    async def _request(self, method: str, endpoint: str, params: Dict = None, data: Dict = None) -> Dict:
        url = f"{self.base_url}/{endpoint}"
        async with httpx.AsyncClient() as client:
            try:
                response = await client.request(method, url, headers=self.headers, params=params, json=data)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPStatusError as e:
                logger.error("YClients API Error", status=e.response.status_code, body=e.response.text)
                raise
            except Exception as e:
                logger.error("YClients Request Failed", error=str(e))
                raise

    async def get_services(self) -> List[YService]:
        """
        Get list of services for the company.
        """
        data = await self._request("GET", f"company/{self.company_id}/services")
        # Assuming data['data'] contains the list, typical for YClients
        return [YService(**item) for item in data.get('data', [])]

    async def get_staff(self, service_ids: List[int] = None) -> List[YStaff]:
        """
        Get list of staff, optionally filtered by service.
        """
        params = {}
        if service_ids:
            params['service_ids'] = service_ids
            
        data = await self._request("GET", f"company/{self.company_id}/staff", params=params)
        return [YStaff(**item) for item in data.get('data', [])]

    async def get_available_dates(self, staff_id: Optional[int] = None, service_ids: List[int] = None) -> List[str]:
        """
        Get available dates for booking.
        """
        params = {}
        if staff_id:
            params['staff_id'] = staff_id
        if service_ids:
            params['service_ids'] = service_ids
            
        data = await self._request("GET", f"book_dates/{self.company_id}", params=params)
        return data.get('booking_dates', [])

    async def get_available_times(self, date: str, staff_id: int, service_ids: List[int]) -> List[YTime]:
        """
        Get available times for a specific date and staff.
        """
        params = {
            'staff_id': staff_id,
            'date': date,
            'service_ids': service_ids
        }
        data = await self._request("GET", f"book_times/{self.company_id}/{staff_id}/{date}", params=params)
        return [YTime(**item) for item in data.get('data', [])] # Check actual response structure

    async def search_client(self, phone: str) -> Optional[int]:
        """
        Search for a client by phone number.

        Args:
            phone: Phone number (e.g., "79991234567")

        Returns:
            Client ID if found, None otherwise
        """
        try:
            data = await self._request(
                "POST",
                f"company/{self.company_id}/clients/search",
                data={"phone": phone}
            )

            # YClients returns a list of matching clients
            if data.get('data') and len(data['data']) > 0:
                client = data['data'][0]
                return client.get('id')
            return None
        except Exception as e:
            logger.error("Client search failed", phone=phone, error=str(e))
            return None

    async def create_client(self, name: str, phone: str, email: Optional[str] = None) -> int:
        """
        Create a new client in YClients.

        Args:
            name: Client's full name
            phone: Phone number
            email: Optional email

        Returns:
            Created client ID
        """
        payload = {
            "name": name,
            "phone": phone,
            "email": email or "bot@4sell.io"
        }

        data = await self._request("POST", f"clients/{self.company_id}", data=payload)

        # Response structure depends on API, but usually returns the created object
        client_id = data.get('data', {}).get('id')
        if not client_id:
            raise ValueError("Failed to create client: no ID returned")

        logger.info("Client created", client_id=client_id, phone=phone)
        return client_id

    async def get_or_create_client(self, phone: str, name: str) -> int:
        """
        Get existing client ID or create a new one.

        Args:
            phone: Phone number
            name: Client's name (used if creating)

        Returns:
            Client ID
        """
        # First, try to find existing client
        client_id = await self.search_client(phone)

        if client_id:
            logger.info("Existing client found", client_id=client_id)
            return client_id

        # If not found, create new
        logger.info("Creating new client", phone=phone)
        return await self.create_client(name, phone)

    async def create_booking(
        self,
        phone: str,
        fullname: str,
        staff_id: int,
        service_ids: List[int],
        datetime: str,
        email: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Create a booking record.

        Args:
            phone: Client phone number
            fullname: Client's full name
            staff_id: Staff member ID
            service_ids: List of service IDs
            datetime: ISO datetime string (from get_available_times)
            email: Optional email

        Returns:
            {"record_id": int, "record_hash": str, ...}
        """
        payload = {
            "phone": phone,
            "fullname": fullname,
            "email": email or "bot@4sell.io",
            "appointments": [
                {
                    "id": 1,  # Appointment ID within the booking
                    "services": service_ids,
                    "staff_id": staff_id,
                    "datetime": datetime
                }
            ]
        }

        data = await self._request("POST", f"book_record/{self.company_id}", data=payload)

        # YClients возвращает {"success": true, "data": [...]} где data - массив записей
        logger.info("Booking API response", response=data)

        result_data = data.get('data', [])
        if isinstance(result_data, list) and len(result_data) > 0:
            record = result_data[0]
            logger.info("Booking created", record_id=record.get('id'))
            return record
        elif isinstance(result_data, dict):
            logger.info("Booking created", record_id=result_data.get('id'))
            return result_data
        else:
            logger.error("Unexpected booking response format", data=data)
            return {}

    async def get_records(self, client_id: Optional[int] = None, phone: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Get booking records for a client.

        Args:
            client_id: Client ID in YClients
            phone: Alternative to client_id - search by phone

        Returns:
            List of booking records
        """
        if not client_id and phone:
            client_id = await self.search_client(phone)

        if not client_id:
            logger.warning("Cannot get records: no client_id")
            return []

        params = {"client_id": client_id}
        data = await self._request("GET", f"records/{self.company_id}", params=params)

        return data.get('data', [])

    async def delete_record(self, record_id: int) -> bool:
        """
        Delete (cancel) a booking record.

        Args:
            record_id: ID of the record to delete

        Returns:
            True if successful
        """
        try:
            await self._request("DELETE", f"record/{self.company_id}/{record_id}")
            logger.info("Record deleted", record_id=record_id)
            return True
        except Exception as e:
            logger.error("Failed to delete record", record_id=record_id, error=str(e))
            return False


"""
Mock объекты для тестирования без реальных API
Используйте эти моки для локальной разработки
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta


class MockYClientsClient:
    """Mock YClients API client для тестирования"""

    def __init__(self, company_id: int, partner_token: str = None):
        self.company_id = company_id
        self.partner_token = partner_token
        self._mock_services = [
            {"id": 1, "title": "Стрижка", "price_min": 1500, "price_max": 3000, "duration": 3600, "category_id": 1},
            {"id": 2, "title": "Окрашивание", "price_min": 3000, "price_max": 8000, "duration": 7200, "category_id": 1},
            {"id": 3, "title": "Маникюр", "price_min": 1000, "price_max": 2000, "duration": 3600, "category_id": 2},
        ]
        self._mock_staff = [
            {"id": 1, "name": "Анна", "specialization": "Парикмахер", "avatar": None},
            {"id": 2, "name": "Мария", "specialization": "Колорист", "avatar": None},
            {"id": 3, "name": "Елена", "specialization": "Мастер маникюра", "avatar": None},
        ]
        self._mock_clients = {}
        self._mock_records = {}
        self._record_counter = 1

    async def get_services(self) -> List[Dict]:
        """Вернуть список услуг"""
        return self._mock_services

    async def get_staff(self, service_ids: List[int] = None) -> List[Dict]:
        """Вернуть список мастеров"""
        return self._mock_staff

    async def get_available_dates(
        self,
        staff_id: Optional[int] = None,
        service_ids: List[int] = None
    ) -> List[str]:
        """Вернуть доступные даты (следующие 7 дней)"""
        today = datetime.now()
        dates = []
        for i in range(1, 8):
            date = (today + timedelta(days=i)).strftime("%Y-%m-%d")
            dates.append(date)
        return dates

    async def get_available_times(
        self,
        date: str,
        staff_id: int,
        service_ids: List[int]
    ) -> List[Dict]:
        """Вернуть доступные времена"""
        base_date = datetime.strptime(date, "%Y-%m-%d")
        times = []

        # Генерируем времена с 10:00 до 18:00 каждые 2 часа
        for hour in [10, 12, 14, 16, 18]:
            time_obj = base_date.replace(hour=hour, minute=0, second=0)
            times.append({
                "time": time_obj.strftime("%H:%M"),
                "seance_length": 3600,
                "datetime": time_obj.strftime("%Y-%m-%dT%H:%M:%S+03:00")
            })

        return times

    async def search_client(self, phone: str) -> Optional[int]:
        """Поиск клиента по телефону"""
        for client_id, client_data in self._mock_clients.items():
            if client_data["phone"] == phone:
                return client_id
        return None

    async def create_client(self, name: str, phone: str, email: Optional[str] = None) -> int:
        """Создать нового клиента"""
        client_id = len(self._mock_clients) + 1
        self._mock_clients[client_id] = {
            "id": client_id,
            "name": name,
            "phone": phone,
            "email": email or "bot@4sell.io"
        }
        return client_id

    async def get_or_create_client(self, phone: str, name: str) -> int:
        """Получить или создать клиента"""
        client_id = await self.search_client(phone)
        if client_id:
            return client_id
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
        """Создать запись"""
        record_id = self._record_counter
        self._record_counter += 1

        record = {
            "id": record_id,
            "phone": phone,
            "fullname": fullname,
            "staff_id": staff_id,
            "service_ids": service_ids,
            "datetime": datetime,
            "status": "confirmed",
            "hash": f"mock_hash_{record_id}"
        }

        self._mock_records[record_id] = record
        return record

    async def get_records(
        self,
        client_id: Optional[int] = None,
        phone: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Получить записи клиента"""
        if phone:
            return [
                r for r in self._mock_records.values()
                if r.get("phone") == phone and r.get("status") != "cancelled"
            ]
        return list(self._mock_records.values())

    async def delete_record(self, record_id: int) -> bool:
        """Отменить запись"""
        if record_id in self._mock_records:
            self._mock_records[record_id]["status"] = "cancelled"
            return True
        return False


class MockSupabaseClient:
    """Mock Supabase client для тестирования"""

    def __init__(self):
        self._clients = {}
        self._sessions = {}
        self._wishlist = {}

    def rpc(self, function_name: str, params: Dict[str, Any]):
        """Mock RPC вызов"""
        class MockResponse:
            def __init__(self, data):
                self.data = data

            def execute(self):
                return self

        # Simulate different RPC functions
        if function_name == "get_or_create_client_v2":
            client_id = f"mock-client-{params['p_external_id']}"
            is_new = client_id not in self._clients

            if is_new:
                self._clients[client_id] = {
                    "client_id": client_id,
                    "tenant_id": params["p_tenant_id"],
                    "external_id": params["p_external_id"],
                    "channel": params["p_channel"]
                }

            return MockResponse({"client_id": client_id, "is_new": is_new})

        elif function_name == "upsert_session_state_v2":
            session_id = params["p_session_id"]
            self._sessions[session_id] = params
            return MockResponse({"status": "ok"})

        elif function_name == "upsert_wishlist_item_v2":
            item_id = f"wishlist-{len(self._wishlist) + 1}"
            self._wishlist[item_id] = params
            return MockResponse({"item_id": item_id, "status": "created"})

        elif function_name == "close_session_v2":
            return MockResponse({"status": "closed"})

        elif function_name == "update_user_profile_v2":
            return MockResponse({"status": "updated"})

        elif function_name == "log_trajectory_step_v2":
            return MockResponse({"status": "logged"})

        else:
            return MockResponse({"error": f"Unknown RPC function: {function_name}"})


# Singleton instances для использования в тестах
mock_yclients = MockYClientsClient(company_id=12345)
mock_supabase = MockSupabaseClient()

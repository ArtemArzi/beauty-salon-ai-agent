# **03\. Внешние Интеграции (API Clients)**

## **Обзор**

Этот документ описывает слой взаимодействия с внешними сервисами (app/services/).  
Задача этого слоя: Изолировать бизнес-логику от деталей HTTP-запросов, авторизации и обработки "сырых" ответов API.  
**Архитектурные правила:**

1. **Async Only:** Все клиенты используют httpx.AsyncClient.  
2. **Pydantic Models:** Методы возвращают строго типизированные объекты, а не dict.  
3. **Error Boundary:** Клиенты должны перехватывать сетевые ошибки и выбрасывать кастомные исключения (например, YClientsAPIError), чтобы Граф мог их обработать.

## **1\. YClients API Client**

Файл: app/services/yclients.py  
Base URL: https://api.yclients.com/api/v1

### **Авторизация**

Каждый запрос должен содержать заголовки, сформированные из контекста тенанта (state.tenant):

Authorization: Bearer {partner\_token}, User {user\_token}  
Accept: application/vnd.api.v2+json  
Content-Type: application/json

### **Класс YClientsClient**

#### **A. Методы поиска (Read)**

1. **get\_available\_dates**  
   * **Endpoint:** GET /book\_dates/{company\_id}  
   * **Параметры:**  
     * staff\_id (int, опционально)  
     * service\_id (int, опционально)  
     * date\_from (str, YYYY-MM-DD)  
     * date\_to (str, YYYY-MM-DD)  
   * **Возвращает:** List\[str\] (список дат: \['2025-11-20', '2025-11-21'\]).  
   * **Логика:** Если API возвращает пустой список или 404 — возвращать \[\].  
2. **get\_available\_times**  
   * **Endpoint:** GET /book\_times/{company\_id}/{staff\_id}/{date}  
   * **Параметры:** service\_id (int, опционально).  
   * **Возвращает:** List\[TimeSlot\].  
   * **Модель TimeSlot:**  
     class TimeSlot(BaseModel):  
         time: str          \# "14:00"  
         seance\_length: int \# Длительность в секундах  
         datetime: str      \# "2025-11-20T14:00:00+03:00" (Важно для записи\!)

3. **get\_services**  
   * **Endpoint:** GET /services/{company\_id}  
   * **Параметры:** staff\_id (опционально).  
   * **Использование:**  
     * Для Wizard: показать категории и топ услуг.  
     * Для Fuzzy Search: найти service\_id по тексту "маникюр".  
4. **get\_staff**  
   * **Endpoint:** GET /staff/{company\_id}  
   * **Использование:** Для Wizard (выбор мастера) и валидации имен.

#### **B. Методы записи (Write)**

5. **search\_client**  
   * **Endpoint:** POST /company/{company\_id}/clients/search  
   * **Body:** { "phone": "79991234567" }  
   * **Возвращает:** Optional\[int\] (ID клиента или None).  
6. **create\_client**  
   * **Endpoint:** POST /clients/{company\_id}  
   * **Body:** { "name": "Имя", "phone": "79991234567" }  
   * **Возвращает:** int (ID созданного клиента).  
7. **create\_booking**  
   * **Endpoint:** POST /book\_record/{company\_id}  
   * **Body:**  
     {  
       "phone": "7999...",  
       "fullname": "Имя",  
       "email": "bot@4sell.io",  
       "appointments": \[  
         {  
           "id": 1,  
           "services": \[123\],        // ID услуги  
           "staff\_id": 456,          // ID мастера  
           "datetime": "2025-..."    // ISO строка из get\_available\_times  
         }  
       \]  
     }

   * **Возвращает:** BookingResult (содержит record\_id и record\_hash).

## **2\. Telegram Service**

Файл: app/services/telegram.py  
Библиотека: httpx.  
Поскольку мы используем Webhooks \+ FastAPI, нам **не нужен** Dispatcher из aiogram. Нам нужен только легкий клиент для отправки.

### **Класс TelegramService**

1. **send\_message**  
   * **Аргументы:** chat\_id, text, reply\_markup (опционально).  
   * **Логика:** Отправка простого текста.  
   * **Parse Mode:** Предпочтительно Markdown (но аккуратно с экранированием\!).  
2. **send\_slots\_keyboard** (Специализированный метод)  
   * **Аргументы:** chat\_id, text, slots: List\[TimeSlot\].  
   * **Логика:**  
     1. Берет список слотов.  
     2. Формирует Inline-кнопки: 14:00, 15:30.  
     3. Callback Data: Должен быть компактным (\<64 байт)\!  
        Формат: bk:{date\_short}:{time}:{staff\_id}.  
3. **answer\_callback**  
   * **Аргументы:** callback\_query\_id.  
   * **Назначение:** Убрать "часики" загрузки у пользователя после нажатия кнопки.

### **Входящие данные (Webhook Schema)**

Для валидации входящего JSON в main.py использовать эту модель:

class TelegramWebhook(BaseModel):  
    update\_id: int  
    message: Optional\[dict\] \= None  
    callback\_query: Optional\[dict\] \= None  
      
    @property  
    def chat\_id(self) \-\> int:  
        if self.message:  
            return self.message\['chat'\]\['id'\]  
        if self.callback\_query:  
            return self.callback\_query\['message'\]\['chat'\]\['id'\]  
        return 0  
          
    @property  
    def user\_text(self) \-\> str:  
        if self.message:  
            return self.message.get('text', '')  
        return ""

## **Рекомендации по реализации**

1. Логирование ошибок:  
   В YClientsClient оберни вызовы в try/except. Если API вернуло не 200, обязательно логируй тело ответа (response.text). YClients часто пишет причину ошибки именно там (например, "user\_token expired").  
2. Таймауты:  
   Установи таймаут для httpx (например, 10 секунд). YClients иногда может "тупить", мы не должны вешать весь сервер.  
3. Mocking:  
   Для локальной разработки удобно сделать MockYClientsClient, который возвращает фейковые слоты, чтобы не спамить реальный API салона при тестах.
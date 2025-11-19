# Настройка RPC-функции для загрузки контекста (ФИНАЛЬНАЯ ВЕРСИЯ)

Этот документ содержит SQL-код и инструкции для создания RPC-функции `get_user_and_tenant_context` в вашей базе данных Supabase. Эта функция является **критически важной** для работы мульти-тенантной архитектуры и исправления ошибок авторизации с YClients.

## Замечания по структуре данных

Этот код основан на структуре таблиц, которую вы предоставили. В частности:
1.  ID пользователя Telegram хранится в колонке `telegram_chat_id` таблицы `clients_v2`.
2.  Имя пользователя хранится в колонке `full_name` таблицы `clients_v2`.
3.  ID салона для YClients хранится в колонке `slug` таблицы `tenants_v2`.
4.  API-токены (`yclients_partner_token`, `yclients_user_token`) хранятся внутри JSON-колонки `metadata` в таблице `tenants_v2`.
5.  В таблице `tenants_v2` отсутствует колонка `timezone`, поэтому она не включается в ответ функции. Код приложения в Python установит значение по умолчанию.

## SQL-код для функции (Версия 4 - Финальная)

Скопируйте и выполните этот код в разделе **SQL Editor** вашего проекта Supabase. Он заменит любую предыдущую версию этой функции.

```sql
CREATE OR REPLACE FUNCTION get_user_and_tenant_context(
    p_telegram_id bigint, -- ID пользователя из Telegram
    p_username text,
    p_chat_id bigint -- ID чата из Telegram
)
RETURNS json
LANGUAGE plpgsql
SECURITY DEFINER
AS $$
DECLARE
    v_client_record record;
    v_tenant_record record;
    v_default_tenant_id uuid;
BEGIN
    -- 1. Ищем клиента по его ID пользователя Telegram.
    SELECT * INTO v_client_record
    FROM public.clients_v2
    WHERE telegram_chat_id = p_telegram_id;

    -- 2. Если клиент не найден, создаем нового.
    IF NOT FOUND THEN
        -- Привязываем нового пользователя к первому попавшемуся салону.
        -- Это упрощение для MVP.
        SELECT id INTO v_default_tenant_id FROM public.tenants_v2 LIMIT 1;

        IF v_default_tenant_id IS NULL THEN
            RAISE EXCEPTION 'В базе данных нет ни одного салона. Невозможно создать клиента.';
        END IF;

        -- Создаем запись, используя правильное имя колонки `full_name`.
        INSERT INTO public.clients_v2 (tenant_id, full_name, telegram_chat_id)
        VALUES (v_default_tenant_id, p_username, p_telegram_id)
        RETURNING * INTO v_client_record;
    END IF;

    -- 3. Получаем данные салона, к которому привязан клиент.
    SELECT * INTO v_tenant_record
    FROM public.tenants_v2
    WHERE id = v_client_record.tenant_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Не найден салон для клиента с ID %', v_client_record.id;
    END IF;
    
    -- 4. Собираем и возвращаем JSON, используя правильные имена колонок.
    RETURN json_build_object(
        'user_info', json_build_object(
            'id', v_client_record.id,
            'telegram_id', v_client_record.telegram_chat_id, 
            'name', v_client_record.full_name,
            'phone', v_client_record.phone,
            'yclients_id', v_client_record.yclients_client_id
        ),
        'tenant_info', json_build_object(
            'id', v_tenant_record.id,
            'yclients_salon_id', v_tenant_record.slug,
            -- Поле timezone убрано, т.к. его нет в таблице.
            'metadata', v_tenant_record.metadata 
        )
    );
END;
$$;
```

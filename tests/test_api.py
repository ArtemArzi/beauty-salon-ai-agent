import pytest

@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "app": "BeautyAgent"}

@pytest.mark.asyncio
async def test_webhook_empty_payload(client):
    response = await client.post("/webhook", json={})
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

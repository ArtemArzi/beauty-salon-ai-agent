import pytest

@pytest.mark.asyncio
async def test_health_check(client):
    response = await client.get("/")
    assert response.status_code == 200
    # The app name might vary based on config default, but status is ok
    assert response.json()["status"] == "ok"

@pytest.mark.asyncio
async def test_webhook_empty_payload(client):
    response = await client.post("/webhook", json={})
    assert response.status_code == 200
    # The code returns detail now if no message
    assert response.json()["status"] == "ok"
    assert "detail" in response.json()

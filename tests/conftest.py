import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from app.main import app
from app.db.buffer import init_db

@pytest_asyncio.fixture
async def db_setup():
    """Initialize DB before tests"""
    await init_db()
    yield

@pytest_asyncio.fixture
async def client(db_setup):
    # Ensure DB is set up before client is used
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c

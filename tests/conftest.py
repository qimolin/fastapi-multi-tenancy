"""Test configuration and fixtures.

Sets up a test database and handles cleanup between tests.
"""

from typing import Any, AsyncGenerator, Awaitable, cast

import asyncpg
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from src.config import settings
from src.models import Base
from src.dependencies import get_db_session
from src.main import app


class _FakeRedis:
    """Simple in-memory redis substitute for tests."""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    async def setex(self, key: str, _ttl_seconds: int, value: str) -> bool:
        self._store[key] = value
        return True

    async def exists(self, key: str) -> int:
        return 1 if key in self._store else 0

    async def delete(self, key: str) -> int:
        return 1 if self._store.pop(key, None) is not None else 0

    async def flushdb(self) -> None:
        self._store.clear()


# Test database URL - use separate database for tests
# Replace the database name with 'test_db'
_db_url_parts = settings.database_url.rsplit("/", 1)
TEST_DATABASE_URL = _db_url_parts[0] + "/test_db"


@pytest.fixture(scope="session", autouse=True)
def _ensure_test_database_exists() -> None:
    """
    Ensure test database exists before running tests.
    Runs automatically once per test session.
    """
    import asyncio

    async def _create_db() -> None:
        """Create test database if it doesn't exist."""
        # Parse connection details from DATABASE_URL
        # postgresql+asyncpg://user:password@host:port/database
        url_parts = settings.database_url.split("://")[1]
        user_pass, host_db = url_parts.split("@")
        user, password = user_pass.split(":")
        host_port, _ = host_db.split("/", 1)
        host, port = host_port.split(":")

        connection = await asyncpg.connect(
            user=user,
            password=password,
            host=host,
            port=int(port),
            database="postgres",
        )

        try:
            # Check if test database exists
            databases = await connection.fetch(
                "SELECT datname FROM pg_database WHERE datname = 'test_db'"
            )
            if not databases:
                # Create the test database
                await connection.execute("CREATE DATABASE test_db")
        finally:
            await connection.close()

    # Run the async function
    try:
        asyncio.run(_create_db())
    except Exception:
        # Database might already exist or other connection issues
        # This is fine - SQLAlchemy will handle schema creation
        pass


@pytest_asyncio.fixture(scope="function")
async def test_engine() -> AsyncGenerator[Any, None]:
    """
    Create test database engine and schema for each test function.
    Each test gets a fresh database with all tables created.
    """
    engine = create_async_engine(TEST_DATABASE_URL, echo=False, future=True)

    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield engine

    # Cleanup - drop all tables after test
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def test_db_session(test_engine: Any) -> AsyncGenerator[AsyncSession, None]:
    """
    Create a new database session for each test.
    The session will not auto-commit, and changes persist within a test.
    Database tables are recreated for each test via test_engine fixture.
    """
    session_factory = async_sessionmaker(
        test_engine, class_=AsyncSession, expire_on_commit=False
    )

    async with session_factory() as session:
        yield session
        # Rollback any uncommitted changes
        await session.rollback()


@pytest_asyncio.fixture(scope="function", autouse=True)
async def _configure_redis(
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
) -> AsyncGenerator[None, None]:
    """Use real redis for integration tests and a stub for unit tests."""
    from src.auth import service as auth_service
    from src.config import settings
    import redis.asyncio as redis

    if request.node.get_closest_marker("integration"):
        # Create a per-test Redis client bound to the current event loop.
        redis_client = redis.from_url(settings.redis_url, decode_responses=True)
        monkeypatch.setattr(auth_service, "redis_client", redis_client)

        try:
            await cast(Awaitable[bool], redis_client.ping())
            await redis_client.flushdb()
        except Exception as exc:
            try:
                await redis_client.aclose()
            except Exception:
                pass
            pytest.skip(f"Redis unavailable for integration tests: {str(exc)[:100]}")

        yield

        try:
            await redis_client.flushdb()
        except Exception:
            pass
        finally:
            await redis_client.aclose()
        return

    # For non-integration tests, use fake Redis
    fake_redis = _FakeRedis()
    monkeypatch.setattr(auth_service, "redis_client", fake_redis)
    yield


@pytest_asyncio.fixture(scope="function")
async def client(test_db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create test HTTP client with dependency override."""
    def override_get_db_session() -> AsyncSession:
        return test_db_session

    app.dependency_overrides[get_db_session] = override_get_db_session

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def test_tenant(test_db_session: AsyncSession) -> dict[str, Any]:
    """Create a test tenant."""
    from uuid import uuid4

    from src.tenants.models import Tenant

    tenant = Tenant(
        id=uuid4(),
        name="Test Tenant",
    )
    test_db_session.add(tenant)
    await test_db_session.flush()
    return {"id": tenant.id, "name": tenant.name}


@pytest_asyncio.fixture(scope="function")
async def test_admin_user(
    test_db_session: AsyncSession, test_tenant: dict[str, Any]
) -> dict[str, Any]:
    """Create a test admin user."""
    from uuid import uuid4

    from src.auth.models import User
    from src.auth.service import hash_password

    user = User(
        id=uuid4(),
        tenant_id=test_tenant["id"],
        email="admin@test.com",
        hashed_password=hash_password("password123"),
        role="admin",
        is_active=True,
    )
    test_db_session.add(user)
    await test_db_session.flush()
    return {
        "id": user.id,
        "tenant_id": user.tenant_id,
        "email": user.email,
        "role": user.role,
    }


@pytest_asyncio.fixture(scope="function")
async def test_member_user(
    test_db_session: AsyncSession, test_tenant: dict[str, Any]
) -> dict[str, Any]:
    """Create a test member user."""
    from uuid import uuid4

    from src.auth.models import User
    from src.auth.service import hash_password

    user = User(
        id=uuid4(),
        tenant_id=test_tenant["id"],
        email="member@test.com",
        hashed_password=hash_password("password123"),
        role="member",
        is_active=True,
    )
    test_db_session.add(user)
    await test_db_session.flush()
    return {
        "id": user.id,
        "tenant_id": user.tenant_id,
        "email": user.email,
        "role": user.role,
    }


@pytest_asyncio.fixture(scope="function")
async def admin_auth_headers(
    client: AsyncClient, test_admin_user: dict[str, Any]
) -> dict[str, str]:
    """Get auth headers for admin user."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": test_admin_user["email"], "password": "password123"},
    )
    assert response.status_code == 200
    data = response.json()
    return {"Authorization": f"Bearer {data['access_token']}"}


@pytest_asyncio.fixture(scope="function")
async def member_auth_headers(
    client: AsyncClient, test_member_user: dict[str, Any]
) -> dict[str, str]:
    """Get auth headers for member user."""
    response = await client.post(
        "/api/v1/auth/login",
        data={"username": test_member_user["email"], "password": "password123"},
    )
    assert response.status_code == 200
    data = response.json()
    return {"Authorization": f"Bearer {data['access_token']}"}

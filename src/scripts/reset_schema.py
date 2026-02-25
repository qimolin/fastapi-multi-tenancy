import asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from src.database import engine
from src.config import settings


SCHEMA_NAME = "public"


async def reset_schema(async_engine: AsyncEngine) -> None:
    print(f"Resetting schema '{SCHEMA_NAME}' in database: {settings.database_url!r}")

    async with async_engine.begin() as conn:
        # Drop schema with all contained objects
        print(f"Dropping schema {SCHEMA_NAME} CASCADE...")
        await conn.execute(text(f"DROP SCHEMA IF EXISTS {SCHEMA_NAME} CASCADE;"))

        # Recreate the schema
        print(f"Recreating schema {SCHEMA_NAME}...")
        await conn.execute(text(f"CREATE SCHEMA {SCHEMA_NAME};"))

        # Optionally set default schema (Postgres usually defaults to 'public')
        await conn.execute(text(f"GRANT ALL ON SCHEMA {SCHEMA_NAME} TO CURRENT_USER;"))

    print("Schema reset complete.")


async def main() -> None:
    await reset_schema(engine)


if __name__ == "__main__":
    asyncio.run(main())

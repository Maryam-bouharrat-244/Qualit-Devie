import asyncio
from urllib.request import urlopen

from sqlalchemy import text

from app.db.session import create_database_engine


async def check_postgis() -> None:
    engine = create_database_engine()
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT PostGIS_Version()"))
    finally:
        await engine.dispose()


def check_api() -> None:
    with urlopen("http://localhost:8000/health", timeout=2) as response:
        if response.status != 200:
            raise RuntimeError(f"API health check returned {response.status}")


if __name__ == "__main__":
    asyncio.run(check_postgis())
    check_api()
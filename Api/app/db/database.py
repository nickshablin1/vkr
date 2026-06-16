from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

from config import settings


engine = create_async_engine(
    url=settings.DB_URL,
    echo=False
)
new_session = async_sessionmaker(engine, expire_on_commit=False)

async def close_db_connections():
    async with engine.begin() as conn:
        await conn.close()
    await engine.dispose()

class Base(DeclarativeBase):
    pass


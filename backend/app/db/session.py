from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import get_settings

settings = get_settings()

_engine_kwargs: dict = {
    # SQL echo logs full statements *and bound parameters* — which for this app
    # means emails, names, etc. in the logs. Off by default (even in DEBUG);
    # opt in with SQL_ECHO=1 for local debugging only.
    "echo": settings.SQL_ECHO,
    "pool_pre_ping": True,
}
# SQLite (tests / in-memory) uses StaticPool — pool_size/max_overflow are invalid
# there as of SQLAlchemy 2.0.57+.
if not settings.DATABASE_URL.startswith("sqlite"):
    _engine_kwargs["pool_size"] = 20
    _engine_kwargs["max_overflow"] = 10

engine = create_async_engine(settings.DATABASE_URL, **_engine_kwargs)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

from collections.abc import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings


# ---------------------------------------------------------
# Database Engine
# ---------------------------------------------------------

engine = create_engine(
    settings.DATABASE_URL,
    pool_pre_ping=True,
    pool_size=settings.DB_POOL_SIZE,
    max_overflow=settings.DB_MAX_OVERFLOW,
    pool_timeout=settings.DB_POOL_TIMEOUT,
)


# ---------------------------------------------------------
# Session Factory
# ---------------------------------------------------------

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
)


# ---------------------------------------------------------
# Giving the connection back during long AI calls
# ---------------------------------------------------------
#
# A request keeps its database connection from its first query until the end of its transaction. An AI call can
# take a minute or two, so 15 people generating at once used to hold every pooled connection and everyone else's
# requests failed with "QueuePool limit ... reached". The AI services call release_db_connection() just before
# they wait for the AI: when the request has not written anything yet, its (read-only) transaction ends and the
# connection goes back to the pool; the next query simply takes one again. A request that has written something
# keeps its transaction (and its connection), so nothing is ever saved half-way.

_WROTE = "cinemor_wrote"


@event.listens_for(SessionLocal, "after_flush")
def _remember_write(session, flush_context) -> None:  # noqa: ANN001
    session.info[_WROTE] = True


@event.listens_for(SessionLocal, "after_transaction_end")
def _forget_write(session, transaction) -> None:  # noqa: ANN001
    if transaction.parent is None:
        session.info.pop(_WROTE, None)


def release_db_connection(db: Session) -> None:
    """End a read-only transaction so its connection returns to the pool (see above). Never commits writes."""
    try:
        if not db.in_transaction():
            return
        if db.info.get(_WROTE) or db.new or db.dirty or db.deleted:
            return
        db.commit()  # nothing to write: only ends the transaction (objects stay loaded: expire_on_commit=False)
    except Exception:  # noqa: BLE001 - releasing early is an optimisation; never fail the request over it
        pass


# ---------------------------------------------------------
# FastAPI Database Dependency
# ---------------------------------------------------------

def get_db() -> Generator[Session, None, None]:
    """
    Provide a database session for a request.

    The session is always closed after the request finishes.
    """

    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
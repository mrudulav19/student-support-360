from fastapi import APIRouter, Depends

from app.auth import get_db
from app.db import Database
from app.schemas import Health

router = APIRouter(tags=["health"])


@router.get("/health", response_model=Health)
def health(db: Database = Depends(get_db)) -> Health:
    return Health(status="ok", database="ok" if db.ping() else "unavailable")

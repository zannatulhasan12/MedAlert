import logging

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.api import admin, auth, me, pharmacies
from app.core.database import engine
from app.core.errors import add_error_handlers
from app.middleware.requests import handle_request

logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(name)s %(message)s")
logging.getLogger("medalert").setLevel(logging.INFO)

app = FastAPI(title="MedAlert API")
app.middleware("http")(handle_request)
add_error_handlers(app)
app.include_router(auth.router)
app.include_router(me.router)
app.include_router(pharmacies.router)
app.include_router(admin.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/health/database")
def database_health() -> dict[str, str]:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except OperationalError as error:
        raise HTTPException(status_code=503, detail="Database not available") from error
    return {"status": "ok"}

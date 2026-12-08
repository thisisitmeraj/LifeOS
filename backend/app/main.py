from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException

from app.api.ai import router as ai_router
from app.api.extraction import router as extraction_router
from app.api.intake import router as intake_router
from app.api.planning import router as planning_router
from app.api.profile import router as profile_router
from app.api.proposals import router as proposals_router
from app.api.system import router as system_router
from app.security import LocalSecurityMiddleware

app = FastAPI(title="LifeOS")
app.include_router(system_router)
app.include_router(profile_router)
app.include_router(intake_router)
app.include_router(extraction_router)
app.include_router(ai_router)
app.include_router(planning_router)
app.include_router(proposals_router)


def error_response(status: int, message: str) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": f"http_{status}", "message": message, "details": None}},
        status_code=status,
    )


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    return error_response(exc.status_code, str(exc.detail))


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError) -> JSONResponse:
    return error_response(422, "Invalid request fields or values.")


@app.exception_handler(SQLAlchemyError)
async def storage_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
    return error_response(503, "The database is unavailable. Check setup and migrations.")


app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Content-Type", "X-LifeOS-Token"],
)

app.add_middleware(LocalSecurityMiddleware)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

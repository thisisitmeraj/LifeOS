from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.security import LocalSecurityMiddleware

app = FastAPI(title="LifeOS")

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

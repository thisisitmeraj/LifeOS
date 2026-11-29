from fastapi import FastAPI

app = FastAPI(title="LifeOS")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

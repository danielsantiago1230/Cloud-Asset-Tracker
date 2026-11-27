from fastapi import FastAPI
from app.api.assets import router as assets_router

app = FastAPI(
    title="Cloud Asset Tracker API",
    version="0.1.0"
)

app.include_router(assets_router)


@app.get("/health")
def health_check():
    return {"status": "healthy"}
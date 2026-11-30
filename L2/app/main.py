import uvicorn
from fastapi import FastAPI
from .brain import app as brain_app
from .brain.config import get_settings

app = FastAPI(title="L2 Service", version="0.2.0")
app.include_router(brain_app.router)


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port)

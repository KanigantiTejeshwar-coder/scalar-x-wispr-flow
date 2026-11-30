import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .brain import app as brain_app
from .brain.config import get_settings

app = FastAPI(title="L2 Service", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(brain_app.router)


if __name__ == "__main__":
    settings = get_settings()
    uvicorn.run("app.main:app", host="0.0.0.0", port=settings.port)

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .routers import auth_router, chat_router, jobs_router, usage_router, ws_router

app = FastAPI(title="Ana", description="AI Hacking / Repo Audit / CTF Orchestration Workspace")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(jobs_router.router)
app.include_router(chat_router.router)
app.include_router(ws_router.router)
app.include_router(usage_router.router)


@app.get("/api/health")
def health():
    return {"status": "ok"}

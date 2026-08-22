from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware 

from app.database.connection import engine
from app.database.models import Base
from app.api import repositories 
from app.api import chat 
from app.api import architecture
from app.api import onboarding   # <-- NEW

@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()

app = FastAPI(
    title="AI GitHub Repository Intelligence Agent",
    description="Backend API for repository indexing, code parsing, and AI chat",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(repositories.router, prefix="/api/repositories", tags=["Repositories"])
app.include_router(chat.router, prefix="/api/agent", tags=["AI Chat Agent"])
app.include_router(architecture.router, prefix="/api/architecture", tags=["Architecture"])
app.include_router(onboarding.router, prefix="/api/onboarding", tags=["Onboarding Guide"])  # <-- NEW

@app.get("/health")
async def health_check():
    return {"status": "online", "message": "FastAPI server is running and database is connected!"}
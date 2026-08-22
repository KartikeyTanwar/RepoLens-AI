import os
from dotenv import load_dotenv
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker

# Load environment variables from the .env file in the root directory
load_dotenv()

# Fetch the database URL, falling back to the local Docker default if not found
DATABASE_URL = os.getenv(
    "DATABASE_URL", 
    "postgresql+asyncpg://admin:password@localhost:5432/repo_agent_db"
)

# Create the asynchronous SQLAlchemy engine
engine = create_async_engine(DATABASE_URL, echo=False)

# Create a session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine, 
    class_=AsyncSession, 
    expire_on_commit=False
)

# FastAPI Dependency: This yields a database session per request and closes it safely
async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
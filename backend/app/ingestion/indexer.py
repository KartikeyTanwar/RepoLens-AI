import os
import uuid
import time
import asyncio
from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams, PointStruct
from langchain_google_genai import GoogleGenerativeAIEmbeddings

load_dotenv()

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
qdrant_client = QdrantClient(url=QDRANT_URL)
COLLECTION_NAME = "repository_code"

embeddings_model = GoogleGenerativeAIEmbeddings(
    model="models/gemini-embedding-001",
    google_api_key=os.getenv("GOOGLE_API_KEY")
)

BATCH_SIZE = 20

# --- Phase 7: configurable concurrency + rate limiting ---
# Free tier Gemini embeddings defaults to ~15 requests/minute. Override via env vars
# if you're on a paid tier with a higher quota, without touching code.
EMBEDDING_RPM = int(os.getenv("GEMINI_EMBEDDING_RPM", "15"))
EMBEDDING_CONCURRENCY = int(os.getenv("GEMINI_EMBEDDING_CONCURRENCY", "5"))


class AsyncRateLimiter:
    """Sliding-window rate limiter: allows at most `max_calls` calls per `period` seconds,
    shared safely across however many concurrent tasks are using it."""

    def __init__(self, max_calls: int, period: float):
        self.max_calls = max_calls
        self.period = period
        self._call_times: list[float] = []
        self._lock = asyncio.Lock()

    async def acquire(self):
        async with self._lock:
            while True:
                now = time.monotonic()
                self._call_times = [t for t in self._call_times if now - t < self.period]

                if len(self._call_times) < self.max_calls:
                    self._call_times.append(now)
                    return

                wait_time = self.period - (now - self._call_times[0])
                await asyncio.sleep(max(wait_time, 0.05))


def setup_qdrant_collection():
    """Ensures the Qdrant collection exists before inserting vectors."""
    if not qdrant_client.collection_exists(COLLECTION_NAME):
        qdrant_client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=3072, distance=Distance.COSINE),
        )


async def _embed_with_retry(texts: list[str], rate_limiter: AsyncRateLimiter, batch_label: str) -> list[list[float]]:
    """Embeds a batch of texts, respecting the shared rate limiter and retrying on rate-limit errors."""
    max_retries = 3

    for attempt in range(max_retries):
        await rate_limiter.acquire()
        try:
            return await asyncio.to_thread(embeddings_model.embed_documents, texts)
        except Exception as e:
            error_msg = str(e)
            is_rate_limit = "429" in error_msg or "Resource Exhausted" in error_msg or "quota" in error_msg.lower()

            if is_rate_limit and attempt < max_retries - 1:
                sleep_time = (attempt + 1) * 10
                print(f"⚠️ {batch_label} hit a rate limit. Backing off for {sleep_time}s before retrying...")
                await asyncio.sleep(sleep_time)
                continue

            if is_rate_limit:
                raise Exception(f"{batch_label} failed after {max_retries} retries due to rate limiting.")
            raise


def _upsert_batch(batch: list[dict], vectors: list[list[float]]):
    """Synchronous Qdrant upsert, run inside a thread so it doesn't block the event loop."""
    points = [
        PointStruct(
            id=str(uuid.uuid4()),
            vector=vectors[j],
            payload=chunk["metadata"],
        )
        for j, chunk in enumerate(batch)
    ]

    try:
        qdrant_client.upsert(collection_name=COLLECTION_NAME, points=points)
    except Exception as qdrant_error:
        print(f"\n❌ QDRANT UPSERT ERROR: {qdrant_error}")
        if hasattr(qdrant_error, "content"):
            hidden_msg = (
                qdrant_error.content.decode("utf-8")
                if isinstance(qdrant_error.content, bytes)
                else qdrant_error.content
            )
            print(f"Hidden Qdrant Details: {hidden_msg}")
        elif hasattr(qdrant_error, "response"):
            print(f"Hidden Qdrant Details: {qdrant_error.response.text}")
        raise Exception(f"Qdrant rejected the data: {qdrant_error}")


async def _process_batch(batch: list[dict], batch_label: str, rate_limiter: AsyncRateLimiter, semaphore: asyncio.Semaphore):
    """Embeds one batch and upserts it into Qdrant, bounded by the concurrency semaphore."""
    async with semaphore:
        texts = [chunk["text"] for chunk in batch]
        print(f"🧠 AI is embedding {batch_label}...")

        vectors = await _embed_with_retry(texts, rate_limiter, batch_label)
        await asyncio.to_thread(_upsert_batch, batch, vectors)

        print(f"✅ {batch_label} indexed ({len(batch)} chunks).")


async def index_chunks(prepared_chunks: list[dict]):
    """Generates embeddings and inserts them into Qdrant using concurrent, rate-limited batches.

    Instead of processing batches strictly one at a time with a fixed sleep, this dispatches
    up to EMBEDDING_CONCURRENCY batches at once, while a shared sliding-window rate limiter
    ensures the total call rate never exceeds EMBEDDING_RPM regardless of concurrency.
    """
    if not prepared_chunks:
        return

    await asyncio.to_thread(setup_qdrant_collection)

    batches = [prepared_chunks[i:i + BATCH_SIZE] for i in range(0, len(prepared_chunks), BATCH_SIZE)]
    total_batches = len(batches)

    rate_limiter = AsyncRateLimiter(max_calls=EMBEDDING_RPM, period=60.0)
    semaphore = asyncio.Semaphore(EMBEDDING_CONCURRENCY)

    tasks = [
        _process_batch(batch, f"batch {i + 1}/{total_batches}", rate_limiter, semaphore)
        for i, batch in enumerate(batches)
    ]

    await asyncio.gather(*tasks)
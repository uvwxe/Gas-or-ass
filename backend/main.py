from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import aiosqlite
from database import init_db
from analyzers.router import router

@asynccontextmanager
async def lifespan(app: FastAPI):
    db = await aiosqlite.connect("gasorass.db")
    await init_db(db)
    app.state.db = db
    yield
    await db.close()

app = FastAPI(
    title="Gas or Ass API",
    description="Crypto token scam checker — thermal risk rating for Solana and Ethereum tokens",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

@app.get("/")
async def root():
    return {"name": "Gas or Ass API", "version": "1.0.0", "status": "running"}

@app.get("/stats")
async def stats():
    db = app.state.db
    cursor = await db.execute("SELECT COUNT(*) FROM checks")
    total = (await cursor.fetchone())[0]
    return {"total_checks": total}

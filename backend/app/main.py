"""FastAPI 应用入口。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import agent, auth, business, documents, report, tenants, vouchers
from .database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(title="云账 Cloud Accounting", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(tenants.router)
app.include_router(vouchers.router)
app.include_router(documents.router)
app.include_router(business.router)
app.include_router(report.router)
app.include_router(agent.router)


@app.get("/health")
async def health():
    return {"status": "ok", "app": "云账"}

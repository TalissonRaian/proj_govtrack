"""Aplicação FastAPI do Govtrack.

Rodar (a partir da pasta backend):
    uvicorn app.main:app --reload
Documentação interativa: http://localhost:8000/docs
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .db import pool
from .rotas import router


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(
    title="Govtrack API",
    description="Licitações e contratos públicos de Rondônia, com dados do PNCP.",
    version="0.1.0",
    lifespan=ciclo_de_vida,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # frontend Vite em desenvolvimento
    allow_methods=["GET"],
    allow_headers=["*"],
)

app.include_router(router)

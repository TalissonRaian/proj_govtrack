"""Aplicação FastAPI do Govtrack.

Rodar (a partir da pasta backend):
    uvicorn app.main:app --reload
Documentação interativa: http://localhost:8000/docs

Em produção, a mesma aplicação também serve o painel (build do frontend), definido por
FRONTEND_DIST, ou frontend/dist se existir.
"""
import logging
import mimetypes
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .db import diagnosticar_conexao, pool
from .contratos import router as router_contratos
from .rotas import router

mimetypes.add_type("image/webp", ".webp")  # nem todo sistema registra o tipo .webp

# Mostra no log do servidor os avisos do app e do pool de conexões (ex.: falhas ao conectar)
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
logging.getLogger("psycopg.pool").setLevel(logging.WARNING)


@asynccontextmanager
async def ciclo_de_vida(_: FastAPI):
    diagnosticar_conexao()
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
app.include_router(router_contratos)

# Painel (arquivos estáticos do build do React). Montado por último para não encobrir /api e /docs.
_dist = Path(os.environ.get("FRONTEND_DIST", Path(__file__).resolve().parents[2] / "frontend" / "dist"))
if (_dist / "index.html").exists():
    app.mount("/", StaticFiles(directory=_dist, html=True), name="painel")

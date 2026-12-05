"""API principal (FastAPI) - Sistema de préstamos de objetos entre estudiantes.
Documentación interactiva en /docs (Swagger) y /redoc."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.core.config import config
from app.db.session import motor
from app.routers import auth, dashboard, flujo, recursos, reportes

app = FastAPI(title="API Préstamos de Objetos entre Estudiantes",
              description="Parcial I - BD principal PostgreSQL + FastAPI + JWT. Borrado lógico con campo 'estado'.",
              version="1.0.0")

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS.split(","),
                   allow_methods=["*"], allow_headers=["*"],
                   expose_headers=["Content-Disposition", "X-Reporte-Filas", "X-Reporte-Tiempo-ms"])

app.include_router(auth.router, prefix="/api")
app.include_router(flujo.router, prefix="/api")
app.include_router(reportes.router, prefix="/api")
app.include_router(dashboard.router, prefix="/api")
for r in recursos.routers:
    app.include_router(r, prefix="/api")


@app.get("/", tags=["Salud"])
def inicio():
    return {"mensaje": "API de préstamos de objetos entre estudiantes", "docs": "/docs"}


@app.get("/salud", tags=["Salud"])
def salud():
    with motor.connect() as c:
        c.execute(text("SELECT 1"))
    return {"estado": "ok", "base_de_datos": "conectada"}

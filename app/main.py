"""Ponto de entrada da aplicação FastAPI."""



from fastapi import FastAPI

from app.auth import router as auth_router
from app.routers.financeiro import router as financeiro_router


app = FastAPI(
    title="FinanScope API",
    description=(
        "Importe lançamentos financeiros fictícios por CSV, consulte-os e gere "
        "relatórios mensais e por categoria."
    ),
    version="2.0.0",
)

app.include_router(financeiro_router)


@app.get("/health", tags=["Saúde"])
def health() -> dict[str, str]:
    return {"status": "ok"}

app.include_router(auth_router)

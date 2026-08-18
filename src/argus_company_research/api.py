import os
from typing import Dict, Any, List
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from genesis_core import ResultContract
from .client import search_company, lookup_siren, search_company_async, search_candidates_fast_async
from .cache import ARGUS_CACHE, SIRENE_BREAKER, GLEIF_BREAKER

app = FastAPI(
    title="Argus Company Research API",
    description="Moteur d'Intelligence Entreprises (OSINT) — Version Enterprise résiliente avec Cache LRU et Circuit Breaker",
    version="2.0.0"
)

TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "templates", "index.html")

@app.get("/", response_class=HTMLResponse)
async def index():
    if os.path.exists(TEMPLATE_PATH):
        with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Argus API - Interface non trouvee</h1>"

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "engine": "Argus",
        "version": "2.0.0",
        "cache": ARGUS_CACHE.stats(),
        "circuit_breakers": {
            "sirene": SIRENE_BREAKER.status(),
            "gleif": GLEIF_BREAKER.status()
        }
    }

@app.get("/api/v1/search", response_model=ResultContract)
async def search(q: str = Query(..., description="Nom entreprise ou numero SIREN")):
    return await search_company_async(q)

@app.get("/api/v1/candidates", response_model=List[Dict[str, Any]])
async def candidates(q: str = Query(..., description="Recherche floue rapide de candidats")):
    return await search_candidates_fast_async(q)

@app.get("/api/v1/company/{siren}", response_model=ResultContract)
async def get_company(siren: str):
    return await search_company_async(siren)

@app.get("/api/v1/cache/stats")
async def cache_stats():
    return {
        "cache": ARGUS_CACHE.stats(),
        "circuit_breakers": {
            "sirene": SIRENE_BREAKER.status(),
            "gleif": GLEIF_BREAKER.status()
        }
    }

@app.post("/api/v1/cache/clear")
@app.get("/api/v1/cache/clear")
async def cache_clear():
    cleared = ARGUS_CACHE.clear()
    return {"status": "ok", "cleared_entries": cleared}

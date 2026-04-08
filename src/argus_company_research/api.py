"""
FastAPI REST server for Argus Company Research Engine.
"""

from fastapi import FastAPI, Query
from genesis_core import ResultContract
from .client import search_company, lookup_siren

app = FastAPI(
    title="Argus Company Research API",
    description="Autonomous Company Research OSINT Engine",
    version="1.0.0"
)

@app.get("/health")
def health():
    return {"status": "ok", "engine": "Argus", "version": "1.0.0"}

@app.get("/api/v1/search", response_model=ResultContract)
def search(q: str = Query(..., description="Company name or SIREN number")):
    return search_company(q)

@app.get("/api/v1/company/{siren}", response_model=ResultContract)
def get_company(siren: str):
    return lookup_siren(siren)



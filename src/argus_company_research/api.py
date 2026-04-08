import os
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse
from genesis_core import ResultContract
from .client import search_company, lookup_siren

app = FastAPI(
    title="Argus Company Research API",
    description="Moteur d'Intelligence Entreprises (OSINT)",
    version="1.0.0"
)

# chemin vers la page html de l'interface
TEMPLATE_PATH = os.path.join(os.path.dirname(__file__), "templates", "index.html")

@app.get("/", response_class=HTMLResponse)
def index():
    # sert directement la page web d'interface
    if os.path.exists(TEMPLATE_PATH):
        with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "<h1>Argus API - Interface non trouvee</h1>"

@app.get("/health")
def health():
    return {"status": "ok", "engine": "Argus", "version": "1.0.0"}

@app.get("/api/v1/search", response_model=ResultContract)
def search(q: str = Query(..., description="Nom entreprise ou numero SIREN")):
    return search_company(q)

@app.get("/api/v1/company/{siren}", response_model=ResultContract)
def get_company(siren: str):
    return lookup_siren(siren)



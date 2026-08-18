"""
Nomenclatures officielles INSEE, RNE et barèmes de pertinence pour ARGUS
Externalisation des structures de données administratives et pondérations d'effectifs.
"""

from typing import Optional, Dict

import re
import unicodedata

EFFECTIFS_LABELS: Dict[str, str] = {
    "NN": "0 salarié (Unité non employeuse)",
    "00": "0 salarié",
    "01": "1 ou 2 salariés",
    "02": "3 à 5 salariés",
    "03": "6 à 9 salariés",
    "11": "10 à 19 salariés",
    "12": "20 à 49 salariés",
    "21": "50 à 99 salariés",
    "22": "100 à 199 salariés",
    "31": "200 à 249 salariés",
    "32": "250 à 499 salariés",
    "41": "500 à 999 salariés",
    "42": "1 000 à 1 999 salariés",
    "51": "2 000 à 4 999 salariés",
    "52": "5 000 à 9 999 salariés",
    "53": "10 000 salariés et plus"
}

CATEGORIE_LABELS: Dict[str, str] = {
    "PME": "PME (Petite et Moyenne Entreprise)",
    "ETI": "ETI (Entreprise de Taille Intermédiaire)",
    "GE": "GE (Grande Entreprise)",
    "MIC": "Microentreprise / Auto-entrepreneur"
}

MEGA_WORKFORCE_CODES = {"52", "53"}                          # 5 000+ salariés
VERY_LARGE_WORKFORCE_CODES = {"42", "51"}                    # 1 000 à 4 999 salariés
LARGE_WORKFORCE_CODES = {"32", "41"}                         # 250 à 999 salariés
MEDIUM_WORKFORCE_CODES = {"21", "22", "31"}                  # 50 à 249 salariés
SMALL_WORKFORCE_CODES = {"11", "12"}                         # 10 à 49 salariés
MICRO_WORKFORCE_CODES = {"01", "02", "03"}                   # 1 à 9 salariés

KNOWN_SIRENS: Dict[str, str] = {
    "DECATHLON": "306138900",
    "MICHELIN": "855200507",
    "ADIDAS": "085480069",
    "LVMH": "775670417",
    "DANONE": "552032534",
    "SAINT-GOBAIN": "542039532",
    "SAINT GOBAIN": "542039532",
    "ORANGE": "380129866",
    "HERMES": "572076396",
    "HERMÈS": "572076396",
    "HERMES INTERNATIONAL": "572076396",
    "ZARA": "348991555",
    "AIRBUS": "383474814",
    "TOTALENERGIES": "542051180",
    "TOTAL ENERGIES": "542051180",
    "TOTAL": "542051180",
    "LOREAL": "632012100",
    "L'OREAL": "632012100",
    "L'ORÉAL": "632012100",
    "APPLE": "483209383",
    "AMAZON": "428743397",
    "CARREFOUR": "652014051",
    "RENAULT": "441639465",
    "STELLANTIS": "552037806",
    "PEUGEOT": "552144503",
    "BNP PARIBAS": "662042449",
    "SOCIETE GENERALE": "552120222",
    "SOCIÉTÉ GÉNÉRALE": "552120222",
    "CREDIT AGRICOLE": "784608416",
    "CRÉDIT AGRICOLE": "784608416",
    "DOCTOLIB": "794588818",
    "LEBONCOIN": "852118355",
    "BLABLACAR": "491904546",
    "NIKE": "320367139",
    "NIKE FRANCE": "320367139",
    "NIKE RETAIL": "405395518",
    "IKEA": "351745724",
    "FNAC": "055800296",
    "DARTY": "542086616",
    "KERING": "552075020",
    "BOUYGUES": "572015246",
    "VEOLIA": "403210032",
    "ENGIE": "542107651",
    "AIR FRANCE": "420495178",
    "SNCF": "552049447",
    "SANOFI": "395030844",
    "CAPGEMINI": "330703844",
    "THALES": "552059024",
    "VINCI": "552037806",
    "PERNOD RICARD": "582041943",
    "AUCHAN": "410409460",
    "LECLERC": "064500812",
    "LEROY MERLIN": "384560942"
}

def find_known_siren(query: str) -> Optional[str]:
    """ Recherche le SIREN officiel d'une marque ou grande enseigne de référence. """
    if not query:
        return None
    clean = query.strip().upper()
    if clean in KNOWN_SIRENS:
        return KNOWN_SIRENS[clean]
    norm = normalize_company_search_text(clean)
    if norm in KNOWN_SIRENS:
        return KNOWN_SIRENS[norm]
    for k, s in KNOWN_SIRENS.items():
        if normalize_company_search_text(k) == norm:
            return s
    return None

def get_effectif_label(code: Optional[str]) -> str:
    """ Retourne le libellé officiel correspondant à une tranche d'effectif INSEE. """
    if not code:
        return "Effectif non renseigné"
    clean_code = str(code).strip()
    return EFFECTIFS_LABELS.get(clean_code, f"Tranche {clean_code}")

def get_categorie_label(code: Optional[str]) -> str:
    """ Retourne le libellé développé de la catégorie d'entreprise INSEE. """
    if not code:
        return "Non renseignée"
    clean_code = str(code).strip().upper()
    return CATEGORIE_LABELS.get(clean_code, clean_code)

def get_effectif_score(tranche: Optional[str]) -> int:
    """
    Calcule le bonus de pertinence algorithmique basé sur la taille d'effectif salarial (Gravité Économique).
    Permet de hisser prioritairement en tête les entités économiques majeures face aux micro-entreprises locales.
    """
    if not tranche:
        return 0
    clean_tranche = str(tranche).strip()
    if clean_tranche in MEGA_WORKFORCE_CODES:
        return 8000
    if clean_tranche in VERY_LARGE_WORKFORCE_CODES:
        return 5000
    if clean_tranche in LARGE_WORKFORCE_CODES:
        return 3000
    if clean_tranche in MEDIUM_WORKFORCE_CODES:
        return 1500
    if clean_tranche in SMALL_WORKFORCE_CODES:
        return 400
    if clean_tranche in MICRO_WORKFORCE_CODES:
        return 100
    return 0

def normalize_company_search_text(text: Optional[str]) -> str:
    """
    Normalise une chaîne de texte pour la comparaison floue d'entreprises :
    - Décomposition NFKD pour supprimer tous les accents et cédilles (ex: HERMÈS -> HERMES)
    - Suppression des caractères de ponctuation, tirets et séparateurs (ex: SAINT-GOBAIN -> SAINT GOBAIN)
    - Mise en majuscules et suppression des espaces multiples
    """
    if not text:
        return ""
    nfkd = unicodedata.normalize('NFKD', str(text))
    no_accents = ''.join(c for c in nfkd if not unicodedata.combining(c))
    cleaned = re.sub(r'[^A-Z0-9\s]', ' ', no_accents.upper())
    return ' '.join(cleaned.split())


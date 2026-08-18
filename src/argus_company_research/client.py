# client asynchrone pour chercher des infos réelles et l'historique chronologique complet sur les entreprises (Sirene gouv et GLEIF)
# Moteur de résolution floue d'identité et de ranking de pertinence avec extraction officielle nombre_etablissements (INSEE)
# Remédiation de grade Enterprise : Cache LRU, Circuit Breaker, Nomenclatures externalisées, Zéro Fake TVA, Confiance dynamique

import asyncio
import json
import unicodedata
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timezone
import urllib.parse
import re
import httpx
import difflib
from genesis_core import ResultContract, Evidence, EpistemicStatus, inpi_client
from .models import CompanyProfile
from .nomenclatures import (
    EFFECTIFS_LABELS,
    CATEGORIE_LABELS,
    KNOWN_SIRENS,
    find_known_siren,
    get_effectif_label,
    get_categorie_label,
    get_effectif_score,
    normalize_company_search_text
)
from .cache import ARGUS_CACHE, SIRENE_BREAKER, GLEIF_BREAKER

SIRENE_API_URL = "https://recherche-entreprises.api.gouv.fr/search"
GLEIF_API_URL = "https://api.gleif.org/api/v1/lei-records"


def compute_epistemic_confidence(date_insee_str: Optional[str], date_rne_str: Optional[str] = None) -> Tuple[float, Dict[str, Any]]:
    """
    Évalue la fraîcheur épistémique selon la date d'actualisation officielle (INSEE / RNE).
    - <= 180 jours (6 mois) : 1.0 (Fraîcheur certifiée)
    - 181 à 365 jours (1 an) : 0.90 (Donnée récente)
    - > 365 jours (> 1 an) : 0.80 (Donnée historique nécessitant actualisation)
    - Date inconnue : 0.85 (Fraîcheur indéterminée)
    """
    ref_date_str = date_insee_str or date_rne_str
    if not ref_date_str:
        return 0.85, {
            "status": "date_non_renseignee",
            "days_stale": None,
            "advice": "Vérification de fraîcheur recommandée",
            "epistemic_confidence": 0.85
        }

    try:
        clean_date = ref_date_str.split("T")[0].strip()
        parsed_dt = datetime.strptime(clean_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
        now = datetime.now(timezone.utc)
        delta_days = (now - parsed_dt).days

        if delta_days <= 180:
            return 1.0, {
                "status": "certifie_recent",
                "days_stale": delta_days,
                "reference_date": clean_date,
                "advice": "Donnée administrative ultra-récente certifiée",
                "epistemic_confidence": 1.0
            }
        elif delta_days <= 365:
            return 0.90, {
                "status": "recent",
                "days_stale": delta_days,
                "reference_date": clean_date,
                "advice": "Donnée âgée de plus de 6 mois, actualisation périodique",
                "epistemic_confidence": 0.90
            }
        else:
            return 0.80, {
                "status": "ancien",
                "days_stale": delta_days,
                "reference_date": clean_date,
                "advice": "Donnée de plus d'un an, ré-indexation conseillée",
                "epistemic_confidence": 0.80
            }
    except Exception:
        return 0.85, {
            "status": "date_non_parsable",
            "days_stale": None,
            "advice": "Format de date non standard",
            "epistemic_confidence": 0.85
        }


def rank_candidates(results: List[Dict[str, Any]], query: str, target_siren: Optional[str]) -> List[Dict[str, Any]]:
    """
    Algorithme de Ranking de Pertinence Avancé (Gravité Économique & Pertinence Sémantique) :
    - Normalisation phonétique et dé-accentuation stricte (NFKD, ponctuation insensible)
    - Bonus majeur de marque identifiée / target_siren (+15000)
    - Bonus d'équivalence exacte de nom (+2500)
    - Bonus filiale/succursale France (+2500) quand requête marque sans 'France'
    - Gravité économique massive selon effectifs (jusqu'à +8000 pour 5000+ salariés)
    - Bonus multi-établissements (jusqu'à +2500 pour les réseaux d'enseignes d'envergure)
    - Pénalité pour entreprises fermées / radiées (-5000)
    - Détection de disjonction lexicale (-1000)
    - Flag is_major_entity pour désambiguïsation visuelle sans biais d'index
    """
    scored = []
    clean_q = query.strip().upper()
    norm_q = normalize_company_search_text(query)
    STOP_WORDS = {"FRANCE", "GROUPE", "GROUP", "SA", "SAS", "SARL", "EURL", "SNC", "SCI", "INC", "LTD", "DE", "DU", "ET", "LE", "LA", "LES", "D", "L"}
    sig_words = {w for w in norm_q.split() if w not in STOP_WORDS and len(w) >= 2}
    words_q = set(norm_q.split()) if norm_q else set()
    q_has_france = "FRANCE" in norm_q.split() if norm_q else False

    for item in results:
        score = 100
        item_siren = item.get("siren")
        nom_complet = (item.get("nom_complet") or "").upper()
        nom_raison = (item.get("nom_raison_sociale") or "").upper()
        norm_nom = normalize_company_search_text(nom_complet)
        norm_raison = normalize_company_search_text(nom_raison)
        words_nom = set(norm_nom.split()) if norm_nom else set()
        words_raison = set(norm_raison.split()) if norm_raison else set()
        etat_admin = item.get("etat_administratif", "A")

        # 1. Target SIREN prioritaire absolue (marque répertoriée ou saisie directe)
        if target_siren and item_siren == target_siren:
            score += 15000

        # 2. Statut administratif & effectifs
        if etat_admin == "A":
            score += 2000
            # Gravité Économique : Barème d'effectifs pour entités en activité
            tranche = str(item.get("tranche_effectif_salarie") or "")
            score += get_effectif_score(tranche)
        else:
            score -= 5000  # Entités fermées/radiées reléguées en fin de classement

        # 3. Correspondance sémantique du nom
        if norm_q and (norm_q == norm_nom or norm_q == norm_raison):
            score += 2500
        elif norm_q and (norm_nom.startswith(norm_q + " ") or norm_raison.startswith(norm_q + " ")):
            score += 2000
        elif norm_q and (norm_q in norm_nom or norm_q in norm_raison):
            score += 800
        elif clean_q in nom_complet or clean_q in nom_raison:
            score += 500

        # Bonus filiale française (ex: "ZARA FRANCE", "ADIDAS FRANCE") pour une recherche sans "FRANCE"
        if not q_has_france and norm_q and (f"{norm_q} FRANCE" in norm_nom or f"{norm_q} FRANCE" in norm_raison):
            score += 2500

        # Pénalité si aucun mot de la requête n'apparaît dans le nom de l'entreprise
        if words_q and not (words_q & words_nom) and not (words_q & words_raison):
            score -= 1000

        similarity = difflib.SequenceMatcher(None, norm_q or clean_q, norm_nom or nom_complet).ratio()
        score += int(similarity * 400)

        # 4. Réseau d'implantations (nombre d'établissements)
        etab_count = item.get("nombre_etablissements") or len(item.get("matching_etablissements") or item.get("etablissements") or [])
        if etab_count >= 100:
            score += 2500
        elif etab_count >= 20:
            score += 1500
        elif etab_count >= 10:
            score += 800
        elif etab_count >= 3:
            score += 300
        else:
            score += min(etab_count * 20, 200)

        # 5. Qualification de l'entité majeure (anti-faux label "Maison Mère")
        is_major = False
        tranche_str = str(item.get("tranche_effectif_salarie") or "")
        if target_siren and item_siren == target_siren:
            is_major = True
        elif tranche_str in ("21", "22", "31", "32", "41", "42", "51", "52", "53"):
            is_major = True
        elif etab_count >= 10:
            is_major = True
        item["is_major_entity"] = is_major

        scored.append((score, item))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [x[1] for x in scored]


async def fetch_sirene_multipass_async(client: httpx.AsyncClient, query: str, target_siren: Optional[str]) -> List[Dict[str, Any]]:
    """
    Exécute des requêtes multi-passes en parallèle sur l'API Sirene pour garantir
    l'inclusion des grandes entités nationales (ex: 'Zara' + 'Zara France' + target_siren)
    tout en filtrant rigoureusement les faux positifs issus de l'expansion géographique.
    """
    clean_q = query.strip()
    norm_q = normalize_company_search_text(clean_q)
    STOP_WORDS = {"FRANCE", "GROUPE", "GROUP", "SA", "SAS", "SARL", "EURL", "SNC", "SCI", "INC", "LTD", "DE", "DU", "ET", "LE", "LA", "LES", "D", "L"}
    sig_words = {w for w in norm_q.split() if w not in STOP_WORDS and len(w) >= 2}

    primary_queries = []
    if target_siren:
        primary_queries.append(target_siren)
    primary_queries.append(clean_q)

    expansion_query = None
    if not re.search(r'\b\d{9}\b', clean_q.replace(" ", "")) and "FRANCE" not in norm_q.split() and len(clean_q) >= 3:
        expansion_query = f"{clean_q} France"

    async def _fetch_single(q_str: str) -> List[Dict[str, Any]]:
        url = f"{SIRENE_API_URL}?q={urllib.parse.quote(q_str)}&per_page=20"
        for retry_idx in range(2):
            try:
                resp = await client.get(url)
                if resp.status_code == 200:
                    SIRENE_BREAKER.record_success()
                    return resp.json().get("results", [])
                if resp.status_code == 429:
                    await asyncio.sleep(0.4 * (retry_idx + 1))
                elif resp.status_code in (500, 502, 503, 504):
                    SIRENE_BREAKER.record_failure()
            except Exception:
                if retry_idx == 1:
                    SIRENE_BREAKER.record_failure()
                    break
                await asyncio.sleep(0.2)
        return []

    tasks = [_fetch_single(q) for q in primary_queries]
    if expansion_query:
        tasks.append(_fetch_single(expansion_query))

    results_lists = await asyncio.gather(*tasks, return_exceptions=True)

    merged_results: List[Dict[str, Any]] = []
    seen_sirens = set()
    num_primaries = len(primary_queries)

    for idx, res in enumerate(results_lists):
        if isinstance(res, list):
            is_expansion = (idx >= num_primaries)
            for item in res:
                s = item.get("siren")
                if not s or s in seen_sirens:
                    continue

                # Filtrage lexical strict sur l'expansion : évite d'importer 'France Travail' ou 'Commune de Nice'
                if is_expansion and sig_words:
                    nom_c = (item.get("nom_complet") or "").upper()
                    nom_r = (item.get("nom_raison_sociale") or "").upper()
                    norm_nom = normalize_company_search_text(nom_c)
                    norm_raison = normalize_company_search_text(nom_r)
                    if not any(w in norm_nom or w in norm_raison for w in sig_words):
                        continue

                seen_sirens.add(s)
                merged_results.append(item)

    return merged_results


async def search_candidates_fast_async(query: str) -> List[Dict[str, Any]]:
    """ Recherche Ultra-Rapide (< 200ms) pour alimenter la Modal de Désambiguïsation avec Multi-Pass, Cache et Circuit Breaker """
    clean_query = query.strip()
    cache_key = f"fast_candidates:{clean_query.upper()}"
    cached_res = ARGUS_CACHE.get(cache_key)
    if cached_res is not None:
        return cached_res

    if not SIRENE_BREAKER.can_execute():
        print(f"Warning: SIRENE_BREAKER OPEN, bypass live search for fast candidates ({clean_query})")
        return []

    target_siren = None
    siren_match = re.search(r'\b\d{9}\b', clean_query.replace(" ", ""))
    if siren_match:
        target_siren = siren_match.group(0)
    else:
        target_siren = find_known_siren(clean_query)

    try:
        async with httpx.AsyncClient(verify=True, timeout=8.0) as client:
            raw_results = await fetch_sirene_multipass_async(client, clean_query, target_siren)
            if raw_results:
                ranked = rank_candidates(raw_results, clean_query, target_siren)
                matching_candidates = []
                seen_sirens = set()

                for cand in ranked:
                    cand_siren = cand.get("siren")
                    if not cand_siren or cand_siren in seen_sirens:
                        continue
                    seen_sirens.add(cand_siren)

                    cand_siege = cand.get("siege", {})
                    etab_list = cand.get("matching_etablissements") or cand.get("etablissements") or []

                    nb_etab_total = cand.get("nombre_etablissements") or max(1, len(etab_list))
                    nb_etab_ouverts = cand.get("nombre_etablissements_ouverts")

                    tranche_code = str(cand.get("tranche_effectif_salarie") or "")
                    effectif_txt = get_effectif_label(tranche_code)

                    matching_candidates.append({
                        "siren": cand_siren,
                        "name": cand.get("nom_complet"),
                        "siret_siege": cand_siege.get("siret") or cand.get("siret_siege"),
                        "code_postal": cand_siege.get("code_postal"),
                        "commune": cand_siege.get("commune"),
                        "code_naf": cand.get("activite_principale"),
                        "forme_juridique": cand.get("nature_juridique"),
                        "tranche_effectifs": tranche_code,
                        "effectifs_label": effectif_txt,
                        "total_etablissements": nb_etab_total,
                        "etablissements_ouverts": nb_etab_ouverts,
                        "etat_administratif": cand.get("etat_administratif", "A"),
                        "is_major_entity": cand.get("is_major_entity", False)
                    })
                ARGUS_CACHE.set(cache_key, matching_candidates, ttl=3600)
                return matching_candidates
    except Exception as exc:
        SIRENE_BREAKER.record_failure()
        print(f"Information: search_candidates_fast_async ({clean_query}): {exc}")
    return []


async def search_company_async(query: str) -> ResultContract:
    """ Recherche Asynchrone d'Entreprise avec Fiche Légale & État Civil Réseau 360° """
    now_iso = datetime.now(timezone.utc).isoformat()
    clean_query = query.strip()

    target_siren = None
    siren_match = re.search(r'\b\d{9}\b', clean_query.replace(" ", ""))
    if siren_match:
        target_siren = siren_match.group(0)
    else:
        target_siren = find_known_siren(clean_query)

    # 1. Vérification du Cache In-Memory avec clé SIREN normalisée
    if target_siren:
        cache_key = f"company_profile:SIREN_{target_siren}"
    else:
        norm_q = normalize_company_search_text(clean_query)
        cache_key = f"company_profile:TEXT_{norm_q or clean_query.upper()}"

    cached_contract = ARGUS_CACHE.get(cache_key)
    if cached_contract is not None:
        return cached_contract

    contract = ResultContract(engine_version="2.0.0_enterprise", observed_at=now_iso)

    # 2. Vérification du Circuit Breaker SIRENE
    if not SIRENE_BREAKER.can_execute():
        contract.result = {
            "name": query,
            "siren": target_siren,
            "found": False,
            "circuit_breaker": "OPEN",
            "error": "Service officiel recherche-entreprises.api.gouv.fr temporairement saturé ou indisponible"
        }
        contract.confidence = 0.0
        return contract

    try:
        async with httpx.AsyncClient(verify=True, timeout=12.0) as client:
            raw_results = await fetch_sirene_multipass_async(client, clean_query, target_siren)
            if raw_results:
                ranked_results = rank_candidates(raw_results, clean_query, target_siren)
                item = ranked_results[0]

                matching_candidates = await search_candidates_fast_async(query)

                siren = item.get("siren") or target_siren
                name = item.get("nom_complet") or clean_query
                address = item.get("adresse_complet")
                
                # Interrogation ciblée GLEIF avec Circuit Breaker
                lei_code = None
                if GLEIF_BREAKER.can_execute():
                    try:
                        encoded_legal_name = urllib.parse.quote(name)
                        gleif_resp = await client.get(f"{GLEIF_API_URL}?filter[entity.legalName]={encoded_legal_name}&page[size]=1", timeout=5.0)
                        if gleif_resp.status_code == 200:
                            GLEIF_BREAKER.record_success()
                            gleif_records = gleif_resp.json().get("data", [])
                            if gleif_records:
                                lei_code = gleif_records[0].get("id")
                        elif gleif_resp.status_code in (429, 500, 502, 503, 504):
                            GLEIF_BREAKER.record_failure()
                    except Exception as gleif_err:
                        GLEIF_BREAKER.record_failure()
                        print(f"Information: GLEIF lookup non bloquant ({name}): {gleif_err}")
                
                siege = item.get("siege", {})
                if not address and siege:
                    address = siege.get("adresse")
                siret_siege = siege.get("siret") or item.get("siret_siege")
                
                code_naf = item.get("activite_principale")
                section_activite = item.get("section_activite_principale")
                forme_juridique = item.get("nature_juridique")
                tranche_eff = item.get("tranche_effectif_salarie")
                
                cat_code = item.get("categorie_entreprise")
                categorie_txt = get_categorie_label(cat_code)

                # REMÉDIATION FAILLE 1 (CONFORMITÉ LÉGALE - ZÉRO FAKE DATA)
                # Aucune clé de TVA n'est inventée via modulo 97.
                # Uniquement la donnée officielle déclarée dans le registre SIRENE.
                tva_raw = item.get("tva")
                tva_intracomm = tva_raw[0] if (tva_raw and isinstance(tva_raw, list) and len(tva_raw) > 0) else None

                date_creat = item.get("date_creation")
                statut_admin = item.get("etat_administratif", "A")
                statut_lisible = "actif" if statut_admin == "A" else "fermé/inactif"
                
                date_insee = item.get("date_mise_a_jour_insee") or item.get("date_mise_a_jour")
                date_rne = item.get("date_mise_a_jour_rne")

                # REMÉDIATION FAILLE 4 (BIAIS ÉPISTÉMIQUE & DÉGRADATION TEMPORELLE)
                freshness_confidence, freshness_meta = compute_epistemic_confidence(date_insee, date_rne)

                age_in_years = None
                creation_year = None
                if date_creat:
                    try:
                        clean_d = date_creat[:10].strip()
                        creation_year = int(clean_d.split("-")[0])
                        born_date = datetime.strptime(clean_d, "%Y-%m-%d").date()
                        today_date = datetime.now(timezone.utc).date()
                        age_in_years = today_date.year - born_date.year - ((today_date.month, today_date.day) < (born_date.month, born_date.day))
                    except Exception:
                        if creation_year:
                            age_in_years = datetime.now(timezone.utc).year - creation_year
                
                dirigeants_raw = item.get("dirigeants", [])
                dirigeants_cleansed = []
                for d in dirigeants_raw:
                    dirigeants_cleansed.append({
                        "nom": d.get("nom"),
                        "prenoms": d.get("prenoms"),
                        "qualite": d.get("qualite"),
                        "annee_de_naissance": d.get("annee_de_naissance"),
                        "type_dirigeant": d.get("type_dirigeant", "personne physique")
                    })
                    
                etablissements_raw = item.get("matching_etablissements") or item.get("etablissements") or []
                etablissements_cleansed = []
                yearly_etabs: Dict[str, List[dict]] = {}
                
                for e in etablissements_raw:
                    siret_val = e.get("siret")
                    adresse_val = e.get("adresse")
                    commune_val = e.get("commune")
                    cp_val = e.get("code_postal")
                    est_siege_val = e.get("est_siege", False)
                    etat_val = e.get("etat_administratif", "A")
                    date_creat_etab = e.get("date_creation") or date_creat
                    
                    etab_dict = {
                        "siret": siret_val,
                        "adresse": adresse_val,
                        "commune": commune_val,
                        "code_postal": cp_val,
                        "est_siege": est_siege_val,
                        "etat": etat_val,
                        "date_creation": date_creat_etab
                    }
                    etablissements_cleansed.append(etab_dict)
                    
                    y_key = str(date_creat_etab.split("-")[0]) if date_creat_etab else "Immatriculation"
                    if y_key not in yearly_etabs:
                        yearly_etabs[y_key] = []
                        yearly_etabs[y_key].append(etab_dict)
                    else:
                        yearly_etabs[y_key].append(etab_dict)
                    
                finances = item.get("finances")
                complements = item.get("complements") or {}
                idcc_list = complements.get("liste_idcc") or []

                milestones = []
                if date_creat:
                    milestones.append({
                        "year": creation_year,
                        "date": date_creat,
                        "event": "Immatriculation d'origine et création officielle de l'entreprise",
                        "details": f"SIREN {siren} enregistré auprès du Greffe"
                    })

                capital_social = None
                objet_social = None
                date_immat_origine = date_creat

                if siren:
                    try:
                        inpi_data = await inpi_client.get_company_profile(siren)
                        if isinstance(inpi_data, dict):
                            content = inpi_data.get("formality", {}).get("content", {})
                            pm = content.get("personneMorale", {})
                            identite = pm.get("identite", {})
                            entreprise_inpi = identite.get("entreprise", {})
                            desc_inpi = identite.get("description", {})

                            cap_val = desc_inpi.get("montantCapital")
                            devise_val = desc_inpi.get("deviseCapital") or "EUR"
                            if cap_val is not None:
                                try:
                                    clean_cap = str(cap_val).replace(" ", "").replace(",", ".")
                                    capital_social = f"{float(clean_cap):,.2f} {devise_val}".replace(",", " ").replace(".", ",")
                                except Exception:
                                    capital_social = f"{cap_val} {devise_val}"

                            objet_social = desc_inpi.get("objet")
                            if entreprise_inpi.get("dateImmat"):
                                date_immat_origine = entreprise_inpi.get("dateImmat")
                    except Exception as inpi_err:
                        print(f"Information: INPI RNE company profile lookup ({siren}): {inpi_err}")

                nb_ouverts_officiel = item.get("nombre_etablissements_ouverts")
                if nb_ouverts_officiel is None:
                    nb_ouverts_officiel = len(etablissements_cleansed)

                profile = CompanyProfile(
                    name=name,
                    siren=siren,
                    siret_siege=siret_siege,
                    lei=lei_code,
                    tva_intracommunautaire=tva_intracomm,
                    country="FR",
                    registration_date=date_immat_origine or date_creat,
                    address=address,
                    status=statut_lisible,
                    code_naf=code_naf,
                    section_activite=section_activite,
                    forme_juridique=forme_juridique,
                    categorie_entreprise=categorie_txt,
                    tranche_effectifs=tranche_eff,
                    conventions_collectives=idcc_list,
                    date_mise_a_jour_insee=date_insee,
                    date_mise_a_jour_rne=date_rne,
                    dirigeants=dirigeants_cleansed,
                    etablissements=etablissements_cleansed,
                    finances=finances,
                    complements=complements,
                    age_in_years=age_in_years,
                    historical_summary={
                        "date_immatriculation_origine": date_immat_origine or date_creat,
                        "annee_immatriculation": creation_year,
                        "anciennete_annees": age_in_years,
                        "nombre_dirigeants_historiques_identifies": len(dirigeants_cleansed),
                        "nombre_etablissements_historiques_ouverts": nb_ouverts_officiel
                    },
                    yearly_establishment_timeline=yearly_etabs,
                    chronological_milestones=milestones,
                    matching_candidates=matching_candidates,
                    capital_social=capital_social,
                    objet_social=objet_social,
                    date_immatriculation_origine=date_immat_origine or date_creat,
                    rne_certitude_score=1.0 if capital_social else 0.8,
                    epistemic_freshness=freshness_meta,
                    is_major_entity=item.get("is_major_entity", False)
                )
                
                contract.result = profile.model_dump()
                contract.confidence = freshness_confidence

                contract.add_evidence(Evidence(
                    subject=name,
                    predicate="siren",
                    value=siren,
                    source="recherche-entreprises.api.gouv.fr",
                    observed_at=now_iso,
                    confidence=freshness_confidence,
                    status=EpistemicStatus.FACT
                ))
                if tva_intracomm:
                    contract.add_evidence(Evidence(
                        subject=name,
                        predicate="tva_intracommunautaire",
                        value=tva_intracomm,
                        source="recherche-entreprises.api.gouv.fr",
                        observed_at=now_iso,
                        confidence=freshness_confidence,
                        status=EpistemicStatus.FACT
                    ))
                if capital_social:
                    contract.add_evidence(Evidence(
                        subject=name,
                        predicate="capital_social",
                        value=capital_social,
                        source="data.inpi.fr (RNE)",
                        observed_at=now_iso,
                        confidence=1.0,
                        status=EpistemicStatus.FACT
                    ))
                if lei_code:
                    contract.add_evidence(Evidence(
                        subject=name,
                        predicate="code_lei",
                        value=lei_code,
                        source="api.gleif.org",
                        observed_at=now_iso,
                        confidence=1.0,
                        status=EpistemicStatus.FACT
                    ))

                # Mise en cache LRU sous la clé primaire SIREN certifiée et la clé de requête
                if siren and re.match(r'^\d{9}$', str(siren)):
                    siren_cache_key = f"company_profile:SIREN_{siren}"
                    ARGUS_CACHE.set(siren_cache_key, contract, ttl=3600)
                ARGUS_CACHE.set(cache_key, contract, ttl=3600)
                return contract
    except Exception as exc:
        SIRENE_BREAKER.record_failure()
        print(f"Information: search_company_async error ({query}): {exc}")

    contract.result = {"name": query, "siren": target_siren, "found": False}
    contract.confidence = 0.0
    return contract

def search_company(query: str) -> ResultContract:
    return asyncio.run(search_company_async(query))

def lookup_siren(siren: str) -> ResultContract:
    return search_company(siren)

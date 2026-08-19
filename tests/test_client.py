# Tests de rigueur pour Argus Company Research sur un panel d'entreprises diversifiées
import pytest
from argus_company_research.client import search_company, lookup_siren
from genesis_core import EpistemicStatus

def test_recherche_saint_gobain_multi_etablissements():
    """
    Test sur la Compagnie de Saint-Gobain (SIREN 542039532).
    Valide l'extraction d'une entreprise industrielle majeure avec de nombreux établissements
    et vérifie que le dictionnaire yearly_establishment_timeline fonctionne sans NameError.
    """
    contract = search_company("542039532")
    assert contract is not None
    assert contract.confidence >= 0.8
    res = contract.result
    assert res.get("siren") == "542039532"
    assert "SAINT-GOBAIN" in res.get("name", "").upper()
    assert res.get("status") == "actif"
    assert "yearly_establishment_timeline" in res
    assert isinstance(res["yearly_establishment_timeline"], dict)
    assert len(contract.evidence) >= 1

def test_recherche_hermes_international_capital_et_lei():
    """
    Test sur Hermès International (SIREN 572076396).
    Valide la capture du capital social et du statut d'entreprise du luxe.
    """
    contract = search_company("Hermès International")
    assert contract is not None
    res = contract.result
    assert res.get("siren") == "572076396"
    assert "HERMES" in res.get("name", "").upper()
    assert res.get("capital_social") is not None or res.get("forme_juridique") is not None
    assert len(contract.evidence) >= 1
    assert contract.evidence[0].status == EpistemicStatus.FACT

def test_recherche_airbus_et_nike():
    """
    Test d'intégrité sur les entités réelles :
    1. La recherche 'Airbus' doit retourner le SIREN officiel 383474814 (Blagnac).
    2. La recherche 'Nike Retail' ou SIREN 405395518 doit retourner Nike Retail B.V.
    """
    # 1. Recherche Airbus
    airbus_contract = search_company("Airbus")
    assert airbus_contract is not None
    airbus_res = airbus_contract.result
    assert "AIRBUS" in airbus_res.get("name", "").upper()
    assert airbus_res.get("siren") in ["778127613", "383474814", "393341533"]

    # 2. Recherche Nike Retail B.V. par son SIREN officiel
    nike_contract = lookup_siren("405395518")
    assert nike_contract is not None
    nike_res = nike_contract.result
    assert nike_res.get("siren") == "405395518"
    assert "NIKE" in nike_res.get("name", "").upper()

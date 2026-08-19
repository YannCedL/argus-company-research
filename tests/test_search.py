"""
Tests for Argus Company Research engine — Diversified Panel
"""

from argus_company_research import search_company, lookup_siren
from genesis_core import EpistemicStatus

def test_search_danone():
    """ Test Danone (Agroalimentaire) """
    result_contract = search_company("Danone")
    assert result_contract.confidence >= 0.8
    res = result_contract.result
    assert "DANONE" in res.get("name", "").upper()
    assert res.get("siren") == "552032534"
    assert len(result_contract.evidence) > 0

def test_search_dassault_aviation():
    """ Test Dassault Aviation (Aéronautique / Défense) """
    result_contract = search_company("Dassault Aviation")
    assert result_contract.confidence >= 0.8
    res = result_contract.result
    assert "DASSAULT" in res.get("name", "").upper()
    assert res.get("siren") == "712042456"

def test_search_blablacar_comuto():
    """ Test Comuto / BlaBlaCar (Tech Unicorn) """
    result_contract = search_company("Comuto")
    assert result_contract.confidence >= 0.8
    res = result_contract.result
    assert "COMUTO" in res.get("name", "").upper()
    assert res.get("siren") == "491904546"

def test_lookup_siren_with_spaces():
    """ Test parsing d'un SIREN avec espaces (Saint-Gobain) """
    result_contract = lookup_siren("542 039 532")
    assert result_contract.result.get("siren") == "542039532"
    assert "SAINT-GOBAIN" in result_contract.result.get("name", "").upper()

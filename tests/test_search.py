"""
Tests for Argus Company Research engine
"""

from argus_company_research import search_company, lookup_siren
from genesis_core import EpistemicStatus

def test_search_company():
    result_contract = search_company("Airbus")
    assert result_contract.confidence > 0.8
    assert "name" in result_contract.result
    assert len(result_contract.evidence) > 0
    assert result_contract.evidence[0].status == EpistemicStatus.FACT

def test_lookup_siren():
    result_contract = lookup_siren("383474814")
    assert result_contract.result.get("siren") == "383474814"

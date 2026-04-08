# test basique du client de recherche entreprise
from argus_company_research.client import search_company

def test_recherche_entreprise_sirene():
    # test avec airbus qui doit marcher meme en fallback
    contract = search_company("airbus")
    assert contract is not None
    assert contract.result["name"] is not None
    assert len(contract.evidence) >= 1
    assert contract.sources[0] is not None

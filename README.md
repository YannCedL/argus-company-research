# argus-company-research

company research engine looking up legal entity registries (sirene, gleif, opencorporates).

## install

```bash
pip install -e .
```

## run api

```bash
uvicorn argus_company_research.api:app --port 8001
```

## usage

```python
from argus_company_research import search_company

result = search_company("Airbus")
print(result.result)
```

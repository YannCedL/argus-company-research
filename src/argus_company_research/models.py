"""
Company Profile models
"""

from typing import Optional, List
from pydantic import BaseModel, Field

class CompanyProfile(BaseModel):
    # modele representant une entreprise avec toutes ses infos de base
    name: str = Field(..., description="Nom de l'entreprise")
    siren: Optional[str] = Field(None, description="Numero SIREN (9 chiffres)")
    siret_siege: Optional[str] = Field(None, description="SIRET du siege social (14 chiffres)")
    lei: Optional[str] = Field(None, description="Code LEI international si dispo")
    country: str = Field(default="FR", description="Code pays")
    registration_date: Optional[str] = Field(None, description="Date de creation")
    address: Optional[str] = Field(None, description="Adresse complete du siege")
    status: str = Field(default="actif", description="Statut administratif")
    code_naf: Optional[str] = Field(None, description="Code NAF/APE d'activite")
    libelle_naf: Optional[str] = Field(None, description="Description de l'activite NAF")
    forme_juridique: Optional[str] = Field(None, description="Forme juridique (SAS, SARL, etc.)")
    tranche_effectifs: Optional[str] = Field(None, description="Tranche d'effectifs de la boite")

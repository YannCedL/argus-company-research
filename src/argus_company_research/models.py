"""
Company Profile models
"""

from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

class CompanyProfile(BaseModel):
    # modele representant une entreprise avec toutes ses infos de base et enrichies
    name: str = Field(..., description="Nom de l'entreprise")
    siren: Optional[str] = Field(None, description="Numero SIREN (9 chiffres)")
    siret_siege: Optional[str] = Field(None, description="SIRET du siege social (14 chiffres)")
    lei: Optional[str] = Field(None, description="Code LEI international si dispo")
    tva_intracommunautaire: Optional[str] = Field(None, description="Numero de TVA Intracommunautaire officiel d'Etat")
    country: str = Field(default="FR", description="Code pays")
    registration_date: Optional[str] = Field(None, description="Date de creation")
    address: Optional[str] = Field(None, description="Adresse complete du siege")
    status: str = Field(default="actif", description="Statut administratif")
    code_naf: Optional[str] = Field(None, description="Code NAF/APE d'activite")
    libelle_naf: Optional[str] = Field(None, description="Description de l'activite NAF")
    section_activite: Optional[str] = Field(None, description="Section d'activite principale (ex: Commerce, Industrie)")
    forme_juridique: Optional[str] = Field(None, description="Forme juridique (SAS, SARL, etc.)")
    categorie_entreprise: Optional[str] = Field(None, description="Categorie d'entreprise INSEE (PME, ETI, GE, MIC)")
    tranche_effectifs: Optional[str] = Field(None, description="Tranche d'effectifs de la boite")
    conventions_collectives: List[str] = Field(default_factory=list, description="Liste des identifiants IDCC de conventions collectives")
    date_mise_a_jour_insee: Optional[str] = Field(None, description="Derniere date de mise a jour INSEE")
    date_mise_a_jour_rne: Optional[str] = Field(None, description="Derniere date de mise a jour Registre National des Entreprises (RNE)")
    dirigeants: List[dict] = Field(default_factory=list, description="Liste des dirigeants reels")
    etablissements: List[dict] = Field(default_factory=list, description="Liste des etablissements reels")
    finances: Optional[dict] = Field(default=None, description="Donnees financieres et exercices comptables")
    complements: Optional[dict] = Field(default=None, description="Complements RSE, ESS, Societe a mission")
    age_in_years: Optional[int] = Field(None, description="Anciennete exacte de l'entreprise en annees depuis la creation")
    historical_summary: Optional[dict] = Field(default=None, description="Synthese chronologique depuis l'immatriculation d'origine")
    yearly_establishment_timeline: Optional[dict] = Field(default=None, description="Chronologie des ouvertures et fermetures d'etablissements par annee")
    chronological_milestones: List[dict] = Field(default_factory=list, description="Frise chronologique des jalons majeurs depuis l'immatriculation")
    matching_candidates: List[dict] = Field(default_factory=list, description="Liste des entités alternatives correspondant à la recherche floue")
    capital_social: Optional[str] = Field(None, description="Montant du capital social certifié RNE (ex: 10 800 000,00 EUR)")
    objet_social: Optional[str] = Field(None, description="Objet social officiel complet certifié RNE")
    date_immatriculation_origine: Optional[str] = Field(None, description="Date d'immatriculation d'origine certifiée Greffe/INPI")
    rne_certitude_score: Optional[float] = Field(default=1.0, description="Score de certitude RNE (1.0 pour source officielle INPI)")
    epistemic_freshness: Optional[dict] = Field(default=None, description="Metadonnees de fraicheur epistemique et statut d'actualisation")
    is_major_entity: Optional[bool] = Field(default=False, description="Indicateur d'entité majeure (Groupe / ETI / GE / Siège national)")

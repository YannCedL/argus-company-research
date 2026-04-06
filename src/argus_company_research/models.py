"""
Company Profile models
"""

from typing import Optional, List
from pydantic import BaseModel, Field

class CompanyProfile(BaseModel):
    name: str = Field(..., description="Legal company name")
    siren: Optional[str] = Field(None, description="French SIREN number if applicable")
    lei: Optional[str] = Field(None, description="Global LEI identifier if applicable")
    country: str = Field(default="FR", description="Country code ISO 2")
    registration_date: Optional[str] = Field(None, description="ISO registration date")
    address: Optional[str] = Field(None, description="Registered office address")
    status: str = Field(default="active", description="Legal status")

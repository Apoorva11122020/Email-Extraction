"""
Pydantic models for email extraction output validation.
"""
from typing import Optional
from pydantic import BaseModel, Field, field_validator

class ShipmentExtraction(BaseModel):
    """Schema for extracted shipment details from freight forwarding emails."""
    
    id: str = Field(..., description="Email identifier")
    product_line: Optional[str] = Field(None, description="Product line: pl_sea_import_lcl or pl_sea_export_lcl")
    origin_port_code: Optional[str] = Field(None, description="Origin port UN/LOCODE (5 letters)")
    origin_port_name: Optional[str] = Field(None, description="Origin port canonical name")
    destination_port_code: Optional[str] = Field(None, description="Destination port UN/LOCODE (5 letters)")
    destination_port_name: Optional[str] = Field(None, description="Destination port canonical name")
    incoterm: Optional[str] = Field(None, description="Incoterm (FOB, CIF, etc.)")
    cargo_weight_kg: Optional[float] = Field(None, description="Cargo weight in kilograms")
    cargo_cbm: Optional[float] = Field(None, description="Cargo volume in cubic meters")
    is_dangerous: bool = Field(default=False, description="Whether cargo is dangerous goods")
    
    @field_validator('cargo_weight_kg', 'cargo_cbm')
    @classmethod
    def round_to_two_decimals(cls, v: Optional[float]) -> Optional[float]:
        """Round numeric fields to 2 decimal places."""
        if v is not None:
            return round(v, 2)
        return v
    
    @field_validator('incoterm')
    @classmethod
    def normalize_incoterm(cls, v: Optional[str]) -> Optional[str]:
        """Normalize incoterm to uppercase."""
        if v is not None:
            return v.upper()
        return v
    
    @field_validator('origin_port_code', 'destination_port_code')
    @classmethod
    def normalize_port_code(cls, v: Optional[str]) -> Optional[str]:
        """Normalize port code to uppercase."""
        if v is not None:
            return v.upper()
        return v

    class Config:
        """Pydantic configuration."""
        json_encoders = {
            float: lambda v: round(v, 2) if v is not None else None
        }

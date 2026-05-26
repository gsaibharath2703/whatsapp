from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class VendorBase(BaseModel):
    name: str = Field(..., min_length=2, max_length=190)
    slug: Optional[str] = None
    status: int = 1


class VendorCreate(VendorBase):
    admin_first_name: str
    admin_last_name: Optional[str] = None
    admin_username: str
    admin_email: EmailStr
    admin_password: str = Field(..., min_length=8)
    admin_mobile: Optional[str] = None


class VendorUpdate(BaseModel):
    name: Optional[str] = None
    slug: Optional[str] = None
    status: Optional[int] = None
    logo_image: Optional[str] = None


class VendorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    slug: str
    status: int
    logo_image: Optional[str]
    trial_ends_at: Optional[datetime]
    ends_at: Optional[datetime]
    created_at: datetime

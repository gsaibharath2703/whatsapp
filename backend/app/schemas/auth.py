from typing import Optional
from pydantic import BaseModel, EmailStr, Field


class LoginIn(BaseModel):
    email: str = Field(..., description="Email OR username OR mobile (matched on login)")
    password: str = Field(..., min_length=1)
    remember: bool = False


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RegisterVendorIn(BaseModel):
    vendor_name: str = Field(..., min_length=2, max_length=190)
    first_name: str
    last_name: Optional[str] = None
    username: str = Field(..., min_length=3, max_length=120)
    email: EmailStr
    mobile: Optional[str] = None
    password: str = Field(..., min_length=8, max_length=255)
    accept_terms: bool = True


class MeOut(BaseModel):
    id: str
    email: str
    username: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    role_slug: str
    vendor_id: Optional[str]
    vendor_slug: Optional[str]
    vendor_name: Optional[str]

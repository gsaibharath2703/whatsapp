from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, ConfigDict


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    first_name: Optional[str]
    last_name: Optional[str]
    username: Optional[str]
    email: str
    mobile: Optional[str]
    status: int
    vendor_id: Optional[str]
    user_role_id: str
    created_at: datetime


class UserProfileUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[EmailStr] = None
    mobile: Optional[str] = None
    timezone: Optional[str] = None
    locale: Optional[str] = None
    app_theme: Optional[str] = None


class PasswordChangeIn(BaseModel):
    current_password: str
    new_password: str

import re
from typing import Optional
from pydantic import BaseModel, field_validator, ConfigDict
from datetime import datetime
from .validators import validate_and_normalize_email

def space_control(v: str) -> str:
    if ' ' in v:
        raise ValueError("Kullanıcı adı ve şifre boşluk içeremez")
    return v 

def password_strength(v: str) -> str:
    if len(v) < 8 or not re.search(r"\d", v) or not re.search(r"[a-zA-Z]", v):
        raise ValueError('Şifre en az 8 karakter, 1 harf ve 1 sayı içermelidir')
    return v

# register request
class UserCreate(BaseModel):
    username: str
    password: str
    email: Optional[str] = None

    @field_validator("username", "password")
    @classmethod
    def space_control_valid(cls, v: str) -> str:
        return space_control(v)

    @field_validator('password')
    @classmethod
    def password_strength_valid(cls, v: str) -> str:
        return password_strength(v)

    @field_validator("email")
    @classmethod
    def email_valid(cls, v: Optional[str]) -> Optional[str]:
        return validate_and_normalize_email(v)

# register response
class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True) 

    id: int
    username: str
    email: Optional[str] = None
    created_at: datetime

# login response
class Token(BaseModel):
    access_token: str
    token_type: str
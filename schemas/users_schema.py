from typing import Optional
from pydantic import BaseModel, ConfigDict, field_validator
from .validators import validate_and_normalize_email

# /users/me/stats endpoint response
class UserProfileStats(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    username: str
    email: Optional[str] = None
    total_cards_count: int
    studied_cards_count: int
    learned_cards_count: int


# /users/me/email endpoint request
class UserEmailUpdate(BaseModel):
    email: Optional[str] = None

    @field_validator("email")
    @classmethod
    def email_valid(cls, v: Optional[str]) -> Optional[str]:
        return validate_and_normalize_email(v)


# /users/me/email endpoint response
class UserEmailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    email: Optional[str] = None


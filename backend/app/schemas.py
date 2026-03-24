from datetime import datetime

from pydantic import BaseModel, EmailStr, Field

from app.models import RegistrationStatus, UserRole


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(min_length=1, max_length=200)


class LoginBody(BaseModel):
    username: str = Field(min_length=3, max_length=80)
    password: str = Field(min_length=1, max_length=128)


class UserPublic(BaseModel):
    id: int
    username: str
    email: str
    full_name: str
    role: UserRole

    model_config = {"from_attributes": True}


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class EventCreate(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    description: str | None = None
    location: str = Field(min_length=1, max_length=300)
    starts_at: datetime
    ends_at: datetime
    max_participants: int = Field(ge=1, le=10000)


class EventUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=300)
    description: str | None = None
    location: str | None = Field(default=None, min_length=1, max_length=300)
    starts_at: datetime | None = None
    ends_at: datetime | None = None
    max_participants: int | None = Field(default=None, ge=1, le=10000)


class EventPublic(BaseModel):
    id: int
    title: str
    description: str | None
    location: str
    starts_at: datetime
    ends_at: datetime
    max_participants: int
    organizer_id: int
    created_at: datetime
    registered_count: int = 0
    is_registered: bool | None = None
    spots_left: int | None = None

    model_config = {"from_attributes": True}


class ParticipantPublic(BaseModel):
    user_id: int
    username: str
    full_name: str
    email: str
    registered_at: datetime
    status: RegistrationStatus

    model_config = {"from_attributes": True}

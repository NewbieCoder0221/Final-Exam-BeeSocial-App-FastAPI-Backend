"""Request and response shapes. These also build the API documentation."""
import re
from datetime import datetime, timezone
from typing import Annotated, Optional

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

from .config import AVATAR_COLORS


def _iso_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


UtcDatetime = Annotated[datetime, PlainSerializer(_iso_utc, return_type=str)]

USERNAME_PATTERN = re.compile(r"^[a-z0-9_]{3,15}$")


def check_password_strength(password: str) -> str:
    if len(password) < 8 or not re.search(r"[0-9]", password) or not re.search(r"[a-zA-Z]", password):
        raise ValueError("Password must be at least 8 characters with letters and numbers.")
    return password


# ---------- Auth ----------

class SignupIn(BaseModel):
    username: str = Field(examples=["juan_dev"], description="3 to 15 characters: a-z, 0-9, underscore.")
    display_name: str = Field(examples=["Juan"], description="1 to 30 characters.")
    password: str = Field(max_length=64, description="At least 8 characters with letters and numbers.")

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        v = v.strip().lower()
        if not USERNAME_PATTERN.match(v):
            raise ValueError("Username must be 3 to 15 characters. Use letters, numbers, or underscores only.")
        return v

    @field_validator("display_name")
    @classmethod
    def _display_name(cls, v: str) -> str:
        v = v.strip()
        if not 1 <= len(v) <= 30:
            raise ValueError("Display name must be 1 to 30 characters.")
        return v

    @field_validator("password")
    @classmethod
    def _password(cls, v: str) -> str:
        return check_password_strength(v)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Seconds until the token expires.")


# ---------- Users ----------

class UserOut(BaseModel):
    """The logged in user's own account. Never contains the password."""
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    display_name: str
    bio: str
    color: str
    role: str
    created_at: UtcDatetime


class UserPublic(BaseModel):
    """What other users may see about an author."""
    model_config = ConfigDict(from_attributes=True)
    username: str
    display_name: str
    color: str


class ProfileUpdate(BaseModel):
    display_name: Optional[str] = None
    bio: Optional[str] = None
    color: Optional[str] = None

    @field_validator("display_name")
    @classmethod
    def _display_name(cls, v):
        if v is None:
            raise ValueError("Display name cannot be empty.")
        v = v.strip()
        if not 1 <= len(v) <= 30:
            raise ValueError("Display name must be 1 to 30 characters.")
        return v

    @field_validator("bio")
    @classmethod
    def _bio(cls, v):
        if v is None:
            raise ValueError("Bio cannot be null. Use an empty string to clear it.")
        v = v.strip()
        if len(v) > 120:
            raise ValueError("Bio can only be 120 characters long.")
        return v

    @field_validator("color")
    @classmethod
    def _color(cls, v):
        if v not in AVATAR_COLORS:
            raise ValueError("Pick one of the avatar colors: " + ", ".join(AVATAR_COLORS))
        return v


class PasswordChange(BaseModel):
    current_password: str = Field(max_length=64)
    new_password: str = Field(max_length=64)

    @field_validator("new_password")
    @classmethod
    def _new_password(cls, v: str) -> str:
        return check_password_strength(v)


class StatsOut(BaseModel):
    buzzes: int
    replies: int
    honey_received: int
    anonymous_buzzes: int


# ---------- Buzzes (posts), replies, honey ----------

class PostCreate(BaseModel):
    text: str = Field(examples=["Hello hive!"], description="1 to 200 characters.")
    anonymous: bool = False

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = v.strip()
        if not 1 <= len(v) <= 200:
            raise ValueError("A buzz must be 1 to 200 characters.")
        return v


class ReplyCreate(BaseModel):
    text: str = Field(description="1 to 140 characters.")
    anonymous: bool = False

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = v.strip()
        if not 1 <= len(v) <= 140:
            raise ValueError("A reply must be 1 to 140 characters.")
        return v


class ReplyOut(BaseModel):
    id: int
    post_id: int
    author: Optional[UserPublic] = Field(description="null when the reply is anonymous (even for its owner).")
    anonymous: bool
    text: str
    created_at: UtcDatetime
    is_owner: bool = Field(description="True when the viewer wrote this reply.")
    can_delete: bool = Field(description="Reply writer, buzz owner, or admin.")


class PostOut(BaseModel):
    id: int
    author: Optional[UserPublic] = Field(description="null when the buzz is anonymous (even for its owner).")
    anonymous: bool
    text: str
    created_at: UtcDatetime
    like_count: int
    liked_by_me: bool
    reply_count: int
    is_owner: bool = Field(description="True when the viewer wrote this buzz.")
    can_delete: bool = Field(description="Buzz owner or admin.")
    replies: list[ReplyOut]


class LikeOut(BaseModel):
    liked: bool
    like_count: int


# ---------- Data export ----------

class ExportBuzz(BaseModel):
    id: int
    text: str
    anonymous: bool
    created_at: UtcDatetime
    honey: int
    replies: int


class ExportReply(BaseModel):
    id: int
    buzz_id: int
    text: str
    anonymous: bool
    created_at: UtcDatetime


class ExportOut(BaseModel):
    exported_on: UtcDatetime
    profile: UserOut
    buzzes: list[ExportBuzz]
    replies: list[ExportReply]

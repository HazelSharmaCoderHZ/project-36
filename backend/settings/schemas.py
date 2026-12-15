from typing import Literal

from pydantic import BaseModel, ConfigDict


class PrivacySettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    is_private: bool | None = None
    comment_permission: Literal["followers", "no_one"] | None = None


class PrivacySettingsView(BaseModel):
    is_private: bool
    can_make_public: bool
    comment_permission: Literal["followers", "no_one"]

from typing import Literal
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

MAX_CAPTION_CHARACTERS = 2_200


class BeforePostRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    caption: StrictStr = Field(min_length=1, max_length=MAX_CAPTION_CHARACTERS)

    @field_validator("caption")
    @classmethod
    def validate_caption(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Caption must not be empty.")
        if any(
            unicodedata.category(char) == "Cs"
            or (unicodedata.category(char) == "Cc" and char not in "\t\n\r")
            for char in value
        ):
            raise ValueError("Caption contains unsupported characters.")
        return value


class SentimentComponents(BaseModel):
    positive: float = Field(ge=0, le=1)
    neutral: float = Field(ge=0, le=1)
    negative: float = Field(ge=0, le=1)


class BeforePostResponse(BaseModel):
    label: Literal["positive", "neutral", "negative"]
    compound: float = Field(ge=-1, le=1)
    scores: SentimentComponents
    explanation: str
    engine: Literal["VADER"]
    engine_version: str

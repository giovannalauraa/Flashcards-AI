
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class FlashcardCreateRequest(BaseModel):
    quantity: int = Field(default=5, ge=1, le=20)


class FlashcardAIItem(BaseModel):
    question: str
    answer: str


class FlashcardAIResult(BaseModel):
    flashcards: list[FlashcardAIItem]


class FlashcardResponse(BaseModel):
    id: int
    material_id: int
    question: str
    answer: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

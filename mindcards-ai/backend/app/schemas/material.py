
from datetime import datetime
from pydantic import BaseModel, ConfigDict

class MaterialCreate(BaseModel):
    title: str
    content: str

class MaterialUpdate(BaseModel):
    title: str | None = None
    content: str | None = None

class MaterialResponse(BaseModel):
    id: int
    subject_id: int
    title: str
    content: str
    source_type: str
    file_name: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

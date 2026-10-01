import uuid

from pydantic import BaseModel, ConfigDict


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: str
    name: str
    role: str


class UserCreate(BaseModel):
    email: str
    password: str
    name: str
    role: str = "recruiter"

from pydantic import BaseModel, Field


class CreateSellerRequest(BaseModel):
    description: str | None = Field(default=None, min_length=10, max_length=200)


class UpdateSellerRequest(BaseModel):
    description: str | None = Field(default=None, min_length=10, max_length=200)

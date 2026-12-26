from pydantic import BaseModel, Field


class CreateSellerRequest(BaseModel):
    brand_name: str = Field(min_length=3, max_length=50, description="Название бренда")
    description: str | None = Field(
        default=None, max_length=1000, description="Описание бренда / О бренде"
    )


class UpdateSellerRequest(BaseModel):
    brand_name: str | None = Field(
        default=None, min_length=3, max_length=50, description="Название бренда"
    )
    description: str | None = Field(
        default=None, max_length=1000, description="Описание бренда / О бренде"
    )

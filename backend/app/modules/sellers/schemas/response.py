from uuid import UUID

from pydantic import BaseModel, ConfigDict


class SellerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    owner_user_id: UUID
    description: str | None
    brand_name: str

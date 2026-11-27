from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints


AssetName = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=150,
    ),
]

AssetLabel = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=50,
    ),
]


class AssetCreate(BaseModel):
    name: AssetName
    environment: AssetLabel
    migration_status: AssetLabel = "not_started"


class AssetResponse(BaseModel):
    id: int
    name: str
    environment: str
    migration_status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.asset import Asset
from app.schemas.asset import AssetCreate, AssetResponse

router = APIRouter(prefix="/assets", tags=["Assets"])


@router.get("", response_model=list[AssetResponse])
def get_assets(db: Session = Depends(get_db)):
    statement = select(Asset)
    assets = db.scalars(statement).all()
    return assets


@router.post(
    "",
    response_model=AssetResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_asset(
    payload: AssetCreate,
    db: Session = Depends(get_db),
):
    asset = Asset(**payload.model_dump())

    db.add(asset)
    db.commit()
    db.refresh(asset)

    return asset
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.schemas.layout import LayoutVariantResponse, LayoutListResponse
from app.services.layout_service import layout_service

router = APIRouter()


@router.post("/{project_id}/generate-layout", status_code=201)
async def generate_layout(project_id: str, db: Session = Depends(get_db)):
    try:
        variants = await layout_service.generate_layouts(db, project_id)
        return {"message": "Layout generated", "variants": len(variants)}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Layout generation failed: {str(e)}")


@router.get("/{project_id}/layouts", response_model=LayoutListResponse)
def get_layouts(project_id: str, db: Session = Depends(get_db)):
    variants = layout_service.get_layouts(db, project_id)
    return LayoutListResponse(items=variants, total=len(variants))


@router.post("/{project_id}/layouts/{variant_id}/select")
def select_layout(project_id: str, variant_id: str, db: Session = Depends(get_db)):
    variant = layout_service.select_variant(db, project_id, variant_id)
    if not variant:
        raise HTTPException(status_code=404, detail="Variant not found")
    return {"message": "Variant selected", "id": variant.id}

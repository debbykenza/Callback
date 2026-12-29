from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas import CVOut
from app.services.cv_service import erase_cv, ingest_cv, list_cvs
from app.services.pdf_utils import MAX_PDF_BYTES

router = APIRouter(prefix="/api/cv", tags=["cv"])


# "def" et non "async def" : l'analyse du CV peut durer plusieurs secondes, et bloquerait
# sinon toutes les autres requetes.
@router.post("", response_model=CVOut)
def upload_cv(file: UploadFile, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if file.content_type not in ("application/pdf", "application/octet-stream"):
        raise HTTPException(400, "Seuls les fichiers PDF sont acceptés.")
    file_bytes = file.file.read(MAX_PDF_BYTES + 1)
    try:
        cv = ingest_cv(db, file.filename or "cv.pdf", file_bytes, user_id=current_user.id)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return cv


@router.get("", response_model=list[CVOut])
def list_my_cvs(db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    return list_cvs(db, current_user.id)


@router.delete("/{cv_id}", status_code=204)
def delete_cv(cv_id: str, db: Session = Depends(get_db), current_user: User = Depends(get_current_user)):
    if not erase_cv(db, cv_id, current_user.id):
        raise HTTPException(404, "CV introuvable.")
    return Response(status_code=204)

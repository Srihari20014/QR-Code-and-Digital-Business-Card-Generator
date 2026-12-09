"""QR code generation, management, customization, bulk creation, and downloads."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.security import generate_slug, is_safe_redirect_url
from app.database.session import get_db
from app.models.models import QRCode, QRDestinationHistory, User
from app.schemas.qr import (
    BulkQRCreateRequest,
    QRCodeOut,
    QRCreateRequest,
    QRDestinationHistoryOut,
    QRUpdateRequest,
)
from app.services import qr_service
from app.utils.validators import save_uploaded_image, validate_hex_color

router = APIRouter(prefix="/api/qr", tags=["QR Codes"])


@router.post("/generate", response_model=QRCodeOut, status_code=status.HTTP_201_CREATED)
def generate_qr(
    payload: QRCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return qr_service.create_qr_code(db, current_user, payload)


@router.post("/bulk", response_model=List[QRCodeOut], status_code=status.HTTP_201_CREATED)
def bulk_generate_qr(
    payload: BulkQRCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    created: List[QRCodeOut] = []
    fg = validate_hex_color(payload.fg_color, "#111827")
    bg = validate_hex_color(payload.bg_color, "#FFFFFF")

    for item in payload.items:
        dest = item.destination_url.strip()
        if not is_safe_redirect_url(dest):
            continue
        qr = QRCode(
            user_id=current_user.id,
            name=item.name.strip(),
            category=item.category.strip() or "Bulk",
            qr_type="url",
            is_dynamic=payload.is_dynamic,
            slug=generate_slug(9),
            payload_content=dest,
            destination_url=dest,
            fg_color=fg,
            bg_color=bg,
            status="active",
        )
        db.add(qr)
        db.flush()
        if payload.is_dynamic:
            db.add(
                QRDestinationHistory(
                    qr_code_id=qr.id,
                    previous_destination=None,
                    new_destination=dest,
                    changed_by_user_id=current_user.id,
                )
            )
        created.append(qr_service._qr_to_out(qr))

    db.commit()
    return created


@router.get("", response_model=List[QRCodeOut])
def list_my_qrs(
    search: Optional[str] = Query(default=None),
    qr_type: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(QRCode).filter(QRCode.user_id == current_user.id)
    if qr_type:
        query = query.filter(QRCode.qr_type == qr_type)
    if status_filter:
        query = query.filter(QRCode.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter((QRCode.name.ilike(like)) | (QRCode.category.ilike(like)))
    return [qr_service._qr_to_out(q) for q in query.order_by(QRCode.created_at.desc()).all()]


@router.get("/print-sheet")
def download_print_sheet(
    ids: Optional[str] = Query(default=None, description="Comma-separated QR IDs"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(QRCode).filter(QRCode.user_id == current_user.id)
    if ids:
        id_list = [int(x) for x in ids.split(",") if x.strip().isdigit()]
        if id_list:
            query = query.filter(QRCode.id.in_(id_list))
    qrs = query.order_by(QRCode.created_at.desc()).limit(18).all()
    pdf_bytes = qr_service.render_qr_print_sheet_pdf(qrs)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="qr-print-sheet.pdf"'},
    )


@router.get("/{qr_id}", response_model=QRCodeOut)
def get_qr(
    qr_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    return qr_service._qr_to_out(qr)


@router.put("/{qr_id}", response_model=QRCodeOut)
def update_qr(
    qr_id: int,
    payload: QRUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    return qr_service.update_qr_code(db, qr, current_user, payload)


@router.delete("/{qr_id}")
def delete_qr(
    qr_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    db.delete(qr)
    db.commit()
    return {"message": "QR code deleted."}


@router.post("/{qr_id}/activate", response_model=QRCodeOut)
def activate_qr(
    qr_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    qr.status = "active"
    db.commit()
    db.refresh(qr)
    return qr_service._qr_to_out(qr)


@router.post("/{qr_id}/deactivate", response_model=QRCodeOut)
def deactivate_qr(
    qr_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    qr.status = "paused"
    db.commit()
    db.refresh(qr)
    return qr_service._qr_to_out(qr)


@router.post("/{qr_id}/duplicate", response_model=QRCodeOut, status_code=status.HTTP_201_CREATED)
def duplicate_qr(
    qr_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    return qr_service.duplicate_qr_code(db, current_user, qr)


@router.get("/{qr_id}/history", response_model=List[QRDestinationHistoryOut])
def destination_history(
    qr_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    return qr.destination_history


@router.post("/{qr_id}/logo")
async def upload_qr_logo(
    qr_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    rel_url, _ = await save_uploaded_image(file, "qr_logos")
    qr.logo_url = rel_url
    db.commit()
    return {"logo_url": rel_url}


@router.get("/{qr_id}/download")
def download_qr(
    qr_id: int,
    fmt: str = Query(default="png", pattern="^(png|svg|pdf)$"),
    size: int = Query(default=800, ge=250, le=2400),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    safe_name = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in qr.name)[:40] or "qr_code"

    if fmt == "svg":
        data = qr_service.render_qr_svg(qr)
        return Response(
            content=data,
            media_type="image/svg+xml",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.svg"'},
        )
    if fmt == "pdf":
        data = qr_service.render_qr_pdf(qr)
        return Response(
            content=data,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{safe_name}.pdf"'},
        )

    data = qr_service.render_qr_png(qr, size_px=size)
    return Response(
        content=data,
        media_type="image/png",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.png"'},
    )

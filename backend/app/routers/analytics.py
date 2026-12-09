"""Analytics endpoints for scan trends, devices, geography, heatmaps, and exports."""

from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import User
from app.schemas.analytics import (
    AnalyticsOverviewOut,
    DeviceAnalyticsOut,
    GeoAnalyticsOut,
    HeatmapAnalyticsOut,
    QRDetailAnalyticsOut,
    TopQRItem,
)
from app.services import analytics_service, qr_service

router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/overview", response_model=AnalyticsOverviewOut)
def analytics_overview(
    days: int = Query(default=30, ge=1, le=365),
    start_date: Optional[datetime] = Query(default=None),
    end_date: Optional[datetime] = Query(default=None),
    qr_id: Optional[int] = Query(default=None),
    card_id: Optional[int] = Query(default=None),
    campaign_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_overview(
        db, current_user, days=days, start_date=start_date, end_date=end_date, qr_id=qr_id, card_id=card_id, campaign_id=campaign_id
    )


@router.get("/devices", response_model=DeviceAnalyticsOut)
def device_analytics(
    days: int = Query(default=30, ge=1, le=365),
    qr_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_device_analytics(db, current_user, days=days, qr_id=qr_id)


@router.get("/geography", response_model=GeoAnalyticsOut)
def geo_analytics(
    days: int = Query(default=30, ge=1, le=365),
    qr_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_geo_analytics(db, current_user, days=days, qr_id=qr_id)


@router.get("/heatmap", response_model=HeatmapAnalyticsOut)
def heatmap_analytics(
    days: int = Query(default=30, ge=1, le=365),
    qr_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_heatmap_analytics(db, current_user, days=days, qr_id=qr_id)


@router.get("/top-qrs", response_model=List[TopQRItem])
def top_qrs(
    limit: int = Query(default=10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return analytics_service.get_top_qrs(db, current_user, limit=limit)


@router.get("/export")
def export_analytics(
    fmt: str = Query(default="csv", pattern="^(csv|pdf)$"),
    days: int = Query(default=30, ge=1, le=365),
    qr_id: Optional[int] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if fmt == "pdf":
        pdf_bytes = analytics_service.export_analytics_pdf(db, current_user, days=days)
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="qr-analytics-report.pdf"'},
        )
    csv_bytes = analytics_service.export_analytics_csv(db, current_user, days=days, qr_id=qr_id)
    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="qr-analytics-report.csv"'},
    )


@router.get("/{qr_id}", response_model=QRDetailAnalyticsOut)
def qr_analytics_detail(
    qr_id: int,
    days: int = Query(default=30, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    qr = qr_service.get_owned_qr(db, qr_id, current_user)
    return analytics_service.get_qr_detail(db, qr, days=days)

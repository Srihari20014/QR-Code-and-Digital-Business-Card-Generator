"""Real-time analytics aggregation using SQLAlchemy and Pandas + CSV/PDF export."""

from collections import Counter
from datetime import datetime, timedelta, timezone
import io
from typing import List, Optional

import pandas as pd
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas as pdf_canvas
from sqlalchemy.orm import Session

from app.models.models import (
    BusinessCard,
    CampaignQRCode,
    QRCode,
    QRScanEvent,
    User,
)
from app.schemas.analytics import (
    ActivityItem,
    AnalyticsOverviewOut,
    BreakdownItem,
    DailyTrendPoint,
    DeviceAnalyticsOut,
    GeoAnalyticsOut,
    HeatmapAnalyticsOut,
    HeatmapCell,
    QRDetailAnalyticsOut,
    ScanEventOut,
    TopQRItem,
)

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _filtered_qr_ids(
    db: Session,
    user: User,
    qr_id: Optional[int] = None,
    card_id: Optional[int] = None,
    campaign_id: Optional[int] = None,
) -> List[int]:
    q = db.query(QRCode.id).filter(QRCode.user_id == user.id)
    if qr_id:
        q = q.filter(QRCode.id == qr_id)
    if card_id:
        q = q.filter(QRCode.card_id == card_id)
    if campaign_id:
        q = q.join(CampaignQRCode, CampaignQRCode.qr_code_id == QRCode.id).filter(
            CampaignQRCode.campaign_id == campaign_id
        )
    return [row[0] for row in q.all()]


def _load_events(
    db: Session,
    qr_ids: List[int],
    days: int = 30,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
) -> List[QRScanEvent]:
    if not qr_ids:
        return []
    now = datetime.now(timezone.utc)
    since = start_date or (now - timedelta(days=days))
    if since.tzinfo is None:
        since = since.replace(tzinfo=timezone.utc)
    q = db.query(QRScanEvent).filter(
        QRScanEvent.qr_code_id.in_(qr_ids),
        QRScanEvent.scanned_at >= since,
    )
    if end_date:
        until = end_date if end_date.tzinfo else end_date.replace(tzinfo=timezone.utc)
        q = q.filter(QRScanEvent.scanned_at <= until)
    return q.order_by(QRScanEvent.scanned_at.asc()).all()


def get_overview(
    db: Session,
    user: User,
    days: int = 30,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    qr_id: Optional[int] = None,
    card_id: Optional[int] = None,
    campaign_id: Optional[int] = None,
) -> AnalyticsOverviewOut:
    cards = db.query(BusinessCard).filter(BusinessCard.user_id == user.id).all()
    qrs = db.query(QRCode).filter(QRCode.user_id == user.id).all()

    total_cards = len(cards)
    published_cards = sum(1 for c in cards if c.status == "published")
    total_qrs = len(qrs)
    active_qrs = sum(1 for q in qrs if q.status == "active")

    most_pop_card = max(cards, key=lambda c: c.view_count).title if cards else None
    most_scanned = max(qrs, key=lambda q: q.scan_count).name if qrs else None

    target_qr_ids = _filtered_qr_ids(db, user, qr_id=qr_id, card_id=card_id, campaign_id=campaign_id)
    events = _load_events(db, target_qr_ids, days=days, start_date=start_date, end_date=end_date)

    now = datetime.now(timezone.utc)
    today_str = now.strftime("%Y-%m-%d")
    week_ago = now - timedelta(days=7)
    month_ago = now - timedelta(days=30)

    raw_scans = len(events)
    human_events = [e for e in events if not e.is_likely_bot]
    likely_human_scans = len(human_events)
    unique_visitors = len({e.visitor_hash for e in human_events})

    def _utc(dt: datetime) -> datetime:
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    daily_today = sum(1 for e in events if _utc(e.scanned_at).strftime("%Y-%m-%d") == today_str)
    weekly_scans = sum(1 for e in events if _utc(e.scanned_at) >= week_ago)
    monthly_scans = sum(1 for e in events if _utc(e.scanned_at) >= month_ago)
    span_days = max(1, days)
    avg_daily = round(raw_scans / span_days, 2)

    # Build day-by-day trend using Pandas
    trend_map: dict[str, dict[str, int]] = {}
    for offset in range(min(days, 90)):
        d = (now - timedelta(days=offset)).strftime("%Y-%m-%d")
        trend_map[d] = {"raw": 0, "human": 0}
    for e in events:
        d = _utc(e.scanned_at).strftime("%Y-%m-%d")
        if d not in trend_map:
            trend_map[d] = {"raw": 0, "human": 0}
        trend_map[d]["raw"] += 1
        if not e.is_likely_bot:
            trend_map[d]["human"] += 1

    trends = [
        DailyTrendPoint(date=k, raw_scans=v["raw"], human_scans=v["human"])
        for k, v in sorted(trend_map.items())
    ]

    activities: List[ActivityItem] = []
    for c in sorted(cards, key=lambda x: x.updated_at, reverse=True)[:4]:
        activities.append(
            ActivityItem(timestamp=c.updated_at, label=f"Card '{c.title}' ({c.status})", category="card")
        )
    for q in sorted(qrs, key=lambda x: x.created_at, reverse=True)[:4]:
        activities.append(
            ActivityItem(timestamp=q.created_at, label=f"QR '{q.name}' ({q.scan_count} scans)", category="qr")
        )
    activities.sort(key=lambda a: _utc(a.timestamp), reverse=True)

    return AnalyticsOverviewOut(
        total_cards=total_cards,
        published_cards=published_cards,
        total_qrs=total_qrs,
        active_qrs=active_qrs,
        total_scan_requests=raw_scans,
        likely_human_scans=likely_human_scans,
        estimated_unique_visitors=unique_visitors,
        daily_scans_today=daily_today,
        weekly_scans=weekly_scans,
        monthly_scans=monthly_scans,
        average_daily_scans=avg_daily,
        most_popular_card=most_pop_card,
        most_scanned_qr=most_scanned,
        trends=trends,
        recent_activities=activities[:8],
    )


def get_device_analytics(db: Session, user: User, days: int = 30, qr_id: Optional[int] = None) -> DeviceAnalyticsOut:
    qr_ids = _filtered_qr_ids(db, user, qr_id=qr_id)
    events = _load_events(db, qr_ids, days=days)
    dev = Counter(e.device_type for e in events)
    os_c = Counter(e.os_name for e in events)
    br_c = Counter(e.browser_name for e in events)
    return DeviceAnalyticsOut(
        by_device=[BreakdownItem(label=k, count=v) for k, v in dev.most_common()],
        by_os=[BreakdownItem(label=k, count=v) for k, v in os_c.most_common()],
        by_browser=[BreakdownItem(label=k, count=v) for k, v in br_c.most_common()],
    )


def get_geo_analytics(db: Session, user: User, days: int = 30, qr_id: Optional[int] = None) -> GeoAnalyticsOut:
    qr_ids = _filtered_qr_ids(db, user, qr_id=qr_id)
    events = _load_events(db, qr_ids, days=days)
    countries = Counter(e.country for e in events)
    cities = Counter(f"{e.city}, {e.country}" if e.city != "Unknown" else e.country for e in events)
    return GeoAnalyticsOut(
        by_country=[BreakdownItem(label=k, count=v) for k, v in countries.most_common()],
        by_city=[BreakdownItem(label=k, count=v) for k, v in cities.most_common(15)],
    )


def get_heatmap_analytics(db: Session, user: User, days: int = 30, qr_id: Optional[int] = None) -> HeatmapAnalyticsOut:
    qr_ids = _filtered_qr_ids(db, user, qr_id=qr_id)
    events = _load_events(db, qr_ids, days=days)
    counts = Counter()
    hour_c = Counter()
    day_c = Counter()
    weekend = 0
    weekday = 0

    for e in events:
        dt = e.scanned_at if e.scanned_at.tzinfo else e.scanned_at.replace(tzinfo=timezone.utc)
        wd_idx = dt.weekday()
        wd = WEEKDAYS[wd_idx]
        counts[(wd, dt.hour)] += 1
        hour_c[dt.hour] += 1
        day_c[wd] += 1
        if wd_idx >= 5:
            weekend += 1
        else:
            weekday += 1

    cells = [
        HeatmapCell(weekday=wd, hour=hr, count=cnt)
        for (wd, hr), cnt in sorted(counts.items())
    ]
    return HeatmapAnalyticsOut(
        cells=cells,
        peak_hour=hour_c.most_common(1)[0][0] if hour_c else None,
        peak_weekday=day_c.most_common(1)[0][0] if day_c else None,
        weekend_scans=weekend,
        weekday_scans=weekday,
    )


def get_top_qrs(db: Session, user: User, limit: int = 10) -> List[TopQRItem]:
    qrs = (
        db.query(QRCode)
        .filter(QRCode.user_id == user.id)
        .order_by(QRCode.scan_count.desc())
        .limit(limit)
        .all()
    )
    return [
        TopQRItem(qr_id=q.id, name=q.name, qr_type=q.qr_type, scan_count=q.scan_count)
        for q in qrs
    ]


def get_qr_detail(db: Session, qr: QRCode, days: int = 30) -> QRDetailAnalyticsOut:
    events = _load_events(db, [qr.id], days=days)
    human = [e for e in events if not e.is_likely_bot]
    unique_v = len({e.visitor_hash for e in human})
    dev = Counter(e.device_type for e in events)
    trend_map: dict[str, dict[str, int]] = {}
    for e in events:
        d = e.scanned_at.strftime("%Y-%m-%d")
        trend_map.setdefault(d, {"raw": 0, "human": 0})
        trend_map[d]["raw"] += 1
        if not e.is_likely_bot:
            trend_map[d]["human"] += 1
    trends = [DailyTrendPoint(date=k, raw_scans=v["raw"], human_scans=v["human"]) for k, v in sorted(trend_map.items())]
    return QRDetailAnalyticsOut(
        qr_id=qr.id,
        name=qr.name,
        total_scans=len(events),
        likely_human_scans=len(human),
        estimated_unique_visitors=unique_v,
        trends=trends,
        recent_events=[ScanEventOut.model_validate(e) for e in reversed(events[-25:])],
        by_device=dict(dev),
    )


def export_analytics_csv(db: Session, user: User, days: int = 30, qr_id: Optional[int] = None) -> bytes:
    qr_ids = _filtered_qr_ids(db, user, qr_id=qr_id)
    events = _load_events(db, qr_ids, days=days)
    rows = [
        {
            "qr_code_id": e.qr_code_id,
            "scanned_at": e.scanned_at.isoformat(),
            "device_type": e.device_type,
            "os_name": e.os_name,
            "browser_name": e.browser_name,
            "is_likely_bot": e.is_likely_bot,
            "country": e.country,
            "city": e.city,
        }
        for e in events
    ]
    df = pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["qr_code_id", "scanned_at", "device_type", "os_name", "browser_name", "is_likely_bot", "country", "city"]
    )
    return df.to_csv(index=False).encode("utf-8")


def export_analytics_pdf(db: Session, user: User, days: int = 30) -> bytes:
    overview = get_overview(db, user, days=days)
    top_qrs = get_top_qrs(db, user, limit=8)
    buf = io.BytesIO()
    c = pdf_canvas.Canvas(buf, pagesize=A4)
    _, h = A4

    c.setFont("Helvetica-Bold", 18)
    c.drawString(50, h - 60, "QR Code & Business Card Analytics Report")
    c.setFont("Helvetica", 10)
    c.drawString(50, h - 80, f"Account: {user.full_name} ({user.email}) | Period: Last {days} days")

    y = h - 120
    metrics = [
        f"Total Business Cards: {overview.total_cards} (Published: {overview.published_cards})",
        f"Total QR Codes: {overview.total_qrs} (Active: {overview.active_qrs})",
        f"Total Raw Scan Requests: {overview.total_scan_requests}",
        f"Likely Human Scans: {overview.likely_human_scans}",
        f"Estimated Unique Visitors: {overview.estimated_unique_visitors}",
        f"Average Daily Scans: {overview.average_daily_scans}",
    ]
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Summary Metrics")
    c.setFont("Helvetica", 11)
    for m in metrics:
        y -= 20
        c.drawString(60, y, m)

    y -= 35
    c.setFont("Helvetica-Bold", 12)
    c.drawString(50, y, "Top Performing QR Codes")
    c.setFont("Helvetica", 10)
    for item in top_qrs:
        y -= 18
        c.drawString(60, y, f"- {item.name} ({item.qr_type}): {item.scan_count} scans")

    c.showPage()
    c.save()
    return buf.getvalue()

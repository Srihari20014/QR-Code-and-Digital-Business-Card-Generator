"""Pydantic schemas for QR scan analytics and reports."""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel


class DailyTrendPoint(BaseModel):
    date: str
    raw_scans: int
    human_scans: int


class ActivityItem(BaseModel):
    timestamp: datetime
    label: str
    category: str


class AnalyticsOverviewOut(BaseModel):
    total_cards: int
    published_cards: int
    total_qrs: int
    active_qrs: int
    total_scan_requests: int
    likely_human_scans: int
    estimated_unique_visitors: int
    daily_scans_today: int
    weekly_scans: int
    monthly_scans: int
    average_daily_scans: float
    most_popular_card: Optional[str] = None
    most_scanned_qr: Optional[str] = None
    trends: List[DailyTrendPoint]
    recent_activities: List[ActivityItem]


class BreakdownItem(BaseModel):
    label: str
    count: int


class DeviceAnalyticsOut(BaseModel):
    by_device: List[BreakdownItem]
    by_os: List[BreakdownItem]
    by_browser: List[BreakdownItem]


class GeoAnalyticsOut(BaseModel):
    by_country: List[BreakdownItem]
    by_city: List[BreakdownItem]


class HeatmapCell(BaseModel):
    weekday: str
    hour: int
    count: int


class HeatmapAnalyticsOut(BaseModel):
    cells: List[HeatmapCell]
    peak_hour: Optional[int] = None
    peak_weekday: Optional[str] = None
    weekend_scans: int
    weekday_scans: int


class TopQRItem(BaseModel):
    qr_id: int
    name: str
    qr_type: str
    scan_count: int


class ScanEventOut(BaseModel):
    scanned_at: datetime
    device_type: str
    os_name: str
    browser_name: str
    is_likely_bot: bool
    country: str
    city: str

    model_config = {"from_attributes": True}


class QRDetailAnalyticsOut(BaseModel):
    qr_id: int
    name: str
    total_scans: int
    likely_human_scans: int
    estimated_unique_visitors: int
    trends: List[DailyTrendPoint]
    recent_events: List[ScanEventOut]
    by_device: Dict[str, int]

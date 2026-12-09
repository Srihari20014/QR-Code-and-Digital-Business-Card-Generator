"""User SaaS Dashboard Overview backed by real database statistics."""

import streamlit as st

from frontend.components.charts import build_scan_trend_chart
from frontend.services.api_client import api
from frontend.styles.theme import render_banner, render_kpi


def render_dashboard_overview() -> None:
    user = st.session_state.get("user", {})
    render_banner(
        f"Welcome back, {user.get('full_name', 'Creator')}",
        "Real-time overview of your digital business cards, dynamic QR codes, and visitor engagement.",
        f"Role: {user.get('role', 'user').replace('_', ' ').title()}",
    )

    with st.spinner("Loading dashboard metrics..."):
        ok, data = api.request("GET", "/api/analytics/overview", params={"days": 30})
    if not ok:
        st.error(f"Could not load dashboard metrics: {data}")
        return

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi("Business Cards", str(data["total_cards"]), f"{data['published_cards']} published")
    with c2:
        render_kpi("QR Codes", str(data["total_qrs"]), f"{data['active_qrs']} active", "violet")
    with c3:
        render_kpi(
            "Scan Requests (30d)",
            str(data["total_scan_requests"]),
            f"{data['likely_human_scans']} likely human",
            "navy",
        )
    with c4:
        render_kpi(
            "Est. Unique Visitors",
            str(data["estimated_unique_visitors"]),
            f"Avg {data['average_daily_scans']}/day",
            "emerald",
        )

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # Quick Actions bar
    st.markdown("#### Quick Actions")
    qa1, qa2, qa3, qa4 = st.columns(4)
    with qa1:
        if st.button("+ Create Business Card", type="primary", use_container_width=True):
            st.session_state["editing_card_id"] = None
            st.session_state["nav_page"] = "Create New Card"
            st.rerun()
    with qa2:
        if st.button("+ Generate QR Code", use_container_width=True):
            st.session_state["nav_page"] = "QR Code Studio"
            st.rerun()
    with qa3:
        if st.button("View Full Analytics", use_container_width=True):
            st.session_state["nav_page"] = "Analytics"
            st.rerun()
    with qa4:
        if st.button("Manage Enquiries", use_container_width=True):
            st.session_state["nav_page"] = "Contact Enquiries"
            st.rerun()

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    col_chart, col_side = st.columns([1.6, 1], gap="medium")

    with col_chart:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### 30-Day Scan Activity")
        fig = build_scan_trend_chart(data.get("trends", []))
        st.plotly_chart(fig, use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_side:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Top Performers & Recent Activity")
        st.write(f"**Most Popular Card:** {data.get('most_popular_card') or 'None yet'}")
        st.write(f"**Most Scanned QR:** {data.get('most_scanned_qr') or 'None yet'}")
        st.divider()
        activities = data.get("recent_activities", [])
        if not activities:
            st.info("No activity yet. Create your first business card or QR code!")
        else:
            for act in activities:
                st.caption(f"[{act['category'].upper()}] {act['label']}")
        st.markdown("</div>", unsafe_allow_html=True)

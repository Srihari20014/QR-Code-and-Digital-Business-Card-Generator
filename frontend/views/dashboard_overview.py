"""User SaaS Dashboard Overview backed by real database statistics, cards, QRs, and analytics."""

import streamlit as st

from frontend.components.charts import build_scan_trend_chart
from frontend.services.api_client import api
from frontend.styles.theme import render_banner, render_kpi


def _nav(page: str, clear_editing: bool = False) -> None:
    cur = st.session_state.get("nav_page", "Overview")
    hist = list(st.session_state.get("nav_history", []))
    if cur != page and (not hist or hist[-1] != cur):
        hist.append(cur)
        st.session_state["nav_history"] = hist[-20:]
    if clear_editing:
        st.session_state["editing_card_id"] = None
    st.session_state["show_features_menu"] = False
    st.session_state["nav_page"] = page
    st.query_params["page"] = page
    st.rerun()


def render_dashboard_overview() -> None:
    user = st.session_state.get("user", {})
    render_banner(
        f"Overview — Welcome back, {user.get('full_name', 'Creator')}",
        "Your workspace summary: digital business cards, dynamic QR codes, quick actions, and live scan analytics.",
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
    qa1, qa2, qa3, qa4, qa5, qa6 = st.columns(6)
    with qa1:
        if st.button("+ Create Card", type="primary", use_container_width=True):
            _nav("Create New Card", clear_editing=True)
    with qa2:
        if st.button("+ Generate QR", use_container_width=True):
            _nav("QR Code Studio")
    with qa3:
        if st.button("My Cards", use_container_width=True):
            _nav("My Business Cards")
    with qa4:
        if st.button("QR Management", use_container_width=True):
            _nav("QR Management")
    with qa5:
        if st.button("Full Analytics", use_container_width=True):
            _nav("Analytics")
    with qa6:
        if st.button("Enquiries", use_container_width=True):
            _nav("Contact Enquiries")

    st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
    col_chart, col_side = st.columns([1.6, 1], gap="medium")

    with col_chart:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### 30-Day Scan Analytics")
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

    # Show user's recent Business Cards & QR Codes directly on Overview
    ok_c, cards = api.request("GET", "/api/cards")
    ok_q, qrs = api.request("GET", "/api/qr")
    cards = cards if (ok_c and isinstance(cards, list)) else []
    qrs = qrs if (ok_q and isinstance(qrs, list)) else []

    col_cards, col_qrs = st.columns(2, gap="medium")
    with col_cards:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Recent Business Cards")
        if not cards:
            st.caption("No business cards created yet.")
        else:
            for card in cards[:4]:
                st.markdown(f"**{card['title']}** · `{card['status']}` · {card['view_count']} views")
                st.caption(f"{card['full_name']} ({card.get('designation') or 'No title'})")
        if st.button("Open All Business Cards", key="ov_all_cards", use_container_width=True):
            _nav("My Business Cards")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_qrs:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Recent QR Codes")
        if not qrs:
            st.caption("No QR codes generated yet.")
        else:
            for qr in qrs[:4]:
                mode = "Dynamic" if qr["is_dynamic"] else "Static"
                st.markdown(f"**{qr['name']}** · `{mode}` · {qr['scan_count']} scans")
                st.caption(f"Type: {qr['qr_type']} · Status: {qr['status']}")
        if st.button("Open QR Management", key="ov_all_qrs", use_container_width=True):
            _nav("QR Management")
        st.markdown("</div>", unsafe_allow_html=True)

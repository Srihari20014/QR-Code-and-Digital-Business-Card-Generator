"""Interactive QR Code Scan Analytics Dashboard."""

import streamlit as st

from frontend.components.charts import (
    build_donut_chart,
    build_heatmap_chart,
    build_scan_trend_chart,
    build_top_qr_bar_chart,
)
from frontend.services.api_client import api
from frontend.styles.theme import render_banner, render_kpi


def render_analytics_view() -> None:
    render_banner(
        "QR & Engagement Analytics",
        "Analyze raw scan requests, likely human visits, device distributions, peak scan hours, and export reports.",
        "Interactive Plotly",
    )

    _, my_qrs = api.request("GET", "/api/qr")
    my_qrs = my_qrs if isinstance(my_qrs, list) else []
    _, my_cards = api.request("GET", "/api/cards")
    my_cards = my_cards if isinstance(my_cards, list) else []

    f1, f2, f3, f4 = st.columns([1, 1.3, 1.3, 1])
    with f1:
        days = st.selectbox("Time Range", [1, 7, 30, 90, 365], index=2, format_func=lambda d: "Today" if d == 1 else f"Last {d} days")
    with f2:
        qr_opts = {"All QR Codes": None} | {q["name"]: q["id"] for q in my_qrs}
        qr_choice = st.selectbox("Filter by QR Code", list(qr_opts.keys()))
        sel_qr_id = qr_opts[qr_choice]
    with f3:
        card_opts = {"All Business Cards": None} | {c["title"]: c["id"] for c in my_cards}
        card_choice = st.selectbox("Filter by Card", list(card_opts.keys()))
        sel_card_id = card_opts[card_choice]
    with f4:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        if st.button("AI Summary", use_container_width=True):
            ok_ai, ai_res = api.request("GET", "/api/ai/analytics-summary", params={"days": days})
            if ok_ai:
                st.session_state["analytics_ai_note"] = ai_res["result"]

    if st.session_state.get("analytics_ai_note"):
        st.info(st.session_state["analytics_ai_note"])

    params = {"days": days}
    if sel_qr_id:
        params["qr_id"] = sel_qr_id
    if sel_card_id:
        params["card_id"] = sel_card_id

    ok_ov, ov = api.request("GET", "/api/analytics/overview", params=params)
    if not ok_ov:
        st.error(ov)
        return

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi("Total Scan Requests", str(ov["total_scan_requests"]), f"Today: {ov['daily_scans_today']}")
    with k2:
        render_kpi("Likely Human Visits", str(ov["likely_human_scans"]), "Bots/previews filtered", "violet")
    with k3:
        render_kpi("Est. Unique Visitors", str(ov["estimated_unique_visitors"]), "Privacy-safe estimate", "navy")
    with k4:
        render_kpi("Avg Daily Scans", str(ov["average_daily_scans"]), f"7d: {ov['weekly_scans']} | 30d: {ov['monthly_scans']}", "emerald")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    # Row 1: Trend + Top QRs
    r1_a, r1_b = st.columns([1.5, 1], gap="medium")
    with r1_a:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Scan Trends (Raw vs. Likely Human)")
        st.plotly_chart(build_scan_trend_chart(ov.get("trends", [])), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with r1_b:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Top Performing QR Codes")
        _, top_q = api.request("GET", "/api/analytics/top-qrs")
        st.plotly_chart(build_top_qr_bar_chart(top_q if isinstance(top_q, list) else []), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Row 2: Device & OS Donuts
    dev_params = {"days": days}
    if sel_qr_id:
        dev_params["qr_id"] = sel_qr_id
    _, dev = api.request("GET", "/api/analytics/devices", params=dev_params)
    _, hm = api.request("GET", "/api/analytics/heatmap", params=dev_params)
    _, geo = api.request("GET", "/api/analytics/geography", params=dev_params)

    r2_a, r2_b, r2_c = st.columns(3, gap="medium")
    with r2_a:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.plotly_chart(build_donut_chart((dev or {}).get("by_device", []), "Device Categories"), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with r2_b:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.plotly_chart(build_donut_chart((dev or {}).get("by_os", []), "Operating Systems"), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)
    with r2_c:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.plotly_chart(build_donut_chart((geo or {}).get("by_country", []), "Approximate Geo (Country)"), use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    # Row 3: Heatmap & Export
    st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
    hm_data = hm or {}
    st.markdown(
        f"##### Peak Scan Activity Heatmap &nbsp; "
        f"(Peak Day: **{hm_data.get('peak_weekday') or 'N/A'}** · "
        f"Peak Hour: **{str(hm_data.get('peak_hour')) + ':00' if hm_data.get('peak_hour') is not None else 'N/A'}** · "
        f"Weekday: **{hm_data.get('weekday_scans', 0)}** | Weekend: **{hm_data.get('weekend_scans', 0)}**)"
    )
    st.plotly_chart(build_heatmap_chart(hm_data.get("cells", [])), use_container_width=True)
    st.markdown("</div>", unsafe_allow_html=True)

    e1, e2 = st.columns(2)
    with e1:
        ok_csv, csv_bytes = api.request("GET", "/api/analytics/export", params={"fmt": "csv", "days": days}, raw_bytes=True)
        if ok_csv:
            st.download_button("Download CSV Report", data=csv_bytes, file_name="qr-analytics.csv", mime="text/csv", use_container_width=True)
    with e2:
        ok_pdf, pdf_bytes = api.request("GET", "/api/analytics/export", params={"fmt": "pdf", "days": days}, raw_bytes=True)
        if ok_pdf:
            st.download_button("Download PDF Report", data=pdf_bytes, file_name="qr-analytics.pdf", mime="application/pdf", use_container_width=True)

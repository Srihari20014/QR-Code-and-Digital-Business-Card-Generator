"""Campaign Management and Contact Enquiry / Lead Management views."""

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.services.api_client import api
from frontend.styles.theme import render_banner


def render_campaigns() -> None:
    render_banner(
        "Campaign Management",
        "Group QR codes into marketing campaigns, compare channel performance, and export campaign reports.",
        "Growth & Events",
    )

    _, my_qrs = api.request("GET", "/api/qr")
    my_qrs = my_qrs if isinstance(my_qrs, list) else []
    qr_map = {f"{q['name']} ({q['qr_type']})": q["id"] for q in my_qrs}

    with st.expander("+ Create New Campaign", expanded=False):
        with st.form("create_campaign_form"):
            name = st.text_input("Campaign Name *", placeholder="Tech Summit 2026")
            category = st.selectbox(
                "Category",
                ["Business networking", "College events", "Product promotions", "Portfolio sharing", "Marketing events", "Conferences"],
            )
            desc = st.text_area("Description")
            chosen_qrs = st.multiselect("Assign QR Codes", list(qr_map.keys()))
            status_val = st.selectbox("Status", ["active", "paused", "completed"])
            submitted = st.form_submit_button("Create Campaign", type="primary")
        if submitted:
            ok, res = api.request(
                "POST",
                "/api/campaigns",
                json={
                    "name": name,
                    "category": category,
                    "description": desc,
                    "status": status_val,
                    "qr_code_ids": [qr_map[k] for k in chosen_qrs],
                },
            )
            if ok:
                st.success("Campaign created!")
                st.rerun()
            else:
                st.error(res)

    ok_c, camps = api.request("GET", "/api/campaigns")
    if not ok_c:
        st.error(camps)
        return

    c_top1, c_top2 = st.columns([1, 1])
    with c_top1:
        ok_exp, csv_b = api.request("GET", "/api/campaigns/export", raw_bytes=True)
        if ok_exp:
            st.download_button("Export Campaign CSV", data=csv_b, file_name="campaigns-report.csv", mime="text/csv")
    with c_top2:
        if st.button("Get AI Campaign Tips"):
            ok_ai, ai_r = api.request("GET", "/api/ai/campaign-suggestions")
            if ok_ai:
                st.info(ai_r["result"])

    if not camps:
        st.info("No campaigns yet. Create one above to organize and compare your QR performance.")
        return

    df = pd.DataFrame([{"Campaign": c["name"], "Scans": c["total_scans"], "Category": c["category"]} for c in camps])
    fig = px.bar(df, x="Campaign", y="Scans", color="Category", color_discrete_sequence=["#2563EB", "#7C3AED", "#111827", "#0EA5E9"])
    fig.update_layout(height=270, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig, use_container_width=True)

    for c in camps:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        col1, col2, col3 = st.columns([2.2, 1, 1.5])
        with col1:
            st.markdown(f"**{c['name']}** &nbsp; <span class='badge badge-{c['status']}'>{c['status'].upper()}</span>", unsafe_allow_html=True)
            st.caption(f"Category: {c['category']} · Linked QRs: {len(c['qr_code_ids'])}")
            if c.get("description"):
                st.write(c["description"])
        with col2:
            st.metric("Total Scans", c["total_scans"])
        with col3:
            b1, b2 = st.columns(2)
            with b1:
                next_status = "paused" if c["status"] == "active" else "active"
                if st.button("Pause" if c["status"] == "active" else "Resume", key=f"cmp_tgl_{c['id']}", use_container_width=True):
                    api.request("PUT", f"/api/campaigns/{c['id']}", json={"status": next_status})
                    st.rerun()
            with b2:
                if st.button("Delete", key=f"cmp_del_{c['id']}", use_container_width=True):
                    api.request("DELETE", f"/api/campaigns/{c['id']}")
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)


def render_leads() -> None:
    render_banner(
        "Contact Enquiries & Leads",
        "Review messages submitted through your public digital business cards and export leads.",
        "Lead Inbox",
    )

    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        search = st.text_input("Search enquiries", placeholder="Visitor name, email, or company")
    with c2:
        status_f = st.selectbox("Status", ["All", "new", "read", "contacted", "archived"])
    with c3:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        ok_exp, csv_b = api.request("GET", "/api/leads/export", raw_bytes=True)
        if ok_exp:
            st.download_button("Export Leads CSV", data=csv_b, file_name="contact-leads.csv", mime="text/csv", use_container_width=True)

    params = {}
    if search.strip():
        params["search"] = search.strip()
    if status_f != "All":
        params["status"] = status_f

    ok, leads = api.request("GET", "/api/leads", params=params)
    if not ok:
        st.error(leads)
        return
    if not leads:
        st.info("No contact enquiries yet. When visitors submit the enquiry form on your public card, they appear here.")
        return

    for ld in leads:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        col_a, col_b = st.columns([2.5, 1.5])
        with col_a:
            st.markdown(f"**{ld['visitor_name']}** ({ld['visitor_email']}) &nbsp; <span class='badge badge-blue'>{ld['status'].upper()}</span>", unsafe_allow_html=True)
            st.caption(f"Company: {ld.get('visitor_company') or 'N/A'} · Phone: {ld.get('visitor_phone') or 'N/A'} · Received: {ld['created_at'][:19]}")
            st.write(ld["message"])
        with col_b:
            new_st = st.selectbox("Update Status", ["new", "read", "contacted", "archived"], index=["new", "read", "contacted", "archived"].index(ld["status"]), key=f"ld_st_{ld['id']}")
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Save", key=f"ld_sv_{ld['id']}", use_container_width=True):
                    api.request("PUT", f"/api/leads/{ld['id']}", json={"status": new_st})
                    st.rerun()
            with b2:
                if st.button("Delete", key=f"ld_dl_{ld['id']}", use_container_width=True):
                    api.request("DELETE", f"/api/leads/{ld['id']}")
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

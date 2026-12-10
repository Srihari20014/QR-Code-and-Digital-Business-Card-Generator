"""Admin & Super Admin Portal: Platform KPIs, User Management, Card/QR Moderation, Audit Logs."""

import pandas as pd
import plotly.express as px
import streamlit as st

from frontend.services.api_client import api
from frontend.styles.theme import render_banner, render_kpi


def render_admin_portal() -> None:
    user = st.session_state.get("user", {})
    role = user.get("role", "user")
    if role not in {"admin", "super_admin"}:
        st.error("Access denied. Administrator privileges required.")
        return

    render_banner(
        "Platform Administration Portal",
        "Monitor platform health, moderate business cards & QR codes, manage users, and inspect audit logs.",
        f"{role.replace('_', ' ').title()}",
    )

    ok_d, dash = api.request("GET", "/api/admin/dashboard")
    if not ok_d:
        st.error(dash)
        return

    k1, k2, k3, k4, k5 = st.columns(5)
    with k1:
        render_kpi("Total Users", str(dash["total_users"]), f"Active: {dash['active_users']}")
    with k2:
        render_kpi("Suspended", str(dash["suspended_users"]), f"New (7d): {dash['new_registrations_7d']}", "violet")
    with k3:
        render_kpi("Business Cards", str(dash["total_cards"]), f"Published: {dash['published_cards']}", "navy")
    with k4:
        render_kpi("Reported Cards", str(dash["reported_cards"]), "Needs review", "emerald")
    with k5:
        render_kpi("QR Scans", str(dash["total_scan_requests"]), f"QRs: {dash['total_qrs']} ({dash['active_qrs']} active)")

    st.markdown("<div style='height:12px'></div>", unsafe_allow_html=True)

    tab_names = ["User Management", "Card Moderation", "QR Moderation", "Platform Analytics", "Audit Logs"]
    if role == "super_admin":
        tab_names.append("Super Admin Controls")
    tabs = st.tabs(tab_names)

    with tabs[0]:
        s_col, st_col = st.columns([2, 1])
        with s_col:
            u_search = st.text_input("Search users", placeholder="Name or email")
        with st_col:
            u_status = st.selectbox("Filter Status", ["All", "active", "inactive", "suspended"])
        params = {}
        if u_search.strip():
            params["search"] = u_search.strip()
        if u_status != "All":
            params["status"] = u_status
        ok_u, users = api.request("GET", "/api/admin/users", params=params)
        if ok_u:
            for u in users:
                st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
                c1, c2 = st.columns([2.2, 1.5])
                with c1:
                    st.markdown(f"**{u['full_name']}** ({u['email']}) · `{u['role']}` · <span class='badge badge-{u['status']}'>{u['status'].upper()}</span>", unsafe_allow_html=True)
                    st.caption(f"Verified: {u['is_email_verified']} · MFA: {u['mfa_enabled']} · Joined: {u['created_at'][:10]}")
                with c2:
                    if u["id"] != user.get("id"):
                        b1, b2 = st.columns(2)
                        with b1:
                            if st.button("Activate", key=f"adm_act_{u['id']}", use_container_width=True):
                                api.request("PUT", f"/api/admin/users/{u['id']}/status", json={"status": "active"})
                                st.rerun()
                        with b2:
                            if st.button("Suspend", key=f"adm_sus_{u['id']}", use_container_width=True):
                                api.request("PUT", f"/api/admin/users/{u['id']}/status", json={"status": "suspended", "reason": "Admin action"})
                                st.rerun()
                        b3, b4 = st.columns(2)
                        with b3:
                            if st.button("Deactivate", key=f"adm_dea_{u['id']}", use_container_width=True):
                                api.request("PUT", f"/api/admin/users/{u['id']}/status", json={"status": "inactive"})
                                st.rerun()
                        with b4:
                            if st.button("Set Premium", key=f"adm_prm_{u['id']}", use_container_width=True):
                                api.request("PUT", f"/api/admin/users/{u['id']}/subscription", json={"plan_name": "premium"})
                                st.toast(f"Upgraded {u['email']} to Premium!")
                st.markdown("</div>", unsafe_allow_html=True)

    with tabs[1]:
        rep_only = st.checkbox("Show reported cards only", value=False)
        ok_c, cards = api.request("GET", "/api/admin/cards", params={"reported_only": rep_only})
        if ok_c:
            for c in cards:
                st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
                col1, col2 = st.columns([2.0, 2.1])
                with col1:
                    flag = " 🚩 REPORTED" if c["is_reported"] else ""
                    st.markdown(f"**{c['title']}** ({c['full_name']}) · `{c['status']}`{flag}")
                    st.caption(f"Slug: `{c['slug']}` · Views: {c['view_count']}")
                with col2:
                    b1, b2, b3 = st.columns(3)
                    with b1:
                        if st.button("Unpublish", key=f"mod_unp_{c['id']}", use_container_width=True):
                            api.request("PUT", f"/api/admin/cards/{c['id']}/moderate", json={"action": "unpublish"})
                            st.rerun()
                    with b2:
                        if st.button("Clear Flag", key=f"mod_clr_{c['id']}", use_container_width=True):
                            api.request("PUT", f"/api/admin/cards/{c['id']}/moderate", json={"action": "clear_report"})
                            st.rerun()
                    with b3:
                        if st.button("Remove", key=f"mod_rem_{c['id']}", use_container_width=True):
                            api.request("PUT", f"/api/admin/cards/{c['id']}/moderate", json={"action": "remove"})
                            st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

    with tabs[2]:
        ok_q, qrs = api.request("GET", "/api/admin/qr")
        if ok_q:
            for q in qrs:
                st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
                col1, col2 = st.columns([2.2, 1.6])
                with col1:
                    st.markdown(f"**{q['name']}** (`{q['qr_type']}`) · `{q['status']}` · Scans: {q['scan_count']}")
                    st.caption(f"Target: {q.get('destination_url') or q['payload_content'][:80]}")
                with col2:
                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button("Disable", key=f"adm_qr_dis_{q['id']}", use_container_width=True):
                            api.request("PUT", f"/api/admin/qr/{q['id']}/status", json={"status": "disabled", "reason": "Admin moderation"})
                            st.rerun()
                    with b2:
                        if st.button("Restore", key=f"adm_qr_act_{q['id']}", use_container_width=True):
                            api.request("PUT", f"/api/admin/qr/{q['id']}/status", json={"status": "active"})
                            st.rerun()
                st.markdown("</div>", unsafe_allow_html=True)

    with tabs[3]:
        ok_pa, pa = api.request("GET", "/api/admin/analytics", params={"days": 14})
        if ok_pa:
            a1, a2 = st.columns(2)
            with a1:
                render_kpi("Daily Active Users (24h)", str(pa["daily_active_users"]), "Logged in within 24 hours", "violet")
            with a2:
                render_kpi("Monthly Active Users (30d)", str(pa["monthly_active_users"]), "Logged in within 30 days", "emerald")

            st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
            df_tr = pd.DataFrame(pa.get("trends", []))
            if not df_tr.empty:
                fig_tr = px.line(
                    df_tr,
                    x="date",
                    y=["registrations", "cards_created", "qrs_created", "scans"],
                    markers=True,
                    color_discrete_sequence=["#111827", "#2563EB", "#7C3AED", "#10B981"],
                    title="14-Day Platform Growth & Scan Activity",
                )
                fig_tr.update_layout(height=300, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                st.plotly_chart(fig_tr, use_container_width=True)

            c_t, c_c = st.columns(2)
            with c_t:
                tpls = pa.get("popular_templates", [])
                if tpls:
                    fig_tpl = px.pie(
                        pd.DataFrame(tpls),
                        names="template_name",
                        values="card_count",
                        hole=0.5,
                        title="Popular Templates",
                        color_discrete_sequence=["#2563EB", "#7C3AED", "#111827", "#0EA5E9", "#10B981"],
                    )
                    fig_tpl.update_layout(height=270, paper_bgcolor="rgba(0,0,0,0)")
                    st.plotly_chart(fig_tpl, use_container_width=True)
            with c_c:
                camps = pa.get("top_campaigns", [])
                if camps:
                    fig_cmp = px.bar(
                        pd.DataFrame(camps),
                        x="campaign_name",
                        y="total_scans",
                        color="category",
                        title="Top Campaign Performance",
                        color_discrete_sequence=["#2563EB", "#7C3AED", "#10B981"],
                    )
                    fig_cmp.update_layout(height=270, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
                    st.plotly_chart(fig_cmp, use_container_width=True)

    with tabs[4]:
        ok_l, logs = api.request("GET", "/api/admin/audit-logs")
        if ok_l and logs:
            df = pd.DataFrame(logs)[["created_at", "actor_user_id", "action", "resource_type", "resource_id", "details", "ip_address"]]
            st.dataframe(df, use_container_width=True, hide_index=True)

    if role == "super_admin":
        with tabs[5]:
            st.subheader("Create Administrator Account")
            with st.form("create_admin_form"):
                a_name = st.text_input("Full Name")
                a_email = st.text_input("Admin Email")
                a_pw = st.text_input("Password", type="password")
                a_role = st.selectbox("Role", ["admin", "super_admin"])
                a_btn = st.form_submit_button("Create Admin", type="primary")
            if a_btn:
                ok_ca, res_ca = api.request("POST", "/api/admin/admins", json={"full_name": a_name, "email": a_email, "password": a_pw, "role": a_role})
                if ok_ca:
                    st.success(f"Created {res_ca['role']} account for {res_ca['email']}")
                else:
                    st.error(res_ca)

"""Main Streamlit Application Entrypoint with Clean Top Navigation Bar."""

import html
from pathlib import Path
import sys

import streamlit as st

# Ensure repository root is importable when launched via `streamlit run frontend/app.py`
ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from frontend.services.api_client import api
from frontend.styles.theme import inject_custom_css
from frontend.views.admin_portal import render_admin_portal
from frontend.views.analytics_view import render_analytics_view
from frontend.views.auth_views import render_auth_views
from frontend.views.campaigns_leads import render_campaigns, render_leads
from frontend.views.cards_studio import render_card_editor, render_my_cards
from frontend.views.dashboard_overview import render_dashboard_overview
from frontend.views.landing import render_landing
from frontend.views.public_portal import render_public_portal
from frontend.views.qr_studio import render_qr_management, render_qr_studio
from frontend.views.settings_views import render_profile_settings, render_security_settings
from frontend.views.templates_downloads import render_downloads_hub, render_templates_gallery

st.set_page_config(
    page_title="QR Code and Digital Business Card Generator",
    page_icon="💠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_custom_css()

# Support direct query params like ?card=<slug> for public viewing
qp_card = st.query_params.get("card")
if qp_card and "public_slug" not in st.session_state:
    st.session_state["public_slug"] = qp_card
    st.session_state["nav_page"] = "Public Card"


def _is_logged_in() -> bool:
    return bool(st.session_state.get("access_token") and st.session_state.get("user"))


def _go(page_name: str, *, clear_editing: bool = False, auth_tab: str | None = None) -> None:
    if clear_editing:
        st.session_state["editing_card_id"] = None
    if auth_tab:
        st.session_state["auth_tab"] = auth_tab
    st.session_state["nav_page"] = page_name
    st.rerun()


def _render_top_navbar() -> None:
    logged_in = _is_logged_in()
    user = st.session_state.get("user", {})
    role = user.get("role", "user")

    if not logged_in:
        c_brand, c_home, c_cards, c_qr, c_pub, c_login, c_signup = st.columns(
            [1.45, 0.85, 0.95, 1.15, 1.2, 0.85, 1.05], gap="small"
        )
        with c_brand:
            if st.button("💠 QR Card", key="top_brand", use_container_width=True):
                _go("Landing")
        with c_home:
            if st.button("Home", key="top_home", use_container_width=True):
                _go("Landing")
        with c_cards:
            with st.popover("Cards", use_container_width=True):
                col1, col2 = st.columns(2)
                with col1:
                    st.caption("DIGITAL CARDS")
                    if st.button("Create Business Card", key="pub_mk_card", use_container_width=True):
                        _go("Auth", auth_tab="register")
                    if st.button("Card Templates", key="pub_tpl", use_container_width=True):
                        _go("Auth", auth_tab="login")
                with col2:
                    st.caption("VISITOR PORTAL")
                    if st.button("Public Card Viewer", key="pub_view", use_container_width=True):
                        _go("Public Card")
        with c_qr:
            with st.popover("QR Studio", use_container_width=True):
                st.caption("STATIC & DYNAMIC QR")
                if st.button("Open QR Code Studio", key="pub_qr_s", use_container_width=True):
                    _go("Auth", auth_tab="register")
                if st.button("Analytics & Campaigns", key="pub_an_c", use_container_width=True):
                    _go("Auth", auth_tab="login")
        with c_pub:
            if st.button("Public Card", key="top_pub_btn", use_container_width=True):
                _go("Public Card")
        with c_login:
            if st.button("Login", key="top_login", use_container_width=True):
                _go("Auth", auth_tab="login")
        with c_signup:
            if st.button("Sign up", key="top_signup", type="primary", use_container_width=True):
                _go("Auth", auth_tab="register")
    else:
        c_brand, c_ov, c_cards, c_qr, c_growth, c_acc, c_user, c_out = st.columns(
            [1.2, 0.9, 0.85, 1.05, 1.05, 1.0, 1.8, 0.85], gap="small"
        )
        with c_brand:
            if st.button("💠 QR Card", key="top_brand_in", use_container_width=True):
                _go("Overview")
        with c_ov:
            if st.button("Overview", key="top_ov", use_container_width=True):
                _go("Overview")
        with c_cards:
            with st.popover("Cards", use_container_width=True):
                col1, col2 = st.columns(2)
                with col1:
                    st.caption("MANAGE CARDS")
                    if st.button("My Business Cards", key="m_my_cards", use_container_width=True):
                        _go("My Business Cards")
                    if st.button("Create New Card", key="m_new_card", use_container_width=True):
                        _go("Create New Card", clear_editing=True)
                with col2:
                    st.caption("DESIGN & PUBLIC")
                    if st.button("Templates Gallery", key="m_tpls", use_container_width=True):
                        _go("Templates")
                    if st.button("Public Card Viewer", key="m_pub_card", use_container_width=True):
                        _go("Public Card")
        with c_qr:
            with st.popover("QR Studio", use_container_width=True):
                col1, col2 = st.columns(2)
                with col1:
                    st.caption("GENERATE")
                    if st.button("QR Code Studio", key="m_qr_studio", use_container_width=True):
                        _go("QR Code Studio")
                with col2:
                    st.caption("MANAGE & EXPORT")
                    if st.button("QR Management", key="m_qr_mgmt", use_container_width=True):
                        _go("QR Management")
                    if st.button("Downloads & Sheets", key="m_dl", use_container_width=True):
                        _go("Downloads")
        with c_growth:
            with st.popover("Analytics", use_container_width=True):
                st.caption("ENGAGEMENT & GROWTH")
                if st.button("Analytics Dashboard", key="m_analytics", use_container_width=True):
                    _go("Analytics")
                if st.button("Campaign Management", key="m_camps", use_container_width=True):
                    _go("Campaign Management")
                if st.button("Contact Enquiries", key="m_leads", use_container_width=True):
                    _go("Contact Enquiries")
        with c_acc:
            acc_label = "Admin" if role in {"admin", "super_admin"} else "Settings"
            with st.popover(acc_label, use_container_width=True):
                st.caption("ACCOUNT")
                if st.button("Profile Settings", key="m_prof", use_container_width=True):
                    _go("Profile Settings")
                if st.button("Security & 2FA", key="m_sec", use_container_width=True):
                    _go("Security Settings")
                if role in {"admin", "super_admin"}:
                    st.divider()
                    st.caption("ADMINISTRATION")
                    if st.button("Admin Portal", key="m_admin", type="primary", use_container_width=True):
                        _go("Admin Portal")
        with c_user:
            first_name = (user.get("full_name") or "User").strip().split()[0]
            safe_name = html.escape(first_name)
            safe_role = html.escape(role.replace("_", " "))
            st.markdown(
                f"<div style='display:flex;justify-content:flex-end;align-items:center;height:38px;width:100%;overflow:hidden;'>"
                f"<span class='nav-user-chip' title='{html.escape(user.get('full_name', ''))}'><span class='nav-user-name'>{safe_name}</span><span class='nav-role-pill'>{safe_role}</span></span>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with c_out:
            if st.button("Logout", key="top_logout", type="primary", use_container_width=True):
                api.request(
                    "POST",
                    "/api/auth/logout",
                    json={"refresh_token": st.session_state.get("refresh_token"), "revoke_all": False},
                )
                st.session_state.clear()
                st.session_state["nav_page"] = "Landing"
                st.rerun()

    st.markdown("<div class='top-nav-divider'></div>", unsafe_allow_html=True)


_render_top_navbar()

page = st.session_state.get("nav_page", "Overview" if _is_logged_in() else "Landing")

if not _is_logged_in() and page not in {"Landing", "Auth", "Public Card"}:
    page = "Landing"

ROUTES = {
    "Landing": render_landing,
    "Auth": render_auth_views,
    "Public Card": render_public_portal,
    "Overview": render_dashboard_overview,
    "My Business Cards": render_my_cards,
    "Create New Card": render_card_editor,
    "QR Code Studio": render_qr_studio,
    "QR Management": render_qr_management,
    "Analytics": render_analytics_view,
    "Campaign Management": render_campaigns,
    "Templates": render_templates_gallery,
    "Downloads": render_downloads_hub,
    "Contact Enquiries": render_leads,
    "Profile Settings": render_profile_settings,
    "Security Settings": render_security_settings,
    "Admin Portal": render_admin_portal,
}

ROUTES.get(page, render_landing)()



import streamlit as st
import requests

BACKEND_URL = "https://myproject-backend.onrender.com"

st.title("My Application")

if st.button("Check Backend Connection"):

    try:
        response = requests.get(
            f"{BACKEND_URL}/"
        )

        if response.status_code == 200:
            st.success("Backend connected successfully!")

            data = response.json()
            st.write(data)

        else:
            st.error("Backend connection failed")

    except requests.exceptions.RequestException as e:
        st.error(f"Connection error: {e}")

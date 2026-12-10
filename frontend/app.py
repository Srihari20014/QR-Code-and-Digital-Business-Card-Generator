"""Main Streamlit Application Entrypoint with Mobile-Friendly Top Navbar, All Features Menu, and Back History."""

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


def _current_page() -> str:
    default = "Overview" if _is_logged_in() else "Landing"
    page_name = st.session_state.get("nav_page", default)
    if not _is_logged_in() and page_name not in {"Landing", "Auth", "Public Card"}:
        return "Landing"
    return page_name


def _go(page_name: str, *, clear_editing: bool = False, auth_tab: str | None = None) -> None:
    cur = _current_page()
    history = list(st.session_state.get("nav_history", []))
    if cur and cur != page_name and (not history or history[-1] != cur):
        history.append(cur)
        st.session_state["nav_history"] = history[-20:]
    if clear_editing:
        st.session_state["editing_card_id"] = None
    if auth_tab:
        st.session_state["auth_tab"] = auth_tab
    st.session_state["nav_page"] = page_name
    st.rerun()


def _go_back() -> None:
    history = list(st.session_state.get("nav_history", []))
    if history:
        prev_page = history.pop()
        st.session_state["nav_history"] = history
        st.session_state["nav_page"] = prev_page
        st.rerun()


def _render_all_features_popover(logged_in: bool, role: str) -> None:
    with st.popover("☰ Features", use_container_width=True):
        if not logged_in:
            st.caption("PUBLIC & ACCOUNT")
            if st.button("Home / All Tools", key="feat_home", use_container_width=True):
                _go("Landing")
            if st.button("Public Card Viewer", key="feat_pub", use_container_width=True):
                _go("Public Card")
            st.divider()
            st.caption("STUDIO FEATURES (SIGN IN REQUIRED)")
            if st.button("Create Digital Business Card", key="feat_mk_card", use_container_width=True):
                _go("Auth", auth_tab="register")
            if st.button("QR Code Studio (Static & Dynamic)", key="feat_qr_s", use_container_width=True):
                _go("Auth", auth_tab="register")
            if st.button("Analytics & Campaigns", key="feat_an", use_container_width=True):
                _go("Auth", auth_tab="login")
            if st.button("Login / Sign up", key="feat_auth", type="primary", use_container_width=True):
                _go("Auth", auth_tab="login")
        else:
            col1, col2 = st.columns(2)
            with col1:
                st.caption("CARDS & OVERVIEW")
                if st.button("Dashboard Overview", key="m_ov", use_container_width=True):
                    _go("Overview")
                if st.button("My Business Cards", key="m_my_cards", use_container_width=True):
                    _go("My Business Cards")
                if st.button("Create New Card", key="m_new_card", use_container_width=True):
                    _go("Create New Card", clear_editing=True)
                if st.button("Templates Gallery", key="m_tpls", use_container_width=True):
                    _go("Templates")
                if st.button("Public Card Viewer", key="m_pub_card", use_container_width=True):
                    _go("Public Card")
                st.divider()
                st.caption("ACCOUNT")
                if st.button("Profile Settings", key="m_prof", use_container_width=True):
                    _go("Profile Settings")
                if st.button("Security & 2FA", key="m_sec", use_container_width=True):
                    _go("Security Settings")
            with col2:
                st.caption("QR STUDIO & EXPORTS")
                if st.button("QR Code Studio", key="m_qr_studio", use_container_width=True):
                    _go("QR Code Studio")
                if st.button("QR Management", key="m_qr_mgmt", use_container_width=True):
                    _go("QR Management")
                if st.button("Downloads & Sheets", key="m_dl", use_container_width=True):
                    _go("Downloads")
                st.divider()
                st.caption("ANALYTICS & GROWTH")
                if st.button("Analytics Dashboard", key="m_analytics", use_container_width=True):
                    _go("Analytics")
                if st.button("Campaign Management", key="m_camps", use_container_width=True):
                    _go("Campaign Management")
                if st.button("Contact Enquiries", key="m_leads", use_container_width=True):
                    _go("Contact Enquiries")
                if role in {"admin", "super_admin"}:
                    st.divider()
                    st.caption("ADMINISTRATION")
                    if st.button("Admin Portal", key="m_admin", type="primary", use_container_width=True):
                        _go("Admin Portal")


def _render_top_navbar() -> None:
    logged_in = _is_logged_in()
    user = st.session_state.get("user", {})
    role = user.get("role", "user")
    cur_page = _current_page()
    show_back = bool(st.session_state.get("nav_history")) and cur_page not in {"Landing", "Auth"}

    if not logged_in:
        if show_back:
            c_brand, c_back, c_feat, c_login, c_signup = st.columns(
                [1.6, 1.0, 1.5, 1.0, 1.1], gap="small"
            )
            with c_back:
                if st.button("← Back", key="top_back", use_container_width=True):
                    _go_back()
        else:
            c_brand, c_feat, c_login, c_signup = st.columns(
                [1.8, 1.6, 1.0, 1.15], gap="small"
            )
        with c_brand:
            if st.button("💠 QR Card", key="top_brand", use_container_width=True):
                _go("Landing")
        with c_feat:
            _render_all_features_popover(False, role)
        with c_login:
            if st.button("Login", key="top_login", use_container_width=True):
                _go("Auth", auth_tab="login")
        with c_signup:
            if st.button("Sign up", key="top_signup", type="primary", use_container_width=True):
                _go("Auth", auth_tab="register")
    else:
        if show_back:
            c_brand, c_back, c_feat, c_ov, c_user, c_out = st.columns(
                [1.3, 0.9, 1.3, 1.0, 2.0, 0.9], gap="small"
            )
            with c_back:
                if st.button("← Back", key="top_back_in", use_container_width=True):
                    _go_back()
        else:
            c_brand, c_feat, c_ov, c_user, c_out = st.columns(
                [1.45, 1.45, 1.1, 2.1, 0.95], gap="small"
            )
        with c_brand:
            if st.button("💠 QR Card", key="top_brand_in", use_container_width=True):
                _go("Overview")
        with c_feat:
            _render_all_features_popover(True, role)
        with c_ov:
            home_label = "Admin" if role in {"admin", "super_admin"} else "Overview"
            home_target = "Admin Portal" if role in {"admin", "super_admin"} else "Overview"
            if st.button(home_label, key="top_ov", use_container_width=True):
                _go(home_target)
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

page = _current_page()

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

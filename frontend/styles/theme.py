"""Clean SaaS Cobalt & Violet Studio theme with Top Navigation Bar and Hero Background."""

import base64
from pathlib import Path

import streamlit as st

_ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"


@st.cache_data
def _load_bg_data_uri() -> str:
    img_path = _ASSETS_DIR / "home_bg.png"
    if img_path.exists():
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    return ""


def inject_custom_css() -> None:
    bg_uri = _load_bg_data_uri()
    banner_bg = (
        f"linear-gradient(90deg, rgba(15, 23, 42, 0.72) 0%, rgba(15, 23, 42, 0.45) 55%, rgba(30, 27, 75, 0.25) 100%), url('{bg_uri}')"
        if bg_uri
        else "linear-gradient(135deg, #111827 0%, #1E293B 55%, #312E81 100%)"
    )
    app_bg = (
        f"linear-gradient(180deg, rgba(248, 250, 252, 0.90) 0%, rgba(241, 245, 249, 0.94) 100%), url('{bg_uri}')"
        if bg_uri
        else "#F8FAFC"
    )
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

        html, body, [class*="css"], .stApp {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background: __APP_BG__;
            background-size: cover;
            background-attachment: fixed;
            background-position: center;
            color: #111827;
        }

        /* Hide default Streamlit sidebar & header overlay so Top Navbar clicks are never intercepted */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"],
        div[data-testid="stToolbar"],
        section[data-testid="stSidebar"],
        div[data-testid="collapsedControl"] {
            display: none !important;
        }

        .block-container {
            padding-top: 1.1rem !important;
            padding-bottom: 2.5rem !important;
            max-width: 1280px !important;
        }

        /* Top Navbar Bar Container */
        .top-nav-divider {
            height: 1px;
            background: #E5E7EB;
            margin: 8px 0 22px 0;
        }

        /* Style popover trigger buttons and nav buttons in the top row cleanly */
        div[data-testid="stHorizontalBlock"]:first-of-type .stButton > button,
        div[data-testid="stHorizontalBlock"]:first-of-type div[data-testid="stPopover"] button {
            background: transparent !important;
            border: 1px solid transparent !important;
            color: #111827 !important;
            font-weight: 600 !important;
            font-size: 13px !important;
            letter-spacing: 0.01em;
            border-radius: 10px !important;
            padding: 0.4rem 0.45rem !important;
            box-shadow: none !important;
            white-space: nowrap !important;
            min-width: 0 !important;
        }
        div[data-testid="stHorizontalBlock"]:first-of-type .stButton > button:hover,
        div[data-testid="stHorizontalBlock"]:first-of-type div[data-testid="stPopover"] button:hover {
            background: #EFF6FF !important;
            color: #2563EB !important;
        }

        /* Keep primary CTA button (Sign up / Brand / Logout accent) crisp */
        div[data-testid="stHorizontalBlock"]:first-of-type .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #2563EB, #7C3AED) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 10px !important;
            padding: 0.42rem 0.75rem !important;
        }
        div[data-testid="stHorizontalBlock"]:first-of-type .stButton > button[kind="primary"]:hover {
            opacity: 0.94;
            color: #FFFFFF !important;
        }

        /* Features Dropdown Drawer (compact floating box, left-aligned items) */
        .st-key-features_drawer_hover,
        .st-key-features_drawer_pinned {
            background: #FFFFFF !important;
            border: 1px solid #E5E7EB !important;
            border-radius: 14px !important;
            padding: 12px 16px !important;
            box-shadow: 0 14px 34px rgba(17, 24, 39, 0.13) !important;
            margin-top: 4px !important;
            max-width: 740px !important;
        }
        .st-key-features_drawer_hover div[data-testid="stVerticalBlock"],
        .st-key-features_drawer_pinned div[data-testid="stVerticalBlock"] {
            gap: 0.2rem !important;
        }
        .st-key-features_drawer_hover .stButton > button,
        .st-key-features_drawer_pinned .stButton > button {
            background: transparent !important;
            border: 1px solid transparent !important;
            box-shadow: none !important;
            justify-content: flex-start !important;
            text-align: left !important;
            padding: 0.24rem 0.45rem !important;
            min-height: 1.85rem !important;
            font-size: 13px !important;
            color: #111827 !important;
            font-weight: 500 !important;
            border-radius: 7px !important;
        }
        .st-key-features_drawer_hover .stButton > button > div,
        .st-key-features_drawer_pinned .stButton > button > div,
        .st-key-features_drawer_hover .stButton > button p,
        .st-key-features_drawer_pinned .stButton > button p {
            width: 100% !important;
            text-align: left !important;
            justify-content: flex-start !important;
            font-size: 13px !important;
        }
        .st-key-features_drawer_hover .stButton > button:hover,
        .st-key-features_drawer_pinned .stButton > button:hover {
            background: #EFF6FF !important;
            color: #2563EB !important;
        }
        .st-key-features_drawer_hover {
            display: none !important;
        }
        @media (min-width: 769px) and (hover: hover) and (pointer: fine) {
            .st-key-top_nav_shell {
                position: relative !important;
                overflow: visible !important;
                z-index: 999 !important;
            }
            .st-key-top_features_btn,
            .st-key-top_features_btn_in {
                padding-bottom: 14px !important;
                margin-bottom: -14px !important;
            }
            .st-key-features_drawer_hover {
                display: none !important;
                position: absolute !important;
                top: 46px !important;
                left: 14% !important;
                right: auto !important;
                width: min(740px, 84vw) !important;
                z-index: 1000 !important;
            }
            .st-key-top_nav_shell:has(.st-key-top_features_btn:hover) .st-key-features_drawer_hover,
            .st-key-top_nav_shell:has(.st-key-top_features_btn_in:hover) .st-key-features_drawer_hover,
            .st-key-features_drawer_hover:hover {
                display: flex !important;
            }
        }

        /* Keep top navbar compact & horizontal even on mobile screens */
        @media (max-width: 768px) {
            .block-container {
                padding-top: 0.7rem !important;
                padding-left: 0.85rem !important;
                padding-right: 0.85rem !important;
            }
            div[data-testid="stHorizontalBlock"]:first-of-type {
                flex-direction: row !important;
                flex-wrap: wrap !important;
                align-items: center !important;
                gap: 6px !important;
            }
            div[data-testid="stHorizontalBlock"]:first-of-type > div[data-testid="stColumn"] {
                width: auto !important;
                min-width: 0 !important;
                flex: 1 1 auto !important;
            }
            div[data-testid="stHorizontalBlock"]:first-of-type .stButton > button,
            div[data-testid="stHorizontalBlock"]:first-of-type div[data-testid="stPopover"] button {
                font-size: 12.5px !important;
                padding: 0.36rem 0.55rem !important;
            }
        }

        /* High-contrast user chip constrained cleanly inside its column */
        .nav-user-chip {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            max-width: 100%;
            overflow: hidden;
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 999px;
            padding: 4px 10px;
            font-size: 12px;
            font-weight: 600;
            color: #111827;
            box-sizing: border-box;
        }
        .nav-user-name {
            overflow: hidden;
            text-overflow: ellipsis;
            white-space: nowrap;
            min-width: 0;
        }
        .nav-role-pill {
            background: #EDE9FE;
            color: #5B21B6;
            padding: 2px 7px;
            border-radius: 999px;
            font-size: 10.5px;
            font-weight: 700;
            text-transform: uppercase;
            flex-shrink: 0;
        }

        /* Unique Studio Header Banner */
        .studio-banner {
            background-image: __BANNER_BG__;
            background-size: cover;
            background-position: center;
            color: #FFFFFF;
            padding: 24px 28px;
            border-radius: 18px;
            margin-bottom: 20px;
            box-shadow: 0 12px 32px rgba(17, 24, 39, 0.14);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 12px;
        }
        .hero-bg-banner {
            background-image: __BANNER_BG__;
            background-size: cover;
            background-position: center;
            color: #FFFFFF;
            padding: 38px 28px;
            border-radius: 22px;
            margin: 6px auto 22px auto;
            text-align: center;
            box-shadow: 0 16px 38px rgba(17, 24, 39, 0.16);
        }
        .hero-bg-banner h1 {
            font-size: 34px;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: #FFFFFF;
            margin: 0 0 10px 0;
            line-height: 1.18;
        }
        .hero-bg-banner p {
            font-size: 16px;
            color: #E2E8F0;
            line-height: 1.55;
            max-width: 720px;
            margin: 0 auto;
        }
        .studio-banner h1 {
            margin: 0;
            font-size: 24px;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: #FFFFFF;
        }
        .studio-banner p {
            margin: 4px 0 0;
            font-size: 13.5px;
            color: #CBD5E1;
        }
        .studio-pill {
            background: linear-gradient(135deg, #2563EB, #7C3AED);
            color: #FFFFFF;
            padding: 6px 14px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 600;
        }

        /* Landing Hero & Tool Grid (iLovePDF-inspired clean hub) */
        .hero-center {
            text-align: center;
            max-width: 780px;
            margin: 10px auto 24px auto;
        }
        .hero-center h1 {
            font-size: 36px;
            font-weight: 800;
            letter-spacing: -0.03em;
            color: #111827;
            margin: 0 0 10px 0;
            line-height: 1.18;
        }
        .hero-center p {
            font-size: 16px;
            color: #4B5563;
            line-height: 1.55;
            margin: 0;
        }
        .tool-tile {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 16px;
            padding: 18px;
            min-height: 154px;
            box-shadow: 0 4px 14px rgba(17, 24, 39, 0.04);
            margin-bottom: 10px;
        }
        .tool-icon {
            width: 40px;
            height: 40px;
            border-radius: 10px;
            display: inline-flex;
            align-items: center;
            justify-content: center;
            font-size: 19px;
            font-weight: 700;
            margin-bottom: 10px;
        }
        .tool-title {
            font-size: 15.5px;
            font-weight: 700;
            color: #111827;
            margin-bottom: 4px;
        }
        .tool-desc {
            font-size: 13px;
            color: #6B7280;
            line-height: 1.45;
        }

        /* Clean KPI Metric Cards */
        .kpi-card {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-top: 3px solid #2563EB;
            border-radius: 14px;
            padding: 16px 18px;
            box-shadow: 0 4px 14px rgba(17, 24, 39, 0.04);
        }
        .kpi-card.violet { border-top-color: #7C3AED; }
        .kpi-card.navy { border-top-color: #111827; }
        .kpi-card.emerald { border-top-color: #10B981; }
        .kpi-label {
            font-size: 12px;
            font-weight: 600;
            color: #6B7280;
            text-transform: uppercase;
            letter-spacing: 0.04em;
        }
        .kpi-value {
            font-size: 26px;
            font-weight: 800;
            color: #111827;
            margin-top: 4px;
            line-height: 1.15;
        }
        .kpi-sub {
            font-size: 12px;
            color: #6B7280;
            margin-top: 4px;
        }

        /* Clean Panel Cards */
        .surface-panel {
            background: #FFFFFF;
            border: 1px solid #E5E7EB;
            border-radius: 16px;
            padding: 20px;
            box-shadow: 0 4px 16px rgba(17, 24, 39, 0.04);
            margin-bottom: 14px;
        }

        /* Status Badges */
        .badge {
            display: inline-block;
            padding: 3px 10px;
            border-radius: 999px;
            font-size: 11.5px;
            font-weight: 600;
        }
        .badge-published, .badge-active { background: #DCFCE7; color: #166534; }
        .badge-draft, .badge-paused { background: #FEF3C7; color: #92400E; }
        .badge-inactive, .badge-expired, .badge-suspended { background: #FEE2E2; color: #991B1B; }
        .badge-blue { background: #DBEAFE; color: #1E40AF; }
        .badge-purple { background: #EDE9FE; color: #5B21B6; }

        /* Primary & Secondary buttons */
        .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #2563EB, #7C3AED) !important;
            border: none !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
            font-weight: 600 !important;
        }
        .stButton > button:not([kind="primary"]) {
            background-color: #FFFFFF !important;
            border: 1px solid #CBD5E1 !important;
            color: #111827 !important;
            border-radius: 10px !important;
            font-weight: 500 !important;
            box-shadow: 0 1px 3px rgba(17, 24, 39, 0.05) !important;
        }
        .stButton > button:not([kind="primary"]):hover {
            border-color: #2563EB !important;
            color: #2563EB !important;
            background-color: #F8FAFC !important;
        }

        /* Phone Mockup Frame for Live Card Preview */
        .phone-shell {
            max-width: 340px;
            margin: 0 auto;
            border: 10px solid #111827;
            border-radius: 34px;
            overflow: hidden;
            box-shadow: 0 22px 45px rgba(17, 24, 39, 0.16);
            background: #FFFFFF;
        }
        .phone-notch {
            height: 20px;
            background: #111827;
            display: flex;
            justify-content: center;
            align-items: center;
        }
        .phone-notch-pill {
            width: 72px;
            height: 6px;
            background: #374151;
            border-radius: 999px;
        }
        </style>
        """.replace("__BANNER_BG__", banner_bg).replace("__APP_BG__", app_bg),
        unsafe_allow_html=True,
    )


def render_banner(title: str, subtitle: str, badge_text: str = "Studio") -> None:
    st.markdown(
        "".join([
            '<div class="studio-banner">',
            f'<div><h1>{title}</h1><p>{subtitle}</p></div>',
            f'<span class="studio-pill">{badge_text}</span>',
            '</div>',
        ]),
        unsafe_allow_html=True,
    )


def render_kpi(label: str, value: str, sub: str = "", variant: str = "") -> None:
    st.markdown(
        "".join([
            f'<div class="kpi-card {variant}">',
            f'<div class="kpi-label">{label}</div>',
            f'<div class="kpi-value">{value}</div>',
            f'<div class="kpi-sub">{sub}</div>',
            '</div>',
        ]),
        unsafe_allow_html=True,
    )

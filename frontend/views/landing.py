"""Clean iLovePDF-inspired Landing Tool Hub & Public Card Lookup."""

import streamlit as st

from frontend.components.card_preview import render_live_card_preview

TOOLS = [
    {
        "title": "Digital Business Card",
        "desc": "Build responsive, customizable digital cards with live mobile preview and vCard download.",
        "cat": "Business Cards",
        "icon": "🪪",
        "bg": "#DBEAFE",
        "fg": "#1D4ED8",
        "page": "Create New Card",
        "auth_req": True,
    },
    {
        "title": "Dynamic QR Studio",
        "desc": "Create trackable QR codes whose destination can change anytime without reprinting.",
        "cat": "QR Studio",
        "icon": "💠",
        "bg": "#EDE9FE",
        "fg": "#6D28D9",
        "page": "QR Code Studio",
        "auth_req": True,
    },
    {
        "title": "Static & Custom QR",
        "desc": "Generate vCard, Wi-Fi, WhatsApp, Email, Location, and branded logo QR codes in PNG/SVG/PDF.",
        "cat": "QR Studio",
        "icon": "📱",
        "bg": "#DCFCE7",
        "fg": "#15803D",
        "page": "QR Code Studio",
        "auth_req": True,
    },
    {
        "title": "Scan Analytics",
        "desc": "Track raw requests, likely human visits, devices, and peak scan heatmaps in real time.",
        "cat": "Analytics & Growth",
        "icon": "📊",
        "bg": "#FEF3C7",
        "fg": "#B45309",
        "page": "Analytics",
        "auth_req": True,
    },
    {
        "title": "Templates Gallery",
        "desc": "Start fast with Minimal, Corporate Navy, Creative Violet, and Student Portfolio themes.",
        "cat": "Business Cards",
        "icon": "🎨",
        "bg": "#FCE7F3",
        "fg": "#BE185D",
        "page": "Templates",
        "auth_req": True,
    },
    {
        "title": "Campaign Manager",
        "desc": "Group QR codes by conference or promotion and compare scan performance side by side.",
        "cat": "Analytics & Growth",
        "icon": "🚀",
        "bg": "#E0E7FF",
        "fg": "#3730A3",
        "page": "Campaign Management",
        "auth_req": True,
    },
    {
        "title": "Lead & Enquiry Inbox",
        "desc": "Capture visitor enquiries directly from your public card and export contact leads to CSV.",
        "cat": "Analytics & Growth",
        "icon": "📥",
        "bg": "#CCFBF1",
        "fg": "#0F766E",
        "page": "Contact Enquiries",
        "auth_req": True,
    },
    {
        "title": "Public Card Lookup",
        "desc": "Open any published digital business card by slug, save its .vcf contact, or send an enquiry.",
        "cat": "Public Access",
        "icon": "🌐",
        "bg": "#F3F4F6",
        "fg": "#111827",
        "page": "Public Card",
        "auth_req": False,
    },
]


def _goto_from_home(page_name: str, auth_tab: str | None = None) -> None:
    hist = list(st.session_state.get("nav_history", []))
    if not hist or hist[-1] != "Landing":
        hist.append("Landing")
        st.session_state["nav_history"] = hist[-20:]
    if auth_tab:
        st.session_state["auth_tab"] = auth_tab
    st.session_state["show_features_menu"] = False
    st.session_state["nav_page"] = page_name
    st.query_params["page"] = page_name
    st.rerun()


def render_landing() -> None:
    st.markdown(
        "".join([
            '<div class="hero-bg-banner">',
            '<h1>QR Code &amp; Digital Business Card Generator</h1>',
            '<p>Share your professional identity in a single scan. Design mobile-ready digital business cards, ',
            'create static &amp; trackable dynamic QR codes, manage marketing campaigns, capture visitor enquiries, ',
            'and inspect real-time scan analytics — all in one unified workspace.</p>',
            '</div>',
        ]),
        unsafe_allow_html=True,
    )

    filter_cat = st.radio(
        "Filter Tools",
        ["All", "Business Cards", "QR Studio", "Analytics & Growth", "Public Access"],
        horizontal=True,
        label_visibility="collapsed",
    )

    filtered = TOOLS if filter_cat == "All" else [t for t in TOOLS if t["cat"] == filter_cat]

    for row_start in range(0, len(filtered), 4):
        cols = st.columns(4, gap="medium")
        for idx, tool in enumerate(filtered[row_start : row_start + 4]):
            with cols[idx]:
                st.markdown(
                    "".join([
                        '<div class="tool-tile">',
                        f'<div class="tool-icon" style="background:{tool["bg"]};color:{tool["fg"]};">{tool["icon"]}</div>',
                        f'<div class="tool-title">{tool["title"]}</div>',
                        f'<div class="tool-desc">{tool["desc"]}</div>',
                        '</div>',
                    ]),
                    unsafe_allow_html=True,
                )
                if st.button(f"Open {tool['title']}", key=f"tool_{tool['title']}", use_container_width=True):
                    if tool["auth_req"] and not st.session_state.get("access_token"):
                        _goto_from_home("Auth", auth_tab="register")
                    else:
                        _goto_from_home(tool["page"])

    st.markdown("<div style='height:18px'></div>", unsafe_allow_html=True)

    col_lookup, col_preview = st.columns([1.25, 1], gap="large")
    with col_lookup:
        if st.session_state.get("access_token"):
            st.subheader("Jump Back Into Your Workspace")
            st.write(
                "You are signed in. Open your Overview dashboard to check real-time scan metrics, "
                "manage business cards, or look up any published card below."
            )
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Open Overview Dashboard", type="primary", use_container_width=True):
                    _goto_from_home("Overview")
            with b2:
                if st.button("+ Create Business Card", use_container_width=True):
                    st.session_state["editing_card_id"] = None
                    _goto_from_home("Create New Card")
        else:
            st.subheader("Get Started or View a Public Card")
            st.write(
                "Sign up for a free studio account to publish digital business cards and track dynamic QR scans, "
                "or look up any published card instantly below."
            )
            b1, b2 = st.columns(2)
            with b1:
                if st.button("Sign up Free", type="primary", use_container_width=True):
                    _goto_from_home("Auth", auth_tab="register")
            with b2:
                if st.button("Login to Studio", use_container_width=True):
                    _goto_from_home("Auth", auth_tab="login")

        st.divider()
        slug = st.text_input("Open Published Card by Slug", placeholder="Enter public card slug")
        if st.button("View Public Card") and slug.strip():
            st.session_state["public_slug"] = slug.strip()
            _goto_from_home("Public Card")

    with col_preview:
        sample_card = {
            "full_name": "Alex Morgan",
            "designation": "Principal Product Architect",
            "company": "Studio Cobalt Labs",
            "bio": "Designing scalable cloud tools and seamless mobile experiences. Scan or tap to save my contact.",
            "background_color": "#FFFFFF",
            "accent_color": "#2563EB",
            "text_color": "#111827",
            "button_color": "#2563EB",
            "font_family": "Inter",
            "layout_style": "centered",
            "mobile_number": "+1 555-0192",
            "email": "alex@example.com",
            "website": "https://example.com",
            "social_links": [
                {"platform": "LinkedIn", "label": "LinkedIn"},
                {"platform": "GitHub", "label": "GitHub"},
                {"platform": "Portfolio", "label": "Portfolio"},
            ],
        }
        render_live_card_preview(sample_card)

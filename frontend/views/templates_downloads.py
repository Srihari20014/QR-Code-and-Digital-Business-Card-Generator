"""Templates Gallery and Downloads / Personal Data Export views."""

import json
import streamlit as st

from frontend.components.card_preview import render_live_card_preview
from frontend.services.api_client import api
from frontend.styles.theme import render_banner


def render_templates_gallery() -> None:
    render_banner(
        "Card Templates Gallery",
        "Choose from modern, corporate, creative, and student templates to launch a polished card fast.",
        "Design System",
    )

    ok, templates = api.request("GET", "/api/templates")
    if not ok:
        st.error(templates)
        return

    cols = st.columns(3, gap="medium")
    for idx, tpl in enumerate(templates):
        with cols[idx % 3]:
            st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
            st.markdown(f"**{tpl['name']}** &nbsp; <span class='badge badge-purple'>{tpl['category']}</span>", unsafe_allow_html=True)
            st.caption(tpl["description"])
            sample = {
                "full_name": "Jordan Taylor",
                "designation": f"{tpl['category'].title()} Profile",
                "company": "Studio Demo",
                "background_color": tpl["background_color"],
                "accent_color": tpl["accent_color"],
                "text_color": tpl["text_color"],
                "button_color": tpl["button_color"],
                "font_family": tpl["font_family"],
                "layout_style": tpl["layout_style"],
            }
            render_live_card_preview(sample)
            if st.button(f"Use {tpl['name']}", key=f"use_tpl_{tpl['id']}", type="primary", use_container_width=True):
                st.session_state["editing_card_id"] = None
                st.session_state["preselected_template_id"] = tpl["id"]
                st.session_state["nav_page"] = "Create New Card"
                st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)


def render_downloads_hub() -> None:
    render_banner(
        "Downloads & Data Export",
        "Export high-resolution QR codes, print-ready PDF sheets, analytics reports, and your personal account archive.",
        "Export Hub",
    )

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Printable QR Code Sheet (A4 PDF)")
        st.caption("Generates an A4 grid containing up to 18 of your active QR codes ready for printing.")
        ok_s, pdf_b = api.request("GET", "/api/qr/print-sheet", raw_bytes=True)
        if ok_s:
            st.download_button("Download QR Print Sheet PDF", data=pdf_b, file_name="qr-print-sheet.pdf", mime="application/pdf", type="primary", use_container_width=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Personal Account Data Export (JSON)")
        st.caption("Download a complete copy of your profile, business cards, QR codes, campaigns, and leads.")
        ok_e, exp_json = api.request("GET", "/api/users/me/export")
        if ok_e:
            st.download_button(
                "Download My Data (.json)",
                data=json.dumps(exp_json, indent=2).encode("utf-8"),
                file_name="my-qr-card-data.json",
                mime="application/json",
                use_container_width=True,
            )
        st.markdown("</div>", unsafe_allow_html=True)

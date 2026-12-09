"""Public Visitor Portal inside Streamlit (plus direct mobile-ready /c/{slug} link)."""

import streamlit as st

from frontend.components.card_preview import render_live_card_preview
from frontend.services.api_client import BACKEND_URL, api
from frontend.styles.theme import render_banner


def render_public_portal() -> None:
    render_banner(
        "Public Digital Business Card",
        "View a published card, save contact (.vcf), or submit an enquiry without signing in.",
        "Public Visitor Portal",
    )

    col_in, col_pw = st.columns([2, 1])
    with col_in:
        slug = st.text_input("Card Public Slug", value=st.session_state.get("public_slug", ""), placeholder="Enter card slug")
    with col_pw:
        pw = st.text_input("Access Password (if protected)", type="password")

    if not slug.strip():
        st.info("Enter a published card slug above, or open the standalone mobile URL `/c/{slug}` directly.")
        return

    params = {"password": pw} if pw else {}
    ok, card = api.request("GET", f"/api/public/cards/{slug.strip()}", params=params, auth=False)
    if not ok:
        st.error(card)
        return

    c_prev, c_act = st.columns([1, 1.2], gap="large")
    with c_prev:
        render_live_card_preview(card)
        st.caption(f"Standalone Mobile Card URL: `{BACKEND_URL}/c/{card['slug']}`")

    with c_act:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Visitor Quick Actions")
        ok_vcf, vcf_bytes = api.request("GET", f"/api/public/cards/{card['slug']}/vcard", params=params, auth=False, raw_bytes=True)
        if ok_vcf:
            st.download_button("Save Contact (.vcf)", data=vcf_bytes, file_name=f"{card['slug']}.vcf", mime="text/vcard", type="primary", use_container_width=True)

        if card.get("allow_enquiries"):
            st.divider()
            st.markdown("##### Send an Enquiry")
            with st.form("public_enquiry_form"):
                vn = st.text_input("Your Name *")
                ve = st.text_input("Your Email *")
                vp = st.text_input("Phone (optional)")
                vc = st.text_input("Company (optional)")
                vm = st.text_area("Message *")
                consent = st.checkbox("I consent to share these details for follow-up.", value=True)
                send_btn = st.form_submit_button("Send Enquiry", type="primary")
            if send_btn:
                ok_e, res_e = api.request(
                    "POST",
                    f"/api/public/cards/{card['slug']}/enquiries",
                    json={
                        "visitor_name": vn,
                        "visitor_email": ve,
                        "visitor_phone": vp or None,
                        "visitor_company": vc or None,
                        "message": vm,
                        "consent_given": consent,
                    },
                    auth=False,
                )
                if ok_e:
                    st.success("Enquiry sent to the card owner!")
                else:
                    st.error(res_e)
        st.markdown("</div>", unsafe_allow_html=True)

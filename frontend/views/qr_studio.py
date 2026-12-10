"""QR Code Studio (all 10 types, static & dynamic, styling, bulk) & QR Management."""

from datetime import datetime, timezone
import io

import qrcode
import streamlit as st

from frontend.services.api_client import BACKEND_URL, api
from frontend.styles.theme import render_banner


def _live_preview_png(data: str, fg: str, bg: str) -> bytes:
    qr_obj = qrcode.QRCode(box_size=8, border=2)
    qr_obj.add_data(data or "https://example.com")
    qr_obj.make(fit=True)
    img = qr_obj.make_image(fill_color=fg, back_color=bg).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_qr_studio() -> None:
    render_banner(
        "QR Code Studio",
        "Generate static or dynamic trackable QR codes with custom colors, patterns, logos, and print-ready exports.",
        "10 QR Types",
    )

    _, my_cards = api.request("GET", "/api/cards")
    my_cards = my_cards if isinstance(my_cards, list) else []

    tab_single, tab_bulk = st.tabs(["Single QR Generator", "Bulk QR Generator"])

    with tab_single:
        col_cfg, col_prev = st.columns([1.4, 1], gap="large")
        with col_cfg:
            qr_type = st.selectbox(
                "QR Code Type",
                ["business_card", "url", "vcard", "email", "phone", "whatsapp", "wifi", "location", "social", "text"],
                format_func=lambda x: x.replace("_", " ").title(),
            )
            name = st.text_input("QR Name *", placeholder="Conference Networking QR")
            c_cat, c_dyn = st.columns(2)
            with c_cat:
                category = st.text_input("Category", value="Networking")
            with c_dyn:
                supports_dynamic = qr_type in {"business_card", "url", "social", "whatsapp", "location"}
                is_dynamic = st.toggle(
                    "Dynamic QR (Trackable & Editable)",
                    value=supports_dynamic,
                    disabled=not supports_dynamic,
                    help="Dynamic QRs route through /r/{slug} so scans are tracked and destinations can change anytime.",
                )

            card_id = None
            destination_url = None
            structured = {}

            if qr_type == "business_card":
                if not my_cards:
                    st.warning("Create a business card first to link a Business Card QR.")
                else:
                    card_labels = {f"{c['title']} ({c['full_name']})": c for c in my_cards}
                    chosen = st.selectbox("Select Business Card *", list(card_labels.keys()))
                    chosen_card = card_labels[chosen]
                    card_id = chosen_card["id"]
                    if chosen_card.get("status") != "published":
                        st.warning(f"Note: '{chosen_card['title']}' is currently `{chosen_card.get('status')}`. Publish it so visitors can view it when scanning.")
            elif qr_type in {"url", "social"}:
                destination_url = st.text_input("Destination URL *", placeholder="https://yourwebsite.com")
            elif qr_type == "vcard":
                structured["full_name"] = st.text_input("Contact Full Name *")
                structured["company"] = st.text_input("Company")
                structured["phone"] = st.text_input("Phone")
                structured["email"] = st.text_input("Email")
            elif qr_type == "email":
                structured["email"] = st.text_input("Recipient Email *")
                structured["subject"] = st.text_input("Subject")
                structured["body"] = st.text_area("Message Body")
            elif qr_type == "phone":
                structured["phone"] = st.text_input("Phone Number *", placeholder="+15551234567")
            elif qr_type == "whatsapp":
                structured["phone"] = st.text_input("WhatsApp Number *", placeholder="15551234567")
                structured["message"] = st.text_input("Pre-filled Message", placeholder="Hi! I scanned your QR code.")
            elif qr_type == "wifi":
                structured["ssid"] = st.text_input("Network Name (SSID) *")
                structured["encryption"] = st.selectbox("Security", ["WPA", "WEP", "nopass"])
                structured["password"] = st.text_input("Wi-Fi Password", type="password")
            elif qr_type == "location":
                l1, l2 = st.columns(2)
                with l1:
                    structured["latitude"] = st.text_input("Latitude *", placeholder="37.7749")
                with l2:
                    structured["longitude"] = st.text_input("Longitude *", placeholder="-122.4194")
            else:
                structured["text"] = st.text_area("Plain Text Content *")

            st.markdown("##### Visual Customization")
            s1, s2, s3 = st.columns(3)
            with s1:
                fg_color = st.color_picker("Foreground", value="#111827")
                bg_color = st.color_picker("Background", value="#FFFFFF")
            with s2:
                pattern_style = st.selectbox("Pattern Style", ["square", "rounded", "dots"])
                ec_level = st.selectbox("Error Correction", ["M", "H", "Q", "L"])
            with s3:
                frame_style = st.selectbox("Frame", ["none", "badge", "banner"])
                frame_label = st.text_input("Frame Label", value="SCAN ME")

            o1, o2 = st.columns(2)
            with o1:
                use_exp = st.checkbox("Set Expiration Date")
                expires_at = None
                if use_exp:
                    exp_d = st.date_input("Expires On")
                    expires_at = datetime(exp_d.year, exp_d.month, exp_d.day, 23, 59, tzinfo=timezone.utc).isoformat()
            with o2:
                access_pw = st.text_input("Optional Redirect Password", type="password")

            logo_upload = st.file_uploader("Optional Center Logo (PNG/JPG)", type=["png", "jpg", "jpeg", "webp"])

            if st.button("Generate QR Code", type="primary", use_container_width=True):
                payload = {
                    "name": name or f"{qr_type.title()} QR",
                    "category": category,
                    "qr_type": qr_type,
                    "is_dynamic": bool(is_dynamic and supports_dynamic),
                    "card_id": card_id,
                    "destination_url": destination_url,
                    "structured_data": structured,
                    "fg_color": fg_color,
                    "bg_color": bg_color,
                    "pattern_style": pattern_style,
                    "frame_style": frame_style,
                    "frame_label": frame_label,
                    "error_correction": ec_level,
                    "expires_at": expires_at,
                    "access_password": access_pw or None,
                }
                ok, created_qr = api.request("POST", "/api/qr/generate", json=payload)
                if ok:
                    if logo_upload:
                        api.request(
                            "POST",
                            f"/api/qr/{created_qr['id']}/logo",
                            files={"file": (logo_upload.name, logo_upload.getvalue(), logo_upload.type)},
                        )
                    st.session_state["last_generated_qr"] = created_qr
                    st.success(f"QR code '{created_qr['name']}' generated!")
                else:
                    st.error(created_qr)

        with col_prev:
            st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
            st.markdown("##### Live Style Preview & Exports")
            qr_item = st.session_state.get("last_generated_qr")
            if not qr_item:
                preview_target = destination_url or structured.get("text") or structured.get("email") or structured.get("phone") or f"{BACKEND_URL}/r/preview"
                st.image(_live_preview_png(preview_target, fg_color, bg_color), caption=f"Live Preview ({pattern_style} · {frame_label if frame_style != 'none' else 'No Frame'})", use_container_width=True)
                st.caption("Click **Generate QR Code** to save and unlock high-res PNG, SVG, and PDF downloads.")
            else:
                ok_img, png_bytes = api.request("GET", f"/api/qr/{qr_item['id']}/download", params={"fmt": "png", "size": 700}, raw_bytes=True)
                if ok_img:
                    st.image(png_bytes, caption=qr_item["name"], use_container_width=True)
                st.caption(f"Encoded URL/Data: `{qr_item['encoded_value']}`")

                d1, d2, d3 = st.columns(3)
                with d1:
                    if ok_img:
                        st.download_button("PNG", data=png_bytes, file_name=f"{qr_item['slug']}.png", mime="image/png", use_container_width=True)
                with d2:
                    ok_svg, svg_bytes = api.request("GET", f"/api/qr/{qr_item['id']}/download", params={"fmt": "svg"}, raw_bytes=True)
                    if ok_svg:
                        st.download_button("SVG", data=svg_bytes, file_name=f"{qr_item['slug']}.svg", mime="image/svg+xml", use_container_width=True)
                with d3:
                    ok_pdf, pdf_bytes = api.request("GET", f"/api/qr/{qr_item['id']}/download", params={"fmt": "pdf"}, raw_bytes=True)
                    if ok_pdf:
                        st.download_button("PDF", data=pdf_bytes, file_name=f"{qr_item['slug']}.pdf", mime="application/pdf", use_container_width=True)
            st.markdown("</div>", unsafe_allow_html=True)

    with tab_bulk:
        st.subheader("Bulk Dynamic QR Generator")
        st.caption("Enter one entry per line in format: `Name,https://destination-url.com`")
        bulk_text = st.text_area("Bulk Items", height=160, placeholder="Booth A,https://example.com/a\nBooth B,https://example.com/b")
        b_dyn = st.checkbox("Make all Dynamic QR codes", value=True)
        if st.button("Generate Bulk QRs", type="primary"):
            items = []
            for line in bulk_text.splitlines():
                if "," in line:
                    nm, url = line.split(",", 1)
                    items.append({"name": nm.strip(), "destination_url": url.strip(), "category": "Bulk"})
            if not items:
                st.warning("Add at least one valid `Name,URL` line.")
            else:
                ok_b, res_b = api.request("POST", "/api/qr/bulk", json={"items": items, "is_dynamic": b_dyn})
                if ok_b:
                    st.success(f"Created {len(res_b)} QR codes!")
                else:
                    st.error(res_b)


def render_qr_management() -> None:
    render_banner(
        "QR Management",
        "Search, edit destinations, pause/resume, inspect change history, duplicate, or print QR sheets.",
        "Dynamic Control",
    )

    c1, c2, c3, c4 = st.columns([2, 1, 1, 1])
    with c1:
        search = st.text_input("Search QR codes", placeholder="Name or category")
    with c2:
        qtype = st.selectbox("Type", ["All", "business_card", "url", "vcard", "whatsapp", "wifi", "email", "phone", "location", "social", "text"])
    with c3:
        qstat = st.selectbox("Status", ["All", "active", "paused", "expired", "disabled"])
    with c4:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        ok_sheet, sheet_bytes = api.request("GET", "/api/qr/print-sheet", raw_bytes=True)
        if ok_sheet:
            st.download_button("Print Sheet PDF", data=sheet_bytes, file_name="qr-print-sheet.pdf", mime="application/pdf", use_container_width=True)

    params = {}
    if search.strip():
        params["search"] = search.strip()
    if qtype != "All":
        params["qr_type"] = qtype
    if qstat != "All":
        params["status"] = qstat

    ok, qrs = api.request("GET", "/api/qr", params=params)
    if not ok:
        st.error(qrs)
        return
    if not qrs:
        st.info("No QR codes found. Head to **QR Code Studio** to generate one.")
        return

    for qr in qrs:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        col_img, col_meta, col_ctrl = st.columns([0.8, 2.0, 2.2])
        with col_img:
            ok_png, png_b = api.request("GET", f"/api/qr/{qr['id']}/download", params={"fmt": "png", "size": 300}, raw_bytes=True)
            if ok_png:
                st.image(png_b, width=110)

        with col_meta:
            badge_cls = f"badge-{qr['status']}"
            dyn_badge = "<span class='badge badge-purple'>DYNAMIC</span>" if qr["is_dynamic"] else "<span class='badge badge-blue'>STATIC</span>"
            st.markdown(f"**{qr['name']}** &nbsp; {dyn_badge} &nbsp; <span class='badge {badge_cls}'>{qr['status'].upper()}</span>", unsafe_allow_html=True)
            st.caption(f"Type: `{qr['qr_type']}` · Category: `{qr['category']}` · Scans: **{qr['scan_count']}**")
            if qr["is_dynamic"]:
                st.caption(f"Redirect URL: `{BACKEND_URL}/r/{qr['slug']}`")
                st.caption(f"Current Target: `{qr.get('destination_url')}`")
            else:
                st.caption(f"Payload: `{qr['payload_content'][:80]}`")

        with col_ctrl:
            a1, a2, a3 = st.columns(3)
            with a1:
                if qr["status"] == "active":
                    if st.button("Pause", key=f"pause_qr_{qr['id']}", use_container_width=True):
                        api.request("POST", f"/api/qr/{qr['id']}/deactivate")
                        st.rerun()
                else:
                    if st.button("Activate", key=f"act_qr_{qr['id']}", use_container_width=True):
                        api.request("POST", f"/api/qr/{qr['id']}/activate")
                        st.rerun()
            with a2:
                if st.button("Duplicate", key=f"dup_qr_{qr['id']}", use_container_width=True):
                    api.request("POST", f"/api/qr/{qr['id']}/duplicate")
                    st.rerun()
            with a3:
                if st.button("Delete", key=f"del_qr_{qr['id']}", use_container_width=True):
                    api.request("DELETE", f"/api/qr/{qr['id']}")
                    st.rerun()

            if ok_png:
                d_col1, d_col2 = st.columns(2)
                with d_col1:
                    st.download_button(
                        "📥 Save Image (PNG)",
                        data=png_b,
                        file_name=f"{qr['slug']}.png",
                        mime="image/png",
                        key=f"dl_png_{qr['id']}",
                        type="primary",
                        use_container_width=True,
                    )
                with d_col2:
                    ok_pdf_i, pdf_i = api.request("GET", f"/api/qr/{qr['id']}/download", params={"fmt": "pdf"}, raw_bytes=True)
                    if ok_pdf_i:
                        st.download_button(
                            "📄 PDF",
                            data=pdf_i,
                            file_name=f"{qr['slug']}.pdf",
                            mime="application/pdf",
                            key=f"dl_pdf_{qr['id']}",
                            use_container_width=True,
                        )

            if qr["is_dynamic"]:
                with st.expander("Update Dynamic Destination / History"):
                    new_dest = st.text_input("New Target URL", value=qr.get("destination_url") or "", key=f"dest_{qr['id']}")
                    if st.button("Save Destination", key=f"save_dest_{qr['id']}", type="primary"):
                        ok_u, res_u = api.request("PUT", f"/api/qr/{qr['id']}", json={"destination_url": new_dest})
                        if ok_u:
                            st.success("Destination updated without changing QR image!")
                            st.rerun()
                        else:
                            st.error(res_u)
                    ok_h, hist = api.request("GET", f"/api/qr/{qr['id']}/history")
                    if ok_h and hist:
                        st.caption("Destination Change History:")
                        for h in hist[:5]:
                            st.caption(f"• {h['changed_at'][:19]} → `{h['new_destination']}`")
        st.markdown("</div>", unsafe_allow_html=True)

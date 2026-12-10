"""My Business Cards list & Split-Screen Live Business Card Studio."""

import streamlit as st

from frontend.components.card_preview import render_live_card_preview
from frontend.services.api_client import BACKEND_URL, api
from frontend.styles.theme import render_banner


def render_my_cards() -> None:
    render_banner(
        "My Business Cards",
        "Manage, publish, duplicate, preview, and share your digital business cards.",
        "Card Manager",
    )

    f1, f2, f3 = st.columns([2, 1, 1])
    with f1:
        search = st.text_input("Search cards", placeholder="Search by title, name, or company")
    with f2:
        status_f = st.selectbox("Status", ["All", "published", "draft", "inactive"])
    with f3:
        st.markdown("<div style='height:27px'></div>", unsafe_allow_html=True)
        if st.button("+ New Card", type="primary", use_container_width=True):
            st.session_state["editing_card_id"] = None
            st.session_state["nav_page"] = "Create New Card"
            st.rerun()

    params = {}
    if search.strip():
        params["search"] = search.strip()
    if status_f != "All":
        params["status"] = status_f

    ok, cards = api.request("GET", "/api/cards", params=params)
    if not ok:
        st.error(cards)
        return

    if not cards:
        st.info("No business cards found. Click **+ New Card** to design your first digital business card!")
        return

    for card in cards:
        with st.container():
            st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
            c_info, c_stats, c_actions = st.columns([2.1, 0.7, 2.2])
            with c_info:
                badge_cls = f"badge-{card['status']}"
                st.markdown(
                    f"**{card['title']}** &nbsp; <span class='badge {badge_cls}'>{card['status'].upper()}</span> "
                    f"<span class='badge badge-blue'>{card['visibility']}</span>",
                    unsafe_allow_html=True,
                )
                st.caption(f"{card['full_name']} · {card.get('designation') or 'No title'} · {card.get('company') or 'Independent'}")
                public_url = f"{BACKEND_URL}/c/{card['slug']}"
                st.caption(f"Public URL: `{public_url}`")

            with c_stats:
                st.metric("Views", card["view_count"])
                st.caption(f"v{card['version']}")

            with c_actions:
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("Edit", key=f"edit_{card['id']}", use_container_width=True):
                        st.session_state["editing_card_id"] = card["id"]
                        st.session_state["nav_page"] = "Create New Card"
                        st.rerun()
                with b2:
                    pub_label = "Unpublish" if card["status"] == "published" else "Publish"
                    if st.button(pub_label, key=f"pub_{card['id']}", use_container_width=True):
                        api.request("POST", f"/api/cards/{card['id']}/publish", params={"publish": card["status"] != "published"})
                        st.rerun()
                with b3:
                    if st.button("Duplicate", key=f"dup_{card['id']}", use_container_width=True):
                        api.request("POST", f"/api/cards/{card['id']}/duplicate")
                        st.rerun()

                b4, b5 = st.columns(2)
                with b4:
                    if st.button("Preview", key=f"prev_{card['id']}", use_container_width=True):
                        st.session_state["public_slug"] = card["slug"]
                        st.session_state["nav_page"] = "Public Card"
                        st.rerun()
                with b5:
                    if st.button("Delete", key=f"del_{card['id']}", use_container_width=True):
                        api.request("DELETE", f"/api/cards/{card['id']}")
                        st.rerun()
            st.markdown("</div>", unsafe_allow_html=True)


def render_card_editor() -> None:
    editing_id = st.session_state.get("editing_card_id")
    existing = None
    if editing_id:
        ok, res = api.request("GET", f"/api/cards/{editing_id}")
        if ok:
            existing = res

    _, templates = api.request("GET", "/api/templates")
    templates = templates if isinstance(templates, list) else []

    render_banner(
        "Edit Business Card" if existing else "Create Digital Business Card",
        "Customize identity, contact details, design theme, and privacy with a real-time smartphone preview.",
        "Live Card Studio",
    )

    if st.button("← Back to My Cards"):
        st.session_state["editing_card_id"] = None
        st.session_state["nav_page"] = "My Business Cards"
        st.rerun()

    col_form, col_preview = st.columns([1.45, 1], gap="large")

    # Template quick-apply
    tpl_names = ["Custom"] + [f"{t['name']} ({t['category']})" for t in templates]
    default_tpl_idx = 0
    pre_tpl_id = st.session_state.pop("preselected_template_id", None)
    if pre_tpl_id:
        for i, t in enumerate(templates):
            if t["id"] == pre_tpl_id:
                default_tpl_idx = i + 1
                break
    with col_form:
        ckey = f"c_{editing_id or 'new'}"
        selected_tpl = st.selectbox("Start from a Template", tpl_names, index=default_tpl_idx, key=f"tpl_{ckey}")
        tpl_obj = None
        if selected_tpl != "Custom":
            idx = tpl_names.index(selected_tpl) - 1
            tpl_obj = templates[idx]
        dkey = f"{ckey}_{tpl_obj['id'] if tpl_obj else 'custom'}"

        t1, t2, t3, t4, t5 = st.tabs(["Identity & AI", "Contact Info", "Social Links", "Design Theme", "Privacy & Publish"])

        with t1:
            title = st.text_input("Card Internal Title *", value=(existing["title"] if existing else "My Primary Card"), key=f"title_{ckey}")
            full_name = st.text_input("Full Name *", value=(existing["full_name"] if existing else st.session_state.get("user", {}).get("full_name", "")), key=f"fn_{ckey}")
            designation = st.text_input("Designation / Role", value=(existing.get("designation") or "" if existing else ""), key=f"des_{ckey}")
            company = st.text_input("Company / Organization", value=(existing.get("company") or "" if existing else ""), key=f"cmp_{ckey}")
            bio_default = existing.get("bio") or "" if existing else ""
            if "ai_bio_draft" in st.session_state:
                bio_default = st.session_state.pop("ai_bio_draft")
            bio = st.text_area("Professional Biography", value=bio_default, height=100, key=f"bio_{ckey}")

            with st.expander("AI Bio & Copy Assistant (Optional)"):
                focus_kw = st.text_input("Key skills or focus areas", placeholder="e.g. Python, Cloud Architecture, Product Strategy")
                if st.button("Generate Professional Bio"):
                    ok_ai, ai_res = api.request(
                        "POST",
                        "/api/ai/bio",
                        json={"full_name": full_name or "Professional", "role": designation or "Specialist", "company": company, "skills_or_focus": focus_kw},
                    )
                    if ok_ai:
                        st.session_state["ai_bio_draft"] = ai_res["result"]
                        st.rerun()

        with t2:
            c_a, c_b = st.columns(2)
            with c_a:
                mobile_number = st.text_input("Mobile Number", value=(existing.get("mobile_number") or "" if existing else ""), key=f"mob_{ckey}")
                whatsapp_number = st.text_input("WhatsApp Number", value=(existing.get("whatsapp_number") or "" if existing else ""), key=f"wa_{ckey}")
                email = st.text_input("Card Email", value=(existing.get("email") or "" if existing else ""), key=f"em_{ckey}")
            with c_b:
                office_phone = st.text_input("Office Phone", value=(existing.get("office_phone") or "" if existing else ""), key=f"offp_{ckey}")
                website = st.text_input("Website URL", value=(existing.get("website") or "" if existing else ""), key=f"web_{ckey}")
                portfolio_url = st.text_input("Portfolio URL", value=(existing.get("portfolio_url") or "" if existing else ""), key=f"port_{ckey}")
            office_address = st.text_input("Office Address", value=(existing.get("office_address") or "" if existing else ""), key=f"addr_{ckey}")

        with t3:
            st.caption("Add social media or custom URLs shown on your public card.")
            existing_links = existing.get("social_links", []) if existing else []
            link_map = {lk["platform"].lower(): lk["url"] for lk in existing_links}
            li_url = st.text_input("LinkedIn URL", value=link_map.get("linkedin", ""), key=f"li_{ckey}")
            gh_url = st.text_input("GitHub URL", value=link_map.get("github", ""), key=f"gh_{ckey}")
            ig_url = st.text_input("Instagram URL", value=link_map.get("instagram", ""), key=f"ig_{ckey}")
            x_url = st.text_input("X (Twitter) URL", value=link_map.get("x", ""), key=f"x_{ckey}")
            yt_url = st.text_input("YouTube URL", value=link_map.get("youtube", ""), key=f"yt_{ckey}")
            custom_url = st.text_input("Custom Link URL", value=link_map.get("custom", ""), key=f"cust_{ckey}")

            social_links = []
            for plat, val in [("LinkedIn", li_url), ("GitHub", gh_url), ("Instagram", ig_url), ("X", x_url), ("YouTube", yt_url), ("Custom", custom_url)]:
                if val.strip():
                    social_links.append({"platform": plat, "label": plat, "url": val.strip(), "display_order": len(social_links)})

        with t4:
            d1, d2 = st.columns(2)
            with d1:
                theme_mode = st.selectbox("Theme Mode", ["light", "dark"], index=0 if (tpl_obj or existing or {}).get("theme_mode", "light") == "light" else 1, key=f"tm_{dkey}")
                bg_color = st.color_picker("Background Color", value=(tpl_obj or existing or {}).get("background_color", "#FFFFFF"), key=f"bg_{dkey}")
                accent_color = st.color_picker("Accent Color", value=(tpl_obj or existing or {}).get("accent_color", "#2563EB"), key=f"ac_{dkey}")
            with d2:
                text_color = st.color_picker("Text Color", value=(tpl_obj or existing or {}).get("text_color", "#111827"), key=f"tx_{dkey}")
                button_color = st.color_picker("Button Color", value=(tpl_obj or existing or {}).get("button_color", "#2563EB"), key=f"bt_{dkey}")
                font_family = st.selectbox("Font Family", ["Inter", "Plus Jakarta Sans", "Space Grotesk", "Roboto"], key=f"fnf_{dkey}")
            layout_style = st.selectbox("Card Layout", ["centered", "left-aligned", "split-banner", "compact-grid"], key=f"lay_{dkey}")

        with t5:
            p1, p2 = st.columns(2)
            with p1:
                status_val = st.selectbox("Card Status", ["published", "draft", "inactive"], index=0 if not existing else ["published", "draft", "inactive"].index(existing["status"]) if existing["status"] in ["published", "draft", "inactive"] else 1)
                visibility = st.selectbox("Visibility", ["public", "unlisted", "private"], index=0 if not existing else ["public", "unlisted", "private"].index(existing["visibility"]))
            with p2:
                hide_phone = st.checkbox("Hide phone numbers publicly", value=(existing["hide_phone"] if existing else False))
                hide_email = st.checkbox("Hide email publicly", value=(existing["hide_email"] if existing else False))
                hide_address = st.checkbox("Hide office address publicly", value=(existing["hide_address"] if existing else False))
                allow_enquiries = st.checkbox("Enable public enquiry form", value=(existing["allow_enquiries"] if existing else True))
            access_pw = st.text_input("Optional Card Password", type="password", placeholder="Leave blank for open access")

        if existing:
            with st.expander("Upload Profile Photo or Company Logo"):
                u1, u2 = st.columns(2)
                with u1:
                    photo_file = st.file_uploader("Profile Photo", type=["png", "jpg", "jpeg", "webp"], key="card_photo_up")
                    if photo_file and st.button("Upload Photo"):
                        ok_u, res_u = api.request("POST", f"/api/cards/{existing['id']}/upload-image", params={"kind": "photo"}, files={"file": (photo_file.name, photo_file.getvalue(), photo_file.type)})
                        if ok_u:
                            st.success("Profile photo updated!")
                            st.rerun()
                        else:
                            st.error(res_u)
                with u2:
                    logo_file = st.file_uploader("Company Logo", type=["png", "jpg", "jpeg", "webp"], key="card_logo_up")
                    if logo_file and st.button("Upload Logo"):
                        ok_u, res_u = api.request("POST", f"/api/cards/{existing['id']}/upload-image", params={"kind": "logo"}, files={"file": (logo_file.name, logo_file.getvalue(), logo_file.type)})
                        if ok_u:
                            st.success("Company logo updated!")
                            st.rerun()
                        else:
                            st.error(res_u)

            with st.expander(f"Version History (Current: v{existing['version']})"):
                ok_rev, revs = api.request("GET", f"/api/cards/{existing['id']}/revisions")
                if ok_rev:
                    for rv in revs:
                        st.caption(f"v{rv['version']} · {rv['created_at'][:19]} · {rv.get('change_note') or ''}")

        save_clicked = st.button("Save Business Card", type="primary", use_container_width=True)
        if save_clicked:
            payload = {
                "title": title,
                "template_id": tpl_obj["id"] if tpl_obj else (existing.get("template_id") if existing else None),
                "full_name": full_name,
                "designation": designation or None,
                "bio": bio or None,
                "company": company or None,
                "mobile_number": mobile_number or None,
                "whatsapp_number": whatsapp_number or None,
                "email": email or None,
                "office_phone": office_phone or None,
                "office_address": office_address or None,
                "website": website or None,
                "portfolio_url": portfolio_url or None,
                "theme_mode": theme_mode,
                "background_color": bg_color,
                "accent_color": accent_color,
                "text_color": text_color,
                "button_color": button_color,
                "font_family": font_family,
                "layout_style": layout_style,
                "status": status_val,
                "visibility": visibility,
                "hide_phone": hide_phone,
                "hide_email": hide_email,
                "hide_address": hide_address,
                "allow_enquiries": allow_enquiries,
                "social_links": social_links,
            }
            if access_pw.strip():
                payload["access_password"] = access_pw.strip()

            if existing:
                ok_s, res_s = api.request("PUT", f"/api/cards/{existing['id']}", json=payload)
            else:
                ok_s, res_s = api.request("POST", "/api/cards", json=payload)

            if ok_s:
                st.session_state["editing_card_id"] = res_s["id"]
                st.success("Business card saved successfully!")
                st.rerun()
            else:
                st.error(res_s)

    with col_preview:
        p_head, p_ref = st.columns([2, 1])
        with p_head:
            st.markdown("##### Live Smartphone Preview")
        with p_ref:
            st.button("↻ Refresh", key="refresh_card_prev", use_container_width=True)
        preview_data = {
            "full_name": full_name,
            "designation": designation,
            "company": company,
            "bio": bio,
            "mobile_number": mobile_number,
            "whatsapp_number": whatsapp_number,
            "email": email,
            "website": website,
            "hide_phone": hide_phone,
            "hide_email": hide_email,
            "background_color": bg_color,
            "accent_color": accent_color,
            "text_color": text_color,
            "button_color": button_color,
            "font_family": font_family,
            "layout_style": layout_style,
            "profile_photo_url": existing.get("profile_photo_url") if existing else None,
            "company_logo_url": existing.get("company_logo_url") if existing else None,
        }
        render_live_card_preview(preview_data, social_links)
        if existing:
            st.caption(f"Public link: `{BACKEND_URL}/c/{existing['slug']}`")

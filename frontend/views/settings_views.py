"""Profile Settings and Security Settings (Password, 2FA MFA, Sessions, Account Deletion)."""

import streamlit as st

from frontend.services.api_client import api
from frontend.styles.theme import render_banner


def render_profile_settings() -> None:
    render_banner(
        "Profile & Subscription Settings",
        "Manage your personal details, organization info, notifications, and current plan limits.",
        "Account",
    )

    ok, me = api.request("GET", "/api/users/me")
    if not ok:
        st.error(me)
        return

    user = me["user"]
    prof = me.get("profile") or {}
    sub = me.get("subscription") or {}

    col_form, col_side = st.columns([1.5, 1], gap="large")
    with col_form:
        with st.form("profile_form"):
            full_name = st.text_input("Full Name", value=user.get("full_name", ""))
            mobile = st.text_input("Mobile Number", value=user.get("mobile_number") or "")
            job_title = st.text_input("Job Title", value=prof.get("job_title") or "")
            company_name = st.text_input("Company", value=prof.get("company_name") or "")
            org_name = st.text_input("Organization / Team", value=prof.get("organization_name") or "")
            location = st.text_input("Location", value=prof.get("location") or "")
            website = st.text_input("Website", value=prof.get("website") or "")
            bio = st.text_area("Bio", value=prof.get("bio") or "")
            save_btn = st.form_submit_button("Save Profile", type="primary")

        if save_btn:
            ok_u, res_u = api.request(
                "PUT",
                "/api/users/me",
                json={
                    "full_name": full_name,
                    "mobile_number": mobile,
                    "job_title": job_title,
                    "company_name": company_name,
                    "organization_name": org_name,
                    "location": location,
                    "website": website,
                    "bio": bio,
                },
            )
            if ok_u:
                st.session_state["user"] = res_u["user"]
                st.success("Profile updated!")
            else:
                st.error(res_u)

    with col_side:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Subscription Plan")
        plan = (sub.get("plan_name") or "free").upper()
        st.markdown(f"<span class='badge badge-purple'>{plan} PLAN</span>", unsafe_allow_html=True)
        st.write(f"Max Business Cards: **{sub.get('max_cards', 5)}**")
        st.write(f"Max Dynamic QRs: **{sub.get('max_dynamic_qrs', 10)}**")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Notification Center")
        ok_n, notifs = api.request("GET", "/api/users/me/notifications")
        if ok_n and notifs:
            for n in notifs[:6]:
                st.caption(f"{'🔵 ' if not n['is_read'] else ''}**{n['title']}** — {n['message']}")
        else:
            st.caption("No notifications yet.")
        st.markdown("</div>", unsafe_allow_html=True)


def render_security_settings() -> None:
    render_banner(
        "Security Settings",
        "Update your password, configure Two-Factor Authentication (TOTP), revoke sessions, or delete your account.",
        "Zero-Trust Controls",
    )

    ok, me = api.request("GET", "/api/users/me")
    if not ok:
        st.error(me)
        return
    user = me["user"]

    c1, c2 = st.columns(2, gap="large")
    with c1:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Change Password")
        with st.form("chg_pw_form"):
            cur = st.text_input("Current Password", type="password")
            nw1 = st.text_input("New Password", type="password")
            nw2 = st.text_input("Confirm New Password", type="password")
            btn = st.form_submit_button("Update Password", type="primary")
        if btn:
            ok_p, res_p = api.request(
                "POST",
                "/api/users/me/change-password",
                json={"current_password": cur, "new_password": nw1, "confirm_password": nw2},
            )
            if ok_p:
                st.success(res_p.get("message"))
            else:
                st.error(res_p)
        st.markdown("</div>", unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
        st.markdown("##### Two-Factor Authentication (TOTP)")
        st.write(f"Current Status: **{'Enabled' if user['mfa_enabled'] else 'Disabled'}**")
        if not user["mfa_enabled"]:
            if st.button("Generate 2FA Secret"):
                ok_m, m_res = api.request("POST", "/api/users/me/mfa/setup")
                if ok_m:
                    st.session_state["mfa_setup_secret"] = m_res
            if st.session_state.get("mfa_setup_secret"):
                sec = st.session_state["mfa_setup_secret"]
                st.code(sec["secret"], language=None)
                st.caption("Add this secret to Google Authenticator / Authy, then confirm below:")
                code = st.text_input("6-Digit Authenticator Code")
                if st.button("Confirm & Enable 2FA", type="primary"):
                    ok_e, res_e = api.request("POST", "/api/users/me/mfa/enable", json={"code": code})
                    if ok_e:
                        st.session_state.pop("mfa_setup_secret", None)
                        st.success("2FA enabled!")
                        st.rerun()
                    else:
                        st.error(res_e)
        else:
            d_code = st.text_input("Enter 6-Digit Code to Disable 2FA")
            if st.button("Disable 2FA"):
                ok_d, res_d = api.request("POST", "/api/users/me/mfa/disable", json={"code": d_code})
                if ok_d:
                    st.success("2FA disabled.")
                    st.rerun()
                else:
                    st.error(res_d)
        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown('<div class="surface-panel">', unsafe_allow_html=True)
    s1, s2 = st.columns(2)
    with s1:
        if st.button("Revoke All Active Sessions (Logout Everywhere)", use_container_width=True):
            api.request("POST", "/api/auth/logout", json={"revoke_all": True})
            st.session_state.clear()
            st.rerun()
    with s2:
        with st.popover("Danger Zone: Delete Account"):
            st.warning("This permanently deletes your account, business cards, QR codes, and analytics.")
            if st.button("Confirm Permanent Account Deletion", type="primary"):
                ok_del, _ = api.request("DELETE", "/api/users/me")
                if ok_del:
                    st.session_state.clear()
                    st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

"""Clean centered Authentication views (Login, Sign up, Verify Email OTP, Password Reset)."""

import streamlit as st

from frontend.services.api_client import api
from frontend.styles.theme import render_banner

AUTH_MODES = {
    "login": "Login",
    "register": "Sign up",
    "verify": "Verify Email OTP",
    "reset": "Forgot / Reset Password",
}


def render_auth_views() -> None:
    render_banner(
        "Account Access",
        "Sign in to your studio, create a free account, verify your email OTP, or reset your password.",
        "JWT + Argon2 Security",
    )

    current_key = st.session_state.get("auth_tab", "login")
    if current_key not in AUTH_MODES:
        current_key = "login"

    mode_keys = list(AUTH_MODES.keys())
    selected_label = st.radio(
        "Auth Mode",
        list(AUTH_MODES.values()),
        index=mode_keys.index(current_key),
        horizontal=True,
        label_visibility="collapsed",
    )
    active_key = mode_keys[list(AUTH_MODES.values()).index(selected_label)]
    st.session_state["auth_tab"] = active_key

    _, col_mid, _ = st.columns([0.5, 2, 0.5])
    with col_mid:
        st.markdown('<div class="surface-panel">', unsafe_allow_html=True)

        if active_key == "login":
            st.subheader("Welcome back — Login")
            with st.form("login_form"):
                email = st.text_input("Email Address", placeholder="you@company.com")
                password = st.text_input(
                    "Password",
                    type="password",
                    placeholder="Enter your password",
                )
                remember_me = st.checkbox("Remember me (30-day session)")
                mfa_code = st.text_input("2FA Code (only if MFA is enabled)", max_chars=8)
                submitted = st.form_submit_button("Login", type="primary", use_container_width=True)

            if submitted:
                payload = {
                    "email": email,
                    "password": password,
                    "remember_me": remember_me,
                    "mfa_code": mfa_code or None,
                }
                ok, res = api.request("POST", "/api/auth/login", json=payload, auth=False)
                if not ok:
                    st.error(res)
                elif res.get("mfa_required"):
                    st.warning("Two-factor authentication is enabled. Enter your 6-digit MFA code above and submit again.")
                else:
                    st.session_state["access_token"] = res["access_token"]
                    st.session_state["refresh_token"] = res["refresh_token"]
                    st.session_state["user"] = res["user"]
                    user_role = res["user"].get("role", "user")
                    st.session_state["nav_page"] = "Admin Portal" if user_role in {"admin", "super_admin"} else "Overview"
                    st.success("Signed in successfully!")
                    st.rerun()

            b_a, b_b = st.columns(2)
            with b_a:
                if st.button("Need an account? Sign up", use_container_width=True):
                    st.session_state["auth_tab"] = "register"
                    st.rerun()
            with b_b:
                if st.button("Forgot password?", use_container_width=True):
                    st.session_state["auth_tab"] = "reset"
                    st.rerun()

        elif active_key == "register":
            st.subheader("Create your free Studio account")
            with st.form("register_form"):
                full_name = st.text_input("Full Name *", placeholder="Jordan Rivera")
                reg_email = st.text_input("Email Address *", placeholder="jordan@company.com")
                mobile = st.text_input("Mobile Number", placeholder="+1 555 234 5678")
                c1, c2 = st.columns(2)
                with c1:
                    pw1 = st.text_input("Password *", type="password", help="Min 8 chars, upper, lower, digit & symbol.")
                with c2:
                    pw2 = st.text_input("Confirm Password *", type="password")
                reg_submit = st.form_submit_button("Sign up", type="primary", use_container_width=True)

            if reg_submit:
                ok, res = api.request(
                    "POST",
                    "/api/auth/register",
                    json={
                        "full_name": full_name,
                        "email": reg_email,
                        "mobile_number": mobile or None,
                        "password": pw1,
                        "confirm_password": pw2,
                    },
                    auth=False,
                )
                if ok:
                    st.session_state["pending_verify_email"] = reg_email
                    st.success(res.get("message", "Registered!"))
                    if res.get("dev_otp"):
                        st.info(f"Development mode OTP (SMTP not configured): **{res['dev_otp']}**")
                else:
                    st.error(res)

            if st.button("Already registered? Verify OTP or Login", use_container_width=True):
                st.session_state["auth_tab"] = "verify"
                st.rerun()

        elif active_key == "verify":
            st.subheader("Verify Email Address")
            with st.form("verify_otp_form"):
                v_email = st.text_input(
                    "Registered Email",
                    value=st.session_state.get("pending_verify_email", ""),
                )
                otp = st.text_input("6-Digit OTP Code", max_chars=6)
                v_btn = st.form_submit_button("Verify Email", type="primary", use_container_width=True)

            if v_btn:
                ok, res = api.request(
                    "POST",
                    "/api/auth/verify-email",
                    json={"email": v_email, "otp": otp},
                    auth=False,
                )
                if ok:
                    st.success("Email verified! Switch to Login to access your studio.")
                else:
                    st.error(res)

            if st.button("Resend OTP"):
                if v_email:
                    ok, res = api.request("POST", "/api/auth/resend-otp", json={"email": v_email}, auth=False)
                    if ok:
                        st.info(res.get("message"))
                        if res.get("dev_otp"):
                            st.info(f"Development mode OTP: **{res['dev_otp']}**")
                    else:
                        st.error(res)

        else:
            c_left, c_right = st.columns(2)
            with c_left:
                st.subheader("Request Reset Token")
                with st.form("forgot_form"):
                    f_email = st.text_input("Account Email")
                    f_btn = st.form_submit_button("Send Reset Token", use_container_width=True)
                if f_btn:
                    ok, res = api.request("POST", "/api/auth/forgot-password", json={"email": f_email}, auth=False)
                    if ok:
                        st.success(res.get("message"))
                        if res.get("dev_reset_token"):
                            st.code(res["dev_reset_token"], language=None)
                    else:
                        st.error(res)

            with c_right:
                st.subheader("Set New Password")
                with st.form("reset_form"):
                    token = st.text_input("Reset Token")
                    np1 = st.text_input("New Password", type="password")
                    np2 = st.text_input("Confirm New Password", type="password")
                    r_btn = st.form_submit_button("Reset Password", type="primary", use_container_width=True)
                if r_btn:
                    ok, res = api.request(
                        "POST",
                        "/api/auth/reset-password",
                        json={"token": token, "new_password": np1, "confirm_password": np2},
                        auth=False,
                    )
                    if ok:
                        st.success(res.get("message"))
                    else:
                        st.error(res)

        st.markdown("</div>", unsafe_allow_html=True)

"""Role-based access for the demo: three levels, each higher level includes the lower ones.

Passwords are NEVER written in the code of a real deployment. They come from Streamlit Secrets
(see .streamlit/secrets.toml.example). When no secrets are configured the app falls back to clearly
labelled DEMO passwords so visitors can try every level.
"""
import hmac
import time

import streamlit as st

ROLES = {"Staff": 1, "Manager": 2, "Admin": 3}          # name -> level
AREAS = {"Daily report": 1, "Doctor insights": 2, "Doctor fees": 3}   # area -> minimum level
DEMO_PASSWORDS = {"Staff": "staff-demo", "Manager": "manager-demo", "Admin": "admin-demo"}
MAX_TRIES, LOCK_SECONDS = 5, 60


def _configured_password(role):
    """Password from Streamlit Secrets ([passwords] STAFF / MANAGER / ADMIN), or None if not configured."""
    try:
        value = st.secrets["passwords"][role.upper()]
    except Exception:
        return None
    return str(value) if value else None


def demo_mode() -> bool:
    return any(_configured_password(r) is None for r in ROLES)


def _expected(role):
    return _configured_password(role) or DEMO_PASSWORDS[role]


def check(role, given, state, now=None):
    """Check one login attempt. Returns (ok, message). Locks out after MAX_TRIES wrong tries."""
    now = time.time() if now is None else now
    if now < state.get("auth_until", 0):
        return False, f"Too many attempts. Try again in {int(state['auth_until'] - now) + 1} seconds."
    if hmac.compare_digest(str(given).encode(), _expected(role).encode()):   # constant-time compare
        state["auth_role"], state["auth_fails"] = role, 0
        return True, ""
    fails = state.get("auth_fails", 0) + 1
    state["auth_fails"] = fails
    if fails >= MAX_TRIES:
        state["auth_fails"], state["auth_until"] = 0, now + LOCK_SECONDS
        return False, f"Too many wrong attempts. Locked for {LOCK_SECONDS} seconds."
    return False, f"Wrong password ({MAX_TRIES - fails} tries left)."


def level() -> int:
    return ROLES.get(st.session_state.get("auth_role"), 0)


def can(area) -> bool:
    return level() >= AREAS[area]


def login_screen() -> bool:
    """Show the sign-in form until the visitor is in. Returns True once signed in."""
    if level():
        return True
    st.subheader("🔒 Sign in")
    left, right = st.columns([2, 3])
    with left:
        with st.form("login"):
            role = st.selectbox("Sign in as", list(ROLES), key="login_role")
            pw = st.text_input("Password", type="password", key="login_pw")
            go = st.form_submit_button("Unlock", type="primary")
        if go:
            ok, msg = check(role, pw, st.session_state)
            if ok:
                st.rerun()
            else:
                st.error(msg)
        if demo_mode():
            st.info("**Demo passwords** (shown only because this is a public demo):\n\n"
                    + "\n".join(f"- {r}: `{DEMO_PASSWORDS[r]}`" for r in ROLES))
    with right:
        st.markdown("**Who can open what**")
        rows = ["| Area | " + " | ".join(ROLES) + " |", "|---|" + "---|" * len(ROLES)]
        for area, need in AREAS.items():
            rows.append(f"| {area} | " + " | ".join("✅" if lv >= need else "🔒" for lv in ROLES.values()) + " |")
        st.markdown("\n".join(rows))
        st.caption("Higher roles include everything below them. In a real deployment the passwords live in "
                   "Streamlit Secrets, never in the code.")
    return False


def locked_notice(area):
    need = next(r for r, lv in ROLES.items() if lv >= AREAS[area])
    st.warning(f"🔒 **{area}** needs the **{need}** role or higher. You are signed in as "
               f"**{st.session_state.get('auth_role')}**. Use *Switch user* in the sidebar to sign in again.")


def sidebar_status():
    st.sidebar.success(f"Signed in as **{st.session_state.get('auth_role')}**")
    if st.sidebar.button("🔁 Switch user / lock", key="logout"):
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()

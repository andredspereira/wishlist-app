"""Wishlists: rank, compare and plan the things you want to buy."""
from __future__ import annotations

import time

import streamlit as st

from core import state
from core.models import PROFILE_EMOJIS, category_items, make_profile, profile_categories
from core.theme import inject_css
from views import compare, plan, savings, settings
from views.item_form import open_item_dialog

st.set_page_config(page_title="Wishlists", page_icon="🎁", layout="wide", initial_sidebar_state="expanded")
inject_css()


def _password() -> str:
    try:
        return st.secrets.get("APP_PASSWORD", "wishlistapp")
    except Exception:
        return "wishlistapp"


# ---------------- login ----------------
def login() -> None:
    _, mid, _ = st.columns([1, 1.1, 1])
    with mid:
        st.markdown('<div class="wl-login"><div class="logo">🎁</div><h1>Wishlists</h1>'
                    '<p>Things worth saving for.</p></div>', unsafe_allow_html=True)
        with st.form("login", border=False):
            pw = st.text_input("Password", type="password", placeholder="Password", label_visibility="collapsed")
            if st.form_submit_button("Enter", type="primary", use_container_width=True):
                if pw == _password():
                    st.session_state.auth = True
                    st.rerun()
                time.sleep(1)
                st.error("That's not it.")


# ---------------- first run ----------------
def onboarding() -> None:
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        st.markdown('<div class="wl-login"><div class="logo">👋</div><h1>Welcome</h1>'
                    "<p>Whose wishlist is this? You can add more people later.</p></div>", unsafe_allow_html=True)
        with st.form("first", border=False):
            name = st.text_input("Your name", placeholder="Your name")
            emoji = st.selectbox("Pick an icon", PROFILE_EMOJIS)
            if st.form_submit_button("Start", type="primary", use_container_width=True) and name.strip():
                p = make_profile(name, emoji)
                state.db()["profiles"].append(p)
                st.session_state.profile_id = p["id"]
                state.commit(f"profile: {p['name']}", toast=f"Hi {p['name']} 👋")
                st.rerun()


@st.dialog("Add a person")
def add_person() -> None:
    name = st.text_input("Name")
    emoji = st.selectbox("Icon", PROFILE_EMOJIS, index=1)
    if st.button("Add", type="primary") and name.strip():
        p = make_profile(name, emoji)
        state.db()["profiles"].append(p)
        st.session_state.profile_id = p["id"]
        state.commit(f"profile: {p['name']}", toast=f"Added {p['name']} ✓")
        st.rerun()


# ---------------- main ----------------
def main() -> None:
    if not st.session_state.get("auth"):
        login()
        return
    d = state.db()
    if not d["profiles"]:
        onboarding()
        return
    pid = state.current_profile_id()
    prof = next(p for p in d["profiles"] if p["id"] == pid)

    with st.sidebar:
        st.markdown("<h2 style='margin:0 0 .6rem'>🎁 Wishlists</h2>", unsafe_allow_html=True)
        names = {p["id"]: f"{p['emoji']}  {p['name']}" for p in d["profiles"]}
        chosen = st.radio("Whose list", list(names), format_func=names.get,
                          index=list(names).index(pid), label_visibility="collapsed")
        if chosen != pid:
            st.session_state.profile_id = chosen
            st.session_state.cat_filter = None
            st.rerun()
        if st.button("＋ Add a person", use_container_width=True):
            add_person()
        st.divider()

        st.button("➕ Add item", type="primary", use_container_width=True,
                  on_click=lambda: st.session_state.update(open_add=True))
        cats = profile_categories(d, pid)
        cat_opts = {None: f"All categories  ·  {sum(len(category_items(d, c['id'])) for c in cats)}"}
        cat_opts.update({c["id"]: f"{c['icon']}  {c['name']}  ·  {len(category_items(d, c['id']))}" for c in cats})
        cur = st.session_state.get("cat_filter")
        if cur not in cat_opts:
            cur = None
        st.markdown("<div style='height:.6rem'></div>", unsafe_allow_html=True)
        cat_filter = st.radio("Categories", list(cat_opts), format_func=cat_opts.get,
                              index=list(cat_opts).index(cur))
        st.session_state.cat_filter = cat_filter
        st.divider()
        page = st.segmented_control("Go to", ["Wishlist", "Settings"], default="Wishlist",
                                    key="page", label_visibility="collapsed") or "Wishlist"
        if not state.store().persistent_in_cloud:
            st.caption("💾 Saving to a local file. On Streamlit Cloud, add the GitHub secrets so data persists.")
        if st.button("Log out", use_container_width=True):
            st.session_state.clear()
            st.rerun()

    if st.session_state.pop("open_add", False):
        open_item_dialog(pid, category_id=cat_filter)

    if page == "Settings":
        st.markdown(f"<h1>Settings</h1>", unsafe_allow_html=True)
        settings.render(pid)
        return

    title = f"{prof['name']}'s wishlist"
    if cat_filter:
        c = next(c for c in cats if c["id"] == cat_filter)
        title += f" · {c['icon']} {c['name']}"
    st.markdown(f"<h1 style='margin-bottom:.2rem'>{title}</h1>", unsafe_allow_html=True)
    t1, t2, t3 = st.tabs(["🔍  Compare", "🗓️  When to buy", "🐷  Savings"])
    with t1:
        compare.render(pid, cat_filter)
    with t2:
        plan.render(pid, cat_filter)
    with t3:
        savings.render(pid, cat_filter)


main()

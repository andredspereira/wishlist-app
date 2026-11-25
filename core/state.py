"""Session-level access to the database and the storage backend."""
from __future__ import annotations

import streamlit as st

from core.storage import StorageError, storage_from_secrets


def store():
    if "store" not in st.session_state:
        st.session_state.store = storage_from_secrets(st.secrets)
    return st.session_state.store


def db() -> dict:
    if "db" not in st.session_state:
        try:
            st.session_state.db = store().load()
        except StorageError as e:
            st.error(f"Couldn't load your wishlists: {e}")
            st.stop()
    return st.session_state.db


def reload() -> None:
    st.session_state.pop("db", None)


def commit(message: str, toast: str | None = "Saved ✓") -> bool:
    try:
        st.session_state.db = store().save(st.session_state.db, message)
    except StorageError as e:
        st.error(f"Not saved: {e}")
        return False
    if toast:
        st.toast(toast)
    return True


def current_profile_id() -> str | None:
    d = db()
    pid = st.session_state.get("profile_id")
    ids = [p["id"] for p in d["profiles"]]
    if pid not in ids:
        pid = ids[0] if ids else None
        st.session_state.profile_id = pid
    return pid

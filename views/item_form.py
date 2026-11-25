"""Add / edit item dialog. Default flow: paste a shop link → Fetch → review → Save.
Every field can also be typed in by hand (including an image URL)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import state
from core.fetch import FetchError, fetch_product
from core.models import (PRIORITIES, STATUSES, category_items, get_by_id, make_category,
                         make_item, parse_date, profile_categories, renumber, touch)
from core.theme import img_div

NEW_CAT = "➕ New category…"
FIELDS = ["url", "name", "brand", "price", "price_note", "image", "priority", "status",
          "target", "saved", "notes", "category", "new_cat"]


def _k(name: str) -> str:
    return f"f_{name}"


def open_item_dialog(profile_id: str, item: dict | None = None, category_id: str | None = None) -> None:
    """Initialise the form state, then show the dialog."""
    d = state.db()
    cats = profile_categories(d, profile_id)
    for f in FIELDS:
        st.session_state.pop(_k(f), None)
    st.session_state.f_item_id = item["id"] if item else None
    st.session_state.f_specs = dict(item.get("specs") or {}) if item else {}
    st.session_state.f_nonce = st.session_state.get("f_nonce", 0) + 1
    st.session_state.f_msg = None
    cat_id = (item or {}).get("category_id") or category_id or (cats[0]["id"] if cats else None)
    cat = get_by_id(d["categories"], cat_id) if cat_id else None
    st.session_state[_k("category")] = cat["name"] if cat else NEW_CAT
    if item:
        st.session_state[_k("url")] = item.get("url", "")
        st.session_state[_k("name")] = item.get("name", "")
        st.session_state[_k("brand")] = item.get("brand", "")
        st.session_state[_k("price")] = float(item.get("price") or 0)
        st.session_state[_k("price_note")] = item.get("price_note", "")
        st.session_state[_k("image")] = item.get("image", "")
        st.session_state[_k("priority")] = item.get("priority", "Want")
        st.session_state[_k("status")] = item.get("status", "Wishlist")
        st.session_state[_k("target")] = parse_date(item.get("target_date"))
        st.session_state[_k("saved")] = float(item.get("saved_so_far") or 0)
        st.session_state[_k("notes")] = item.get("notes", "")
    else:
        st.session_state[_k("priority")] = "Want"
        st.session_state[_k("status")] = "Wishlist"
        st.session_state[_k("target")] = None
    _dialog(profile_id)


def _do_fetch() -> None:
    url = (st.session_state.get(_k("url")) or "").strip()
    if not url:
        st.session_state.f_msg = ("warning", "Paste a link first.")
        return
    try:
        data = fetch_product(url)
    except FetchError as e:
        st.session_state.f_msg = ("warning", str(e))
        return
    filled = []
    for src, dst in (("name", "name"), ("brand", "brand"), ("image", "image")):
        if data.get(src):
            st.session_state[_k(dst)] = str(data[src])
            filled.append(src)
    if data.get("price") is not None:
        st.session_state[_k("price")] = float(data["price"])
        filled.append("price")
        if data.get("currency") and str(data["currency"]).upper() != "EUR":
            st.session_state[_k("price_note")] = f"listed in {data['currency']}"
    if data.get("description") and not st.session_state.get(_k("notes")):
        st.session_state[_k("notes")] = data["description"]
    if data.get("specs"):
        st.session_state.f_specs = {**data["specs"], **{k: v for k, v in st.session_state.f_specs.items() if v}}
        filled.append("specs")
    st.session_state.f_nonce += 1
    missing = [f for f in ("name", "price", "image") if f not in filled]
    msg = f"Filled in: {', '.join(filled)}."
    if missing:
        msg += f" Couldn't find: {', '.join(missing)}, please add by hand."
    st.session_state.f_msg = ("success" if not missing else "info", msg)


@st.dialog("Item", width="large")
def _dialog(profile_id: str) -> None:
    d = state.db()
    cats = profile_categories(d, profile_id)
    editing = get_by_id(d["items"], st.session_state.f_item_id) if st.session_state.f_item_id else None

    st.markdown(f"#### {'Edit item' if editing else 'Add to wishlist'}")
    c1, c2 = st.columns([5, 1.3], vertical_alignment="bottom")
    c1.text_input("Shop link", key=_k("url"), placeholder="Paste a product page URL, e.g. https://www.thomann.de/…")
    c2.button("✨ Fetch details", on_click=_do_fetch, use_container_width=True, type="primary")
    if st.session_state.f_msg:
        kind, text = st.session_state.f_msg
        getattr(st, kind)(text)
    st.caption("Fetching reads the shop page automatically. Anything it misses, or the whole item, "
               "can be filled in by hand below.")

    st.divider()
    left, right = st.columns([3, 2], gap="large")
    with left:
        st.text_input("Name *", key=_k("name"))
        a, b = st.columns(2)
        a.text_input("Brand", key=_k("brand"))
        b.number_input("Price (€)", min_value=0.0, step=1.0, format="%.2f", key=_k("price"))
        st.text_input("Price note", key=_k("price_note"), placeholder="e.g. used, on sale until 30/11")
        cat_names = [c["name"] for c in cats] + [NEW_CAT]
        if st.session_state.get(_k("category")) not in cat_names:
            st.session_state[_k("category")] = cat_names[0]
        a, b = st.columns(2)
        a.selectbox("Category", cat_names, key=_k("category"))
        if st.session_state[_k("category")] == NEW_CAT:
            b.text_input("New category name", key=_k("new_cat"), placeholder="e.g. Guitars")
    with right:
        st.text_input("Image URL", key=_k("image"), placeholder="Right-click an image → Copy image address")
        img = (st.session_state.get(_k("image")) or "").strip()
        if img:
            st.markdown(f'<div class="wl-img" style="border-radius:14px;overflow:hidden">'
                        f'<div class="ph">🖼️</div>{img_div(img)}</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown('<div class="wl-img" style="border-radius:14px"><div class="ph">🖼️</div></div>',
                        unsafe_allow_html=True)

    a, b, c, e = st.columns(4)
    a.selectbox("Priority", PRIORITIES, key=_k("priority"))
    b.selectbox("Status", STATUSES, key=_k("status"))
    c.date_input("Buy by (optional)", key=_k("target"), format="DD/MM/YYYY")
    e.number_input("Saved so far (€)", min_value=0.0, step=10.0, format="%.2f", key=_k("saved"))

    # --- characteristics
    sel = st.session_state[_k("category")]
    cat = next((c for c in cats if c["name"] == sel), None)
    if cat:
        template = cat["spec_fields"]
    else:
        template = make_category(profile_id, st.session_state.get(_k("new_cat")) or "")["spec_fields"]
    specs = st.session_state.f_specs
    rows = [{"Characteristic": k, "Value": specs.get(k, "")} for k in template]
    rows += [{"Characteristic": k, "Value": v} for k, v in specs.items() if k not in template]
    st.markdown("**Main characteristics**")
    edited = st.data_editor(pd.DataFrame(rows, columns=["Characteristic", "Value"]), num_rows="dynamic",
                            use_container_width=True, hide_index=True,
                            key=f"f_specs_editor_{st.session_state.f_nonce}_{sel}",
                            column_config={"Characteristic": st.column_config.TextColumn(width="medium"),
                                           "Value": st.column_config.TextColumn(width="large")})
    st.text_area("Notes", key=_k("notes"), height=80)

    st.write("")
    s1, s2, _ = st.columns([1.2, 1, 3])
    if s1.button("💾 Save", type="primary", use_container_width=True):
        name = (st.session_state.get(_k("name")) or "").strip()
        if not name:
            st.error("Please give the item a name.")
            return
        if sel == NEW_CAT:
            new_name = (st.session_state.get(_k("new_cat")) or "").strip()
            if not new_name:
                st.error("Please name the new category.")
                return
            existing = next((c for c in cats if c["name"].lower() == new_name.lower()), None)
            cat = existing or make_category(profile_id, new_name, order=len(cats))
            if not existing:
                d["categories"].append(cat)
        new_specs = {}
        for _, r in edited.iterrows():
            k = str(r.get("Characteristic") or "").strip()
            v = r.get("Value")
            if k and v is not None and str(v).strip() and str(v) != "nan":
                new_specs[k] = str(v).strip()
        target = st.session_state.get(_k("target"))
        fields = dict(
            name=name, brand=(st.session_state.get(_k("brand")) or "").strip(),
            price=float(st.session_state.get(_k("price")) or 0),
            price_note=(st.session_state.get(_k("price_note")) or "").strip(),
            url=(st.session_state.get(_k("url")) or "").strip(),
            image=(st.session_state.get(_k("image")) or "").strip(),
            specs=new_specs, priority=st.session_state[_k("priority")], status=st.session_state[_k("status")],
            target_date=target.isoformat() if target else None,
            saved_so_far=float(st.session_state.get(_k("saved")) or 0),
            notes=(st.session_state.get(_k("notes")) or "").strip(),
        )
        if editing:
            old_cat = editing["category_id"]
            if old_cat != cat["id"]:
                fields["rank"] = len(category_items(d, cat["id"])) + 1
            if fields["status"] == "Bought" and editing.get("status") != "Bought":
                from datetime import date
                fields["bought_at"] = date.today().isoformat()
                fields["bought_price"] = fields["price"]
            editing.update(fields, category_id=cat["id"])
            touch(editing)
            renumber(d, cat["id"])
            if old_cat != cat["id"]:
                renumber(d, old_cat)
            ok = state.commit(f"edit: {name}")
        else:
            item = make_item(profile_id, cat["id"], rank=len(category_items(d, cat["id"])) + 1, **fields)
            d["items"].append(item)
            renumber(d, cat["id"])
            ok = state.commit(f"add: {name} ({cat['name']})", toast=f"Added {name} ✓")
        if ok:
            st.rerun()
    if s2.button("Cancel", use_container_width=True):
        st.rerun()

"""Tab 1: compare items side by side inside each category."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from core import state
from core.models import (ACTIVE_STATUSES, PRIORITIES, category_items, delete_obj, get_by_id,
                         move_item, renumber, touch)
from core.theme import card_html, empty_state, eur, section
from views.item_form import open_item_dialog

COLS = 4


def _move(item_id: str, delta: int) -> None:
    d = state.db()
    move_item(d, item_id, delta)
    it = get_by_id(d["items"], item_id)
    state.commit(f"rank: {it['name']}", toast=None)


def _set_status(item_id: str, status: str) -> None:
    d = state.db()
    it = get_by_id(d["items"], item_id)
    it["status"] = status
    if status == "Bought":
        it["bought_at"] = date.today().isoformat()
        it["bought_price"] = it.get("price")
    touch(it)
    renumber(d, it["category_id"])
    state.commit(f"status {status}: {it['name']}", toast=f"{it['name']} → {status}")


def _delete(item_id: str) -> None:
    d = state.db()
    it = get_by_id(d["items"], item_id)
    delete_obj(d, "items", item_id)
    renumber(d, it["category_id"])
    state.commit(f"delete: {it['name']}", toast=f"Deleted {it['name']}")


def _cards(items: list[dict], cat: dict, cheapest_id: str | None, profile_id: str) -> None:
    for row_start in range(0, len(items), COLS):
        cols = st.columns(COLS, gap="medium")
        for col, it in zip(cols, items[row_start:row_start + COLS]):
            with col:
                st.markdown(card_html(it, cat["icon"], cat["spec_fields"], it["id"] == cheapest_id),
                            unsafe_allow_html=True)
                active = it["status"] in ACTIVE_STATUSES
                b1, b2, b3, b4 = st.columns(4, gap="small")
                b1.button("↑", key=f"up_{it['id']}", help="Rank higher", on_click=_move, args=(it["id"], -1),
                          use_container_width=True, disabled=not active or it.get("rank") == 1)
                b2.button("↓", key=f"dn_{it['id']}", help="Rank lower", on_click=_move, args=(it["id"], 1),
                          use_container_width=True, disabled=not active)
                if it.get("url"):
                    b3.link_button("↗", it["url"], help="Open shop page", use_container_width=True)
                else:
                    b3.button("↗", key=f"ln_{it['id']}", disabled=True, use_container_width=True)
                with b4.popover("⋯", use_container_width=True):
                    if st.button("✏️ Edit", key=f"ed_{it['id']}", use_container_width=True):
                        open_item_dialog(profile_id, it)
                    if it["status"] != "Bought":
                        st.button("✅ Mark as bought", key=f"bo_{it['id']}", on_click=_set_status,
                                  args=(it["id"], "Bought"), use_container_width=True)
                    if it["status"] in ("Bought", "Dropped"):
                        st.button("↩️ Back to wishlist", key=f"re_{it['id']}", on_click=_set_status,
                                  args=(it["id"], "Wishlist"), use_container_width=True)
                    else:
                        st.button("🚫 Drop it", key=f"dr_{it['id']}", on_click=_set_status,
                                  args=(it["id"], "Dropped"), use_container_width=True)
                    st.button("🗑️ Delete", key=f"de_{it['id']}", on_click=_delete, args=(it["id"],),
                              use_container_width=True)
                st.write("")


def _table(items: list[dict], cat: dict, cheapest_id: str | None) -> None:
    spec_keys = list(cat["spec_fields"])
    for it in items:
        for k in (it.get("specs") or {}):
            if k not in spec_keys:
                spec_keys.append(k)
    rows = []
    for it in items:
        row = {"Image": it.get("image") or None, "Rank": it.get("rank"),
               "Name": ("💰 " if it["id"] == cheapest_id else "") + (it.get("name") or ""),
               "Brand": it.get("brand"), "Price": float(it.get("price") or 0),
               "Priority": it.get("priority"), "Status": it.get("status")}
        for k in spec_keys:
            row[k] = (it.get("specs") or {}).get(k, "")
        row["Link"] = it.get("url") or None
        rows.append(row)
    df = pd.DataFrame(rows)
    df = df.loc[:, [c for c in df.columns if c in ("Image", "Rank", "Name", "Price", "Link")
                    or df[c].astype(str).str.len().gt(0).any()]]
    st.dataframe(df, hide_index=True, use_container_width=True, row_height=72,
                 column_config={
                     "Image": st.column_config.ImageColumn(width="small"),
                     "Rank": st.column_config.NumberColumn(width="small", format="#%d"),
                     "Name": st.column_config.TextColumn(width="medium"),
                     "Price": st.column_config.NumberColumn(format="%.2f €"),
                     "Link": st.column_config.LinkColumn(display_text="open ↗", width="small"),
                 })


def render(profile_id: str, cat_filter: str | None) -> None:
    d = state.db()
    from core.models import profile_categories
    cats = profile_categories(d, profile_id)
    if cat_filter:
        cats = [c for c in cats if c["id"] == cat_filter]
    if not cats:
        empty_state("🎁", "Nothing here yet", "Add your first item. Paste a shop link and the details fill in.")
        st.write("")
        if st.button("➕ Add your first item", type="primary"):
            open_item_dialog(profile_id)
        return

    c1, c2, c3 = st.columns([1.3, 2.5, 1.4], vertical_alignment="center")
    view = c1.segmented_control("View", ["Cards", "Table"], default="Cards", key="cmp_view",
                                label_visibility="collapsed") or "Cards"
    prio = c2.pills("Priority", PRIORITIES, selection_mode="multi", key="cmp_prio", label_visibility="collapsed")
    hide_done = c3.toggle("Hide bought & dropped", value=True, key="cmp_hide")

    for cat in cats:
        items = category_items(d, cat["id"])
        if hide_done:
            items = [i for i in items if i["status"] in ACTIVE_STATUSES]
        if prio:
            items = [i for i in items if i["priority"] in prio]
        active_total = sum(float(i.get("price") or 0) for i in items if i["status"] in ACTIVE_STATUSES)
        h1, h2 = st.columns([6, 1], vertical_alignment="bottom")
        with h1:
            section(f"{cat['icon']}  {cat['name']}",
                    f"{len(items)} item{'s' if len(items) != 1 else ''} · {eur(active_total)}")
        if h2.button("➕ Add", key=f"add_{cat['id']}", use_container_width=True):
            open_item_dialog(profile_id, category_id=cat["id"])
        if not items:
            st.caption("No items match the filters.")
            continue
        priced = [i for i in items if i["status"] in ACTIVE_STATUSES and float(i.get("price") or 0) > 0]
        cheapest = min(priced, key=lambda i: i["price"])["id"] if len(priced) > 1 else None
        if view == "Table":
            _table(items, cat, cheapest)
        else:
            _cards(items, cat, cheapest, profile_id)

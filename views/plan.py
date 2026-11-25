"""Tab 2: when to buy."""
from __future__ import annotations

from collections import defaultdict
from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from core import state
from core.calc import date_order
from core.models import (ACTIVE_STATUSES, PRIORITIES, STATUSES, get_by_id, parse_date,
                         profile_categories, profile_items, renumber, touch)
from core.theme import ACCENT, PRIMARY, empty_state, eur, fmt_month, section, stat


def render(profile_id: str, cat_filter: str | None) -> None:
    d = state.db()
    today = date.today()
    cats = {c["id"]: c for c in profile_categories(d, profile_id)}
    items = [i for i in profile_items(d, profile_id) if i["status"] in ACTIVE_STATUSES]
    if cat_filter:
        items = [i for i in items if i["category_id"] == cat_filter]
    if not items:
        empty_state("🗓️", "No active items to plan", "Add items in the Compare tab first.")
        return

    dated = [i for i in items if parse_date(i.get("target_date"))]
    undated = [i for i in items if not parse_date(i.get("target_date"))]
    overdue = [i for i in dated if parse_date(i["target_date"]) < today]
    next90 = [i for i in dated if 0 <= (parse_date(i["target_date"]) - today).days <= 90]

    c = st.columns(4, gap="medium")
    c[0].markdown(stat("Planned purchases", str(len(dated)), eur(sum(i["price"] for i in dated))), unsafe_allow_html=True)
    c[1].markdown(stat("Next 90 days", eur(sum(i["price"] for i in next90)), f"{len(next90)} items"), unsafe_allow_html=True)
    c[2].markdown(stat("Overdue", str(len(overdue)), "past their date, not bought",
                       "wl-bad" if overdue else ""), unsafe_allow_html=True)
    c[3].markdown(stat("No date yet", str(len(undated)), eur(sum(i["price"] for i in undated))), unsafe_allow_html=True)

    # --- monthly spend chart
    if dated:
        section("Spending by month")
        by_month: dict[date, float] = defaultdict(float)
        for i in dated:
            t = parse_date(i["target_date"])
            by_month[date(t.year, t.month, 1)] += float(i["price"] or 0)
        cdf = pd.DataFrame([{"Month": m, "Label": fmt_month(m), "Total": v} for m, v in sorted(by_month.items())])
        chart = alt.Chart(cdf).mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color=PRIMARY, size=34).encode(
            x=alt.X("Label:N", sort=list(cdf["Label"]), title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Total:Q", title="€"),
            tooltip=[alt.Tooltip("Label:N", title="Month"), alt.Tooltip("Total:Q", title="Total €", format=",.2f")],
        ).properties(height=260)
        st.altair_chart(chart, use_container_width=True)
        for m, v in sorted(by_month.items()):
            names = [i["name"] for i in dated if parse_date(i["target_date"]).replace(day=1) == m]
            flag = " ⚠️ overdue" if m < today.replace(day=1) else ""
            st.markdown(f"**{fmt_month(m)}**: {eur(v)} &nbsp;·&nbsp; <span style='color:#7A7F87'>"
                        f"{', '.join(names)}</span>{flag}", unsafe_allow_html=True)

    # --- editable schedule
    section("Schedule", "edit dates, status and priority directly in the table")
    rows = []
    for i in date_order(items):
        t = parse_date(i.get("target_date"))
        rows.append({"id": i["id"], "Item": i["name"],
                     "Category": f"{cats[i['category_id']]['icon']} {cats[i['category_id']]['name']}" if i["category_id"] in cats else "",
                     "Price": float(i.get("price") or 0), "Priority": i["priority"], "Status": i["status"],
                     "Buy by": t, "Flag": "⚠️ overdue" if t and t < today else ("— no date" if not t else "")})
    df = pd.DataFrame(rows)
    edited = st.data_editor(
        df, hide_index=True, use_container_width=True, key=f"plan_editor_{profile_id}_{cat_filter}",
        disabled=["id", "Item", "Category", "Price", "Flag"],
        column_order=["Item", "Category", "Price", "Priority", "Status", "Buy by", "Flag"],
        column_config={
            "Price": st.column_config.NumberColumn(format="%.2f €"),
            "Priority": st.column_config.SelectboxColumn(options=PRIORITIES, required=True),
            "Status": st.column_config.SelectboxColumn(options=STATUSES, required=True),
            "Buy by": st.column_config.DateColumn(format="DD/MM/YYYY"),
        })
    if st.button("💾 Save schedule changes", type="primary"):
        changed = 0
        for _, r in edited.iterrows():
            it = get_by_id(d["items"], r["id"])
            if not it:
                continue
            new_t = r["Buy by"]
            new_t = None if new_t is None or pd.isna(new_t) else pd.Timestamp(new_t).date().isoformat()
            if (it["priority"], it["status"], it.get("target_date")) != (r["Priority"], r["Status"], new_t):
                if r["Status"] == "Bought" and it["status"] != "Bought":
                    it["bought_at"] = today.isoformat()
                    it["bought_price"] = it.get("price")
                it.update(priority=r["Priority"], status=r["Status"], target_date=new_t)
                touch(it)
                renumber(d, it["category_id"])
                changed += 1
        if changed:
            state.commit(f"schedule: {changed} items", toast=f"Saved {changed} change(s) ✓")
            st.rerun()
        else:
            st.toast("Nothing changed")

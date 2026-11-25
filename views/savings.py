"""Tab 3: how much to save."""
from __future__ import annotations

from datetime import date

import altair as alt
import pandas as pd
import streamlit as st

from core import state
from core.calc import (active, affordability_plan, date_order, priority_order,
                       required_monthly_total, savings_row)
from core.models import get_by_id, profile_categories, profile_items, touch
from core.theme import ACCENT, PRIMARY, empty_state, eur, fmt_date, fmt_month, section, stat


def render(profile_id: str, cat_filter: str | None) -> None:
    d = state.db()
    today = date.today()
    prof = get_by_id(d["profiles"], profile_id)
    cats = {c["id"]: c for c in profile_categories(d, profile_id)}
    items = active(profile_items(d, profile_id))
    if cat_filter:
        items = [i for i in items if i["category_id"] == cat_filter]
    if not items:
        empty_state("🐷", "Nothing to save for", "Add items in the Compare tab first.")
        return

    # --- budget
    b1, b2 = st.columns([1, 3], vertical_alignment="bottom")
    budget = b1.number_input("My monthly savings budget (€)", min_value=0.0, step=25.0,
                             value=float(prof.get("monthly_budget") or 0), key=f"budget_{profile_id}")
    if budget != float(prof.get("monthly_budget") or 0):
        prof["monthly_budget"] = budget
        touch(prof)
        state.commit(f"budget: {prof['name']}", toast="Budget saved ✓")

    total_price = sum(float(i.get("price") or 0) for i in items)
    total_saved = sum(float(i.get("saved_so_far") or 0) for i in items)
    total_left = sum(savings_row(i, today).remaining for i in items)
    need = required_monthly_total(items, today)
    fits = budget >= need - 0.005
    c = st.columns(4, gap="medium")
    c[0].markdown(stat("Still needed", eur(total_left), f"of {eur(total_price)} total"), unsafe_allow_html=True)
    c[1].markdown(stat("Already saved", eur(total_saved),
                       f"{(total_saved / total_price * 100 if total_price else 0):.0f}% overall"), unsafe_allow_html=True)
    c[2].markdown(stat("Needed per month", eur(need, 0), "to hit every Buy-by date"), unsafe_allow_html=True)
    if budget > 0:
        diff = budget - need
        c[3].markdown(stat("Budget check", "On track ✓" if fits else f"Short {eur(-diff, 0)}/mo",
                           f"budget {eur(budget, 0)}/month", "wl-good" if fits else "wl-bad"), unsafe_allow_html=True)
    else:
        c[3].markdown(stat("Budget check", "—", "set a monthly budget"), unsafe_allow_html=True)

    # --- per item
    section("Per item")
    rows = []
    for i in date_order(items):
        r = savings_row(i, today)
        cat = cats.get(i["category_id"], {})
        rows.append({
            "Item": f"{cat.get('icon', '')} {i['name']}", "Price": float(i.get("price") or 0),
            "Saved": float(i.get("saved_so_far") or 0), "Progress": r.progress, "Left": r.remaining,
            "Buy by": fmt_date(date.fromisoformat(i["target_date"])) if i.get("target_date") else "—",
            "Months left": ("overdue" if r.overdue else str(r.months_left)) if r.months_left is not None else "—",
            "Per month": eur(r.per_month) if r.per_month is not None else "—",
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True, column_config={
        "Price": st.column_config.NumberColumn(format="%.2f €"),
        "Saved": st.column_config.NumberColumn(format="%.2f €"),
        "Left": st.column_config.NumberColumn(format="%.2f €"),
        "Per month": st.column_config.TextColumn(help="Needed per month to reach the Buy-by date"),
        "Progress": st.column_config.ProgressColumn(min_value=0, max_value=1, format="percent"),
    })

    # --- log savings
    with st.expander("🐷 Log money put aside"):
        f1, f2, f3 = st.columns([3, 1.2, 1], vertical_alignment="bottom")
        opts = {i["id"]: f"{cats.get(i['category_id'], {}).get('icon', '')} {i['name']}" for i in items}
        iid = f1.selectbox("For", list(opts), format_func=opts.get, key="log_item")
        amt = f2.number_input("Amount (€)", step=10.0, value=0.0, key="log_amt",
                              help="Use a negative number to take money out")
        if f3.button("Add", type="primary", use_container_width=True) and amt:
            it = get_by_id(d["items"], iid)
            it["saved_so_far"] = max(0.0, float(it.get("saved_so_far") or 0) + amt)
            if it["status"] == "Wishlist":
                it["status"] = "Saving"
            touch(it)
            if state.commit(f"saved {amt:+.2f}: {it['name']}", toast=f"{eur(amt)} logged for {it['name']} ✓"):
                st.rerun()

    # --- affordability planner
    section("What can I afford, and when?", "funds items one by one with your monthly budget")
    if budget <= 0:
        st.info("Set a monthly savings budget above to see when each item becomes affordable.")
        return
    order = st.segmented_control("Order", ["Priority & rank", "Buy-by date"], default="Priority & rank",
                                 key="plan_order") or "Priority & rank"
    corder = {cid: n for n, cid in enumerate(cats)}
    ordered = priority_order(items, corder) if order == "Priority & rank" else date_order(items)
    plan = affordability_plan(ordered, budget, today)
    prows, cum = [], 0.0
    for n, p in enumerate(plan, start=1):
        it = p["item"]
        cum += float(it.get("price") or 0)
        tgt = it.get("target_date")
        late = bool(p["month"] and tgt and p["month"] > date.fromisoformat(tgt).replace(day=1))
        prows.append({"#": n, "Item": f"{cats.get(it['category_id'], {}).get('icon', '')} {it['name']}",
                      "Priority": it["priority"], "Price": float(it.get("price") or 0),
                      "Affordable from": fmt_month(p["month"]) if p["month"] else "20+ years 😅",
                      "vs. Buy-by": ("⚠️ later than planned" if late else ("✓" if tgt else "")),
                      "_m": p["month"], "Cumulative": cum})
    pdf = pd.DataFrame(prows)
    st.dataframe(pdf.drop(columns=["_m"]), hide_index=True, use_container_width=True, column_config={
        "Price": st.column_config.NumberColumn(format="%.2f €"),
        "Cumulative": st.column_config.NumberColumn(format="%.2f €"),
    })
    reach = pdf[pdf["_m"].notna()].copy()
    if not reach.empty:
        reach["Month"] = pd.to_datetime(reach["_m"])
        base = alt.Chart(reach).encode(x=alt.X("Month:T", title=None, axis=alt.Axis(format="%b %Y")))
        line = base.mark_line(interpolate="step-after", color=PRIMARY, strokeWidth=2.5).encode(
            y=alt.Y("Cumulative:Q", title="Cumulative spend (€)"))
        pts = base.mark_circle(size=110, color=ACCENT).encode(
            y="Cumulative:Q",
            tooltip=[alt.Tooltip("Item:N"), alt.Tooltip("Affordable from:N"), alt.Tooltip("Price:Q", format=",.2f")])
        st.altair_chart((line + pts).properties(height=300), use_container_width=True)
    st.caption("Estimate: money already saved on an item counts towards it, and your budget is added "
               "once a month starting next month.")

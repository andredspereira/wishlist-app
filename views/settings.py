"""Settings: people, categories, backup."""
from __future__ import annotations

import json
from datetime import date

import streamlit as st

from core import state
from core.models import (PROFILE_EMOJIS, category_items, delete_obj, empty_db, get_by_id,
                         make_category, make_item, make_profile, merge, profile_categories,
                         profile_items, touch)
from core.theme import section


def render(profile_id: str) -> None:
    d = state.db()
    prof = get_by_id(d["profiles"], profile_id)

    section("People")
    for p in d["profiles"]:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([.8, 3, 1.4, 1], vertical_alignment="bottom")
            em = c1.selectbox("Icon", PROFILE_EMOJIS, index=PROFILE_EMOJIS.index(p["emoji"]) if p["emoji"] in PROFILE_EMOJIS else 0,
                              key=f"pe_{p['id']}")
            nm = c2.text_input("Name", p["name"], key=f"pn_{p['id']}")
            if c3.button("Save", key=f"ps_{p['id']}", use_container_width=True) and nm.strip():
                p.update(name=nm.strip(), emoji=em)
                touch(p)
                state.commit(f"profile: {p['name']}")
                st.rerun()
            n_items = len(profile_items(d, p["id"]))
            with c4.popover("🗑️", use_container_width=True, disabled=len(d["profiles"]) == 1):
                st.write(f"Delete **{p['name']}** and their {n_items} item(s)? This can't be undone.")
                if st.button("Yes, delete", key=f"pd_{p['id']}", type="primary"):
                    for it in profile_items(d, p["id"]):
                        delete_obj(d, "items", it["id"])
                    for c in profile_categories(d, p["id"]):
                        delete_obj(d, "categories", c["id"])
                    delete_obj(d, "profiles", p["id"])
                    state.commit(f"delete profile: {p['name']}")
                    st.session_state.pop("profile_id", None)
                    st.rerun()

    section(f"{prof['name']}'s categories", "rename, set the icon and choose which characteristics to compare")
    cats = profile_categories(d, profile_id)
    if not cats:
        st.caption("No categories yet. They're created when you add an item.")
    for n, c in enumerate(cats):
        with st.expander(f"{c['icon']}  {c['name']}  ·  {len(category_items(d, c['id']))} items"):
            a, b, e = st.columns([.8, 3, 1.2], vertical_alignment="bottom")
            icon = a.text_input("Icon", c["icon"], key=f"ci_{c['id']}", max_chars=4)
            name = b.text_input("Name", c["name"], key=f"cn_{c['id']}")
            order = e.number_input("Position", 1, len(cats), n + 1, key=f"co_{c['id']}")
            fields = st.text_area("Characteristics to compare (one per line)", "\n".join(c["spec_fields"]),
                                  key=f"cf_{c['id']}", height=150)
            s1, s2, _ = st.columns([1, 1, 3])
            if s1.button("Save", key=f"cs_{c['id']}", type="primary", use_container_width=True):
                c.update(icon=icon.strip() or c["icon"], name=name.strip() or c["name"],
                         spec_fields=[f.strip() for f in fields.splitlines() if f.strip()])
                others = [x for x in cats if x["id"] != c["id"]]
                others.insert(int(order) - 1, c)
                for k, x in enumerate(others):
                    x["order"] = k
                    touch(x)
                state.commit(f"category: {c['name']}")
                st.rerun()
            n_items = len(category_items(d, c["id"]))
            with s2.popover("🗑️ Delete", use_container_width=True):
                st.write(f"Delete **{c['name']}**" + (f" and its {n_items} item(s)?" if n_items else "?"))
                if st.button("Yes, delete", key=f"cd_{c['id']}", type="primary"):
                    for it in category_items(d, c["id"]):
                        delete_obj(d, "items", it["id"])
                    delete_obj(d, "categories", c["id"])
                    state.commit(f"delete category: {c['name']}")
                    st.rerun()

    section("Backup & data")
    st.caption(f"Data is stored in: **{state.store().label}**.")
    c1, c2, c3 = st.columns(3)
    c1.download_button("⬇️ Export all (JSON)", json.dumps(d, ensure_ascii=False, indent=1),
                       file_name=f"wishlists-{date.today().isoformat()}.json", mime="application/json",
                       use_container_width=True)
    if c2.button("🔄 Reload from storage", use_container_width=True):
        state.reload()
        st.rerun()
    if c3.button("🎁 Add demo items", use_container_width=True, help=f"Adds a few example items to {prof['name']}"):
        _demo(d, profile_id)
        state.commit("demo data")
        st.rerun()
    up = st.file_uploader("Import a JSON backup (merged with current data)", type="json")
    if up and st.button("Import", type="primary"):
        try:
            incoming = json.loads(up.getvalue())
            assert all(k in incoming for k in empty_db())
        except Exception:
            st.error("That doesn't look like a wishlist backup.")
        else:
            st.session_state.db = merge(d, incoming)
            state.commit("import backup")
            st.rerun()


def _demo(d: dict, pid: str) -> None:
    cats = {c["name"]: c for c in profile_categories(d, pid)}

    def cat(name):
        if name not in cats:
            cats[name] = make_category(pid, name, order=len(cats))
            d["categories"].append(cats[name])
        return cats[name]

    g, k, cl = cat("Guitars"), cat("Cookware"), cat("Clothing")
    base = len(category_items(d, g["id"]))
    demo = [
        (g, dict(name="Telecaster Player II", brand="Fender", price=899, priority="Must have",
                 image="https://upload.wikimedia.org/wikipedia/commons/thumb/3/37/Fender_Telecaster_Butterscotch.jpg/320px-Fender_Telecaster_Butterscotch.jpg",
                 specs={"Body wood": "Alder", "Scale length": "25.5\"", "Pickups": "2× Alnico V single coil", "Finish": "Butterscotch"},
                 target_date=date(date.today().year + 1, 3, 1).isoformat(), saved_so_far=250)),
        (g, dict(name="SG Standard", brand="Gibson", price=1699, priority="Want",
                 specs={"Body wood": "Mahogany", "Scale length": "24.75\"", "Pickups": "490R / 490T humbuckers"})),
        (k, dict(name="Cast iron casserole 24 cm", brand="Le Creuset", price=329, priority="Want",
                 specs={"Material": "Enamelled cast iron", "Size / capacity": "4.2 L", "Induction": "Yes", "Oven-safe to": "260 °C"},
                 target_date=date(date.today().year + 1, 1, 15).isoformat())),
        (cl, dict(name="Merino crew-neck jumper", brand="Uniqlo", price=49.9, priority="Nice to have",
                  specs={"Size": "M", "Colour": "Navy", "Material": "100% merino"})),
    ]
    for n, (c, kw) in enumerate(demo):
        d["items"].append(make_item(pid, c["id"], rank=base + n + 1, **kw))
    from core.models import renumber
    for c in (g, k, cl):
        renumber(d, c["id"])

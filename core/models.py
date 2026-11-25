"""Data model helpers. The whole database is one JSON-serialisable dict:

{
  "version": 1,
  "profiles":   [Profile, ...],
  "categories": [Category, ...],
  "items":      [Item, ...],
  "deleted":    [id, ...],          # tombstones so concurrent edits merge safely
}
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone
from typing import Any

PRIORITIES = ["Must have", "Want", "Nice to have"]
STATUSES = ["Wishlist", "Planned", "Saving", "Bought", "Dropped"]
ACTIVE_STATUSES = ["Wishlist", "Planned", "Saving"]

PROFILE_EMOJIS = ["🎸", "🌸", "☕", "🌿", "🎧", "📚", "🍳", "✨", "🧶", "🏔️"]

# Spec templates offered when a category name matches one of these keywords.
SPEC_TEMPLATES: dict[str, tuple[str, list[str]]] = {
    "guitar gear": ("🎛️", ["Type", "Power", "True bypass", "Dimensions", "Connectivity"]),
    "pedal": ("🎛️", ["Type", "Power", "True bypass", "Dimensions", "Connectivity"]),
    "amp": ("🔊", ["Type", "Wattage", "Speakers", "Channels", "Weight"]),
    "guitar": ("🎸", ["Body wood", "Neck", "Scale length", "Pickups", "Bridge", "Finish", "Weight"]),
    "cook": ("🍳", ["Material", "Size / capacity", "Induction", "Oven-safe to", "Dishwasher-safe", "Weight"]),
    "kitchen": ("🍳", ["Material", "Size / capacity", "Induction", "Oven-safe to", "Dishwasher-safe", "Weight"]),
    "office": ("🖇️", ["Type", "Dimensions", "Material", "Colour"]),
    "cloth": ("👕", ["Size", "Colour", "Material", "Fit", "Season"]),
    "shoe": ("👟", ["Size", "Colour", "Material", "Use"]),
    "book": ("📚", ["Author", "Format", "Pages", "Language"]),
    "tech": ("💻", ["Model", "Specs", "Storage", "Colour", "Warranty"]),
}
DEFAULT_TEMPLATE = ("🏷️", ["Type", "Size", "Material", "Colour"])


def new_id() -> str:
    return uuid.uuid4().hex[:12]


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def empty_db() -> dict[str, Any]:
    return {"version": 1, "profiles": [], "categories": [], "items": [], "deleted": []}


def template_for(category_name: str) -> tuple[str, list[str]]:
    n = category_name.lower()
    for key, tpl in SPEC_TEMPLATES.items():
        if key in n:
            return tpl[0], list(tpl[1])
    return DEFAULT_TEMPLATE[0], list(DEFAULT_TEMPLATE[1])


def make_profile(name: str, emoji: str = "✨", monthly_budget: float = 0.0) -> dict:
    return {"id": new_id(), "name": name.strip(), "emoji": emoji,
            "monthly_budget": float(monthly_budget), "updated_at": now_iso()}


def make_category(profile_id: str, name: str, order: int = 0,
                  icon: str | None = None, spec_fields: list[str] | None = None) -> dict:
    t_icon, t_fields = template_for(name)
    return {"id": new_id(), "profile_id": profile_id, "name": name.strip(),
            "icon": icon or t_icon, "spec_fields": spec_fields if spec_fields is not None else t_fields,
            "order": order, "updated_at": now_iso()}


def make_item(profile_id: str, category_id: str, **kw) -> dict:
    item = {
        "id": new_id(), "profile_id": profile_id, "category_id": category_id,
        "name": "", "brand": "", "price": 0.0, "currency": "EUR", "price_note": "",
        "url": "", "image": "", "specs": {}, "rank": 999,
        "priority": "Want", "status": "Wishlist", "target_date": None,
        "saved_so_far": 0.0, "notes": "", "bought_at": None, "bought_price": None,
        "created_at": now_iso(), "updated_at": now_iso(),
    }
    item.update({k: v for k, v in kw.items() if k in item})
    return item


def touch(obj: dict) -> dict:
    obj["updated_at"] = now_iso()
    return obj


def parse_date(v: Any) -> date | None:
    if not v:
        return None
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


# ---------- query helpers ----------

def profile_categories(db: dict, profile_id: str) -> list[dict]:
    return sorted([c for c in db["categories"] if c["profile_id"] == profile_id],
                  key=lambda c: (c.get("order", 0), c["name"].lower()))


def category_items(db: dict, category_id: str) -> list[dict]:
    return sorted([i for i in db["items"] if i["category_id"] == category_id],
                  key=lambda i: i.get("rank", 999))


def profile_items(db: dict, profile_id: str) -> list[dict]:
    return [i for i in db["items"] if i["profile_id"] == profile_id]


def get_by_id(coll: list[dict], _id: str) -> dict | None:
    return next((x for x in coll if x["id"] == _id), None)


def renumber(db: dict, category_id: str) -> None:
    """Make ranks contiguous 1..n inside a category (active items first)."""
    items = category_items(db, category_id)
    active = [i for i in items if i["status"] in ACTIVE_STATUSES]
    rest = [i for i in items if i["status"] not in ACTIVE_STATUSES]
    for n, it in enumerate(active + rest, start=1):
        if it.get("rank") != n:
            it["rank"] = n
            touch(it)


def move_item(db: dict, item_id: str, delta: int) -> None:
    item = get_by_id(db["items"], item_id)
    if not item:
        return
    renumber(db, item["category_id"])
    items = category_items(db, item["category_id"])
    idx = next(n for n, i in enumerate(items) if i["id"] == item_id)
    new_idx = max(0, min(len(items) - 1, idx + delta))
    if new_idx == idx:
        return
    items.insert(new_idx, items.pop(idx))
    for n, it in enumerate(items, start=1):
        it["rank"] = n
        touch(it)


def delete_obj(db: dict, coll_name: str, _id: str) -> None:
    db[coll_name] = [x for x in db[coll_name] if x["id"] != _id]
    if _id not in db["deleted"]:
        db["deleted"].append(_id)


def merge(local: dict, remote: dict) -> dict:
    """Merge two versions of the db: union by id, newest updated_at wins, tombstones respected."""
    out = empty_db()
    out["deleted"] = sorted(set(local.get("deleted", [])) | set(remote.get("deleted", [])))
    dead = set(out["deleted"])
    for coll in ("profiles", "categories", "items"):
        by_id: dict[str, dict] = {}
        for src in (remote.get(coll, []), local.get(coll, [])):
            for obj in src:
                cur = by_id.get(obj["id"])
                if cur is None or obj.get("updated_at", "") >= cur.get("updated_at", ""):
                    by_id[obj["id"]] = obj
        out[coll] = [o for o in by_id.values() if o["id"] not in dead]
    return out

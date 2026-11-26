import base64
import json
from datetime import date

from core.calc import affordability_plan, months_between, priority_order, required_monthly_total, savings_row
from core.fetch import parse_price, parse_product_html
from core.models import empty_db, make_category, make_item, make_profile, merge, move_item, renumber, category_items
from core.storage import GitHubStorage

T = date(2026, 11, 25)


def it(**kw):
    return make_item("p", "c", **kw)


# ---------- calc
def test_months_between():
    assert months_between(date(2026, 11, 25), date(2027, 1, 1)) == 2
    assert months_between(date(2026, 11, 25), date(2026, 11, 30)) == 0


def test_savings_row_cases():
    r = savings_row(it(price=600, saved_so_far=100, target_date="2027-04-10"), T)
    assert r.remaining == 500 and r.months_left == 5 and r.per_month == 100
    r = savings_row(it(price=300, target_date="2026-10-01"), T)
    assert r.overdue and r.per_month == 300
    r = savings_row(it(price=300), T)
    assert r.per_month is None and r.months_left is None
    r = savings_row(it(price=300, saved_so_far=400, target_date="2027-01-01"), T)
    assert r.remaining == 0 and r.per_month == 0 and r.progress == 1


def test_required_total_ignores_bought():
    items = [it(price=200, target_date="2027-01-01"), it(price=999, status="Bought", target_date="2027-01-01")]
    assert required_monthly_total(items, T) == 100


def test_affordability_plan():
    a, b, c = it(name="a", price=300, saved_so_far=300), it(name="b", price=250), it(name="c", price=100)
    plan = affordability_plan([a, b, c], 100, T)
    assert [p["month_index"] for p in plan] == [0, 3, 4]
    assert plan[1]["month"] == date(2027, 2, 1)
    # zero budget: only fully-saved items
    plan = affordability_plan([a, b], 0, T)
    assert plan[0]["month"] is not None and plan[1]["month"] is None


def test_priority_order():
    x = it(name="x", priority="Nice to have", rank=1)
    y = it(name="y", priority="Must have", rank=2)
    z = it(name="z", priority="Must have", rank=1)
    assert [i["name"] for i in priority_order([x, y, z])] == ["z", "y", "x"]


# ---------- models
def test_rank_move_and_renumber():
    db = empty_db()
    cat = make_category("p", "Guitars")
    db["categories"].append(cat)
    for n, name in enumerate("abc"):
        db["items"].append(make_item("p", cat["id"], name=name, rank=n * 5))
    renumber(db, cat["id"])
    assert [i["rank"] for i in category_items(db, cat["id"])] == [1, 2, 3]
    c = category_items(db, cat["id"])[2]
    move_item(db, c["id"], -1)
    assert [i["name"] for i in category_items(db, cat["id"])] == ["a", "c", "b"]


def test_template_and_merge():
    assert "Pickups" in make_category("p", "Electric guitars")["spec_fields"]
    assert "Size" in make_category("p", "Clothing")["spec_fields"]
    p = make_profile("Ana")
    local, remote = empty_db(), empty_db()
    a = make_item("p", "c", name="a"); b = make_item("p", "c", name="b")
    a2 = dict(a, name="a-new", updated_at="2999-01-01T00:00:00+00:00")
    local["items"] = [a2]; local["profiles"] = [p]
    remote["items"] = [a, b]; remote["deleted"] = []
    m = merge(local, remote)
    assert {i["name"] for i in m["items"]} == {"a-new", "b"}
    remote["deleted"] = [b["id"]]
    assert {i["name"] for i in merge(local, remote)["items"]} == {"a-new"}


# ---------- fetch parsing
def test_parse_price():
    assert parse_price("1.234,56 €") == 1234.56
    assert parse_price("€1,234.56") == 1234.56
    assert parse_price("899,00") == 899.0
    assert parse_price("1.299") == 1299.0
    assert parse_price("49.99") == 49.99
    assert parse_price(329) == 329.0
    assert parse_price("abc") is None


def test_parse_jsonld_product():
    html = """<html><head><title>x</title>
    <meta property="og:image" content="/og.jpg">
    <script type="application/ld+json">{"@context":"https://schema.org","@graph":[{"@type":"BreadcrumbList"},
      {"@type":"Product","name":"Fender Player II Telecaster","brand":{"@type":"Brand","name":"Fender"},
       "image":["https://img.example/tele.jpg"],"color":"Butterscotch",
       "offers":{"@type":"Offer","price":"899.00","priceCurrency":"EUR"},
       "additionalProperty":[{"@type":"PropertyValue","name":"Pickups","value":"2x single coil"}]}]}</script>
    </head><body></body></html>"""
    d = parse_product_html(html, "https://shop.example/p/1")
    assert d["name"] == "Fender Player II Telecaster" and d["brand"] == "Fender"
    assert d["price"] == 899.0 and d["currency"] == "EUR"
    assert d["image"] == "https://img.example/tele.jpg"
    assert d["specs"]["Pickups"] == "2x single coil" and d["specs"]["Color"] == "Butterscotch"


def test_parse_meta_only():
    html = """<html><head><meta property="og:title" content="Merino jumper">
    <meta property="og:image" content="/img/j.jpg"><meta property="product:price:amount" content="49,90">
    <meta property="product:price:currency" content="EUR"></head></html>"""
    d = parse_product_html(html, "https://shop.example/x")
    assert d == {"name": "Merino jumper", "image": "https://shop.example/img/j.jpg", "price": 49.9, "currency": "EUR"}


# ---------- GitHub storage (mocked HTTP)
class FakeResp:
    def __init__(self, code, data=None):
        self.status_code, self._d, self.text = code, data or {}, json.dumps(data or {})

    def json(self):
        return self._d


class FakeGH:
    """Minimal in-memory GitHub Contents API."""
    def __init__(self):
        self.headers, self.file, self.sha, self.branches, self.n = {}, None, None, {"main"}, 0

    def get(self, url, params=None, timeout=None):
        if url.endswith("/branches/data"):
            return FakeResp(200 if "data" in self.branches else 404)
        if url.endswith("/repos/u/r"):  # like the real API: a trailing slash would 404
            return FakeResp(200, {"default_branch": "main"})
        if "/git/ref/heads/" in url:
            return FakeResp(200, {"object": {"sha": "abc"}})
        if "/contents/" in url:
            if self.file is None:
                return FakeResp(404)
            return FakeResp(200, {"content": base64.b64encode(self.file).decode(), "sha": self.sha})
        raise AssertionError(url)

    def post(self, url, json=None, timeout=None):
        self.branches.add("data")
        return FakeResp(201)

    def put(self, url, json=None, timeout=None):
        if self.sha and json.get("sha") != self.sha:
            return FakeResp(409)
        self.n += 1
        self.file, self.sha = base64.b64decode(json["content"]), f"sha{self.n}"
        return FakeResp(201, {"content": {"sha": self.sha}})


def test_github_storage_roundtrip_and_conflict():
    gh = FakeGH()
    s1 = GitHubStorage("t", "u/r", session=gh)
    db1 = s1.load()
    assert "data" in gh.branches and db1["items"] == []
    db1["items"].append(make_item("p", "c", name="first"))
    s1.save(db1)
    s2 = GitHubStorage("t", "u/r", session=gh)
    db2 = s2.load()
    db2["items"].append(make_item("p", "c", name="second"))
    s2.save(db2)
    # s1 still has the stale sha → conflict → merge → both items survive
    db1["items"].append(make_item("p", "c", name="third"))
    merged = s1.save(db1)
    assert {i["name"] for i in merged["items"]} == {"first", "second", "third"}
    assert {i["name"] for i in json.loads(gh.file)["items"]} == {"first", "second", "third"}

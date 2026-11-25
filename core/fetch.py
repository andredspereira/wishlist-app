"""Best-effort product details from a shop link.

Reads, in order of reliability: schema.org Product JSON-LD, microdata (itemprop),
OpenGraph / product meta tags, then <title>. Many shops block bots or render prices
with JavaScript, so every field may come back empty — the UI always lets you fix it.
"""
from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

HEADERS = {
    "User-Agent": ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-PT,pt;q=0.9,en;q=0.8",
}


class FetchError(RuntimeError):
    pass


def parse_price(v: Any) -> float | None:
    """'1.234,56 €' / '1,234.56' / '1234' / 1234.5 → float."""
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d,.\-]", "", str(v))
    if not s or not re.search(r"\d", s):
        return None
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):   # 1.234,56
            s = s.replace(".", "").replace(",", ".")
        else:                             # 1,234.56
            s = s.replace(",", "")
    elif "," in s:
        head, _, tail = s.rpartition(",")
        s = f"{head.replace(',', '')}.{tail}" if len(tail) in (1, 2) else s.replace(",", "")
    elif s.count(".") > 1 or re.fullmatch(r"\d{1,3}\.\d{3}", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _walk(obj: Any):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from _walk(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk(v)


def _is_type(node: dict, t: str) -> bool:
    nt = node.get("@type")
    return t in nt if isinstance(nt, list) else nt == t


def _first(v: Any) -> Any:
    if isinstance(v, list):
        return v[0] if v else None
    return v


def _img(v: Any) -> str:
    v = _first(v)
    if isinstance(v, dict):
        v = v.get("url") or v.get("contentUrl")
    return v or ""


def _from_jsonld(soup: BeautifulSoup) -> dict:
    out: dict[str, Any] = {}
    for tag in soup.find_all("script", type=re.compile("ld\\+json", re.I)):
        try:
            data = json.loads(tag.string or tag.get_text() or "")
        except (json.JSONDecodeError, TypeError):
            continue
        for node in _walk(data):
            if not _is_type(node, "Product") and not _is_type(node, "ProductGroup"):
                continue
            out.setdefault("name", node.get("name"))
            brand = _first(node.get("brand"))
            if isinstance(brand, dict):
                brand = brand.get("name")
            out.setdefault("brand", brand)
            out.setdefault("image", _img(node.get("image")))
            out.setdefault("description", node.get("description"))
            offers = node.get("offers")
            if not offers and node.get("hasVariant"):
                offers = _first(node["hasVariant"]).get("offers") if isinstance(_first(node["hasVariant"]), dict) else None
            for off in ([offers] if isinstance(offers, dict) else offers or []):
                if not isinstance(off, dict):
                    continue
                price = off.get("price") or off.get("lowPrice")
                spec = _first(off.get("priceSpecification"))
                if price is None and isinstance(spec, dict):
                    price = spec.get("price")
                if price is not None and out.get("price") is None:
                    out["price"] = parse_price(price)
                    out["currency"] = off.get("priceCurrency") or (spec or {}).get("priceCurrency")
            specs = {}
            for p in node.get("additionalProperty") or []:
                if isinstance(p, dict) and p.get("name") and p.get("value") not in (None, ""):
                    specs[str(p["name"])] = str(p["value"])
            for k in ("color", "material", "size", "model", "weight"):
                val = node.get(k)
                if isinstance(val, dict):
                    val = val.get("value") or val.get("name")
                if val and isinstance(val, (str, int, float)):
                    specs.setdefault(k.capitalize(), str(val))
            if specs:
                out.setdefault("specs", specs)
    return {k: v for k, v in out.items() if v not in (None, "", {})}


def _meta(soup: BeautifulSoup, *names: str) -> str | None:
    for n in names:
        tag = soup.find("meta", attrs={"property": n}) or soup.find("meta", attrs={"name": n}) \
            or soup.find("meta", attrs={"itemprop": n})
        if tag and tag.get("content"):
            return tag["content"].strip()
    return None


def _from_meta(soup: BeautifulSoup) -> dict:
    out: dict[str, Any] = {
        "name": _meta(soup, "og:title", "twitter:title"),
        "image": _meta(soup, "og:image", "og:image:secure_url", "twitter:image", "twitter:image:src"),
        "description": _meta(soup, "og:description", "description"),
        "brand": _meta(soup, "product:brand", "og:brand"),
    }
    price = _meta(soup, "product:price:amount", "og:price:amount", "price")
    cur = _meta(soup, "product:price:currency", "og:price:currency", "priceCurrency")
    if price is None:
        tag = soup.find(attrs={"itemprop": "price"})
        if tag:
            price = tag.get("content") or tag.get_text(" ", strip=True)
    if price is not None:
        out["price"] = parse_price(price)
        out["currency"] = cur
    if not out.get("image"):
        tag = soup.find(attrs={"itemprop": "image"})
        if tag:
            out["image"] = tag.get("content") or tag.get("src") or tag.get("href")
    if not out.get("name") and soup.title:
        out["name"] = soup.title.get_text(strip=True)
    return {k: v for k, v in out.items() if v not in (None, "")}


def parse_product_html(html: str, base_url: str = "") -> dict:
    soup = BeautifulSoup(html, "html.parser")
    data = _from_meta(soup)
    data.update(_from_jsonld(soup))   # JSON-LD wins where present
    if data.get("image"):
        data["image"] = urljoin(base_url, data["image"])
    if data.get("description"):
        data["description"] = re.sub(r"\s+", " ", data["description"]).strip()[:500]
    if data.get("name"):
        data["name"] = re.sub(r"\s+", " ", str(data["name"])).strip()[:150]
    return data


def fetch_product(url: str, timeout: int = 12) -> dict:
    url = url.strip()
    if not urlparse(url).scheme:
        url = "https://" + url
    if urlparse(url).scheme not in ("http", "https"):
        raise FetchError("Only http(s) links are supported.")
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout, allow_redirects=True)
    except requests.RequestException as e:
        raise FetchError(f"Couldn't reach the shop ({e.__class__.__name__}).") from e
    if r.status_code in (401, 403, 429, 503):
        raise FetchError(f"The shop blocked the automatic read (HTTP {r.status_code}). "
                         "Please fill in the details by hand.")
    if r.status_code >= 400:
        raise FetchError(f"The shop answered HTTP {r.status_code}.")
    r.encoding = r.encoding or r.apparent_encoding
    data = parse_product_html(r.text, r.url)
    data["url"] = url
    if not data.get("name") and not data.get("price"):
        raise FetchError("No product details found on that page. Please fill them in by hand.")
    return data

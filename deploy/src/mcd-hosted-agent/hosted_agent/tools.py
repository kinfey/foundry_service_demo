"""Deterministic tools backed by the McDonald's MCP service. Subagents expose these to the model."""
import re
import time

from common.mcd_mcp import call_tool

CITY_LANDMARK = {
    "上海": "人民广场", "北京": "王府井", "广州": "天河城", "深圳": "福田", "成都": "春熙路",
    "杭州": "西湖", "南京": "新街口", "武汉": "江汉路", "重庆": "解放碑", "西安": "钟楼",
}
_cache: dict = {}


def _cached(key, ttl, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    _cache[key] = (time.time(), val)
    return val


def search_stores(city: str, keyword: str = "") -> dict:
    keyword = keyword or CITY_LANDMARK.get(city.removesuffix("市"), city)
    r = call_tool("query-nearby-stores", {"beType": 1, "searchType": 2, "city": city, "keyword": keyword})
    data = (r["json"] or {}).get("data") or []
    stores = [
        {"storeCode": s["storeCode"], "name": s["storeName"], "address": s.get("address"),
         "open": s.get("businessStatus")}
        for s in data[:5]
    ]
    return {"city": city, "keyword": keyword, "stores": stores}


def _price_batch(store_code: str, codes: list[str]) -> list[dict]:
    r = call_tool("calculate-price", {
        "storeCode": store_code, "orderType": 1, "beType": 1,
        "items": [{"productCode": c, "quantity": 1} for c in codes],
    })
    d = (r["json"] or {}).get("data") or {}
    return [
        {"code": p["productCode"], "name": p["productName"],
         "price": p["subtotal"] / 100, "original_price": p["originalSubtotal"] / 100}
        for p in d.get("productList", [])
    ]


def get_city_meals(city: str, keyword: str = "", max_items: int = 40) -> dict:
    """Resolve a store in the city, list its menu codes, price each one. Prices are in CNY (yuan)."""
    def run():
        found = search_stores(city, keyword)
        store = next((s for s in found["stores"] if s["open"]), found["stores"][0] if found["stores"] else None)
        if not store:
            return {"city": city, "error": "no store found"}
        menu = (call_tool("query-meals", {"storeCode": store["storeCode"], "orderType": 1, "beType": 1})["json"] or {})
        codes: list[str] = []
        for cat in (menu.get("data") or {}).get("categories", []):
            for m in cat.get("meals", []):
                if m["code"] not in codes:
                    codes.append(m["code"])
        meals: list[dict] = []
        for i in range(0, min(len(codes), max_items), 10):
            chunk = codes[i:i + 10]
            try:
                meals += _price_batch(store["storeCode"], chunk)
            except Exception:
                for c in chunk:
                    try:
                        meals += _price_batch(store["storeCode"], [c])
                    except Exception:
                        pass
        return {"city": city, "store": store, "meal_count": len(meals), "meals": meals}
    return _cached(("meals", city, keyword, max_items), 600, run)


def _norm(name: str) -> str:
    return re.sub(r"[\s（）()·]", "", name)


def compare_prices(meals_by_city: dict[str, dict], only_combos: bool = True) -> dict:
    """Group identical meal names across cities and compute the price spread."""
    groups: dict[str, dict] = {}
    for city, data in meals_by_city.items():
        for m in data.get("meals", []):
            if only_combos and "套餐" not in m["name"] and "件套" not in m["name"] and "餐" not in m["name"]:
                continue
            g = groups.setdefault(_norm(m["name"]), {"name": m["name"], "prices": {}})
            g["prices"][city] = m["price"]
    rows = []
    for g in groups.values():
        if len(g["prices"]) < 2:
            continue
        lo, hi = min(g["prices"].values()), max(g["prices"].values())
        rows.append({
            "name": g["name"], "prices": g["prices"], "cheapest_city": min(g["prices"], key=g["prices"].get),
            "min": lo, "max": hi, "spread": round(hi - lo, 2),
        })
    rows.sort(key=lambda r: -r["spread"])
    return {"cities": list(meals_by_city), "common_meals": len(rows), "rows": rows}


def get_claimable_coupons() -> dict:
    r = call_tool("available-coupons")
    titles = re.findall(r"优惠券标题：(.+?) \\", r["text"])
    return {"claimable_coupons": titles}


def get_store_coupons(store_code: str) -> dict:
    r = call_tool("query-store-coupons", {"storeCode": store_code, "orderType": 1, "beType": 1})
    data = (r["json"] or {}).get("data") or []
    return {"store_code": store_code, "owned_coupons": [
        {"title": c.get("title"), "products": [p.get("productName") for p in c.get("products", [])]} for c in data
    ]}

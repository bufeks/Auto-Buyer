import json
import requests
from typing import Any, Dict, List
from .models import Item

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}
_PAGE_SIZE = 250  # Shopify の最大値


def scrape_shopify(site_config: Dict[str, Any]) -> List[Item]:
    """Shopify の products.json を全ページ取得してアイテムを返す。"""
    site_name = site_config["name"]
    base_url = site_config["url"].rstrip("/")
    collection = site_config.get("collection")

    if collection:
        base_endpoint = f"{base_url}/collections/{collection}/products.json"
    else:
        base_endpoint = f"{base_url}/products.json"

    vendor_filter = site_config.get("vendor_filter", "").lower()
    body_filter = site_config.get("body_filter", "").lower()

    all_products = []
    page = 1
    while True:
        url = f"{base_endpoint}?limit={_PAGE_SIZE}&page={page}"
        resp = requests.get(url, headers=_HEADERS, timeout=30)
        resp.raise_for_status()
        products = resp.json().get("products", [])
        raw_count = len(products)
        if not raw_count:
            break
        if vendor_filter:
            products = [p for p in products if vendor_filter in p.get("vendor", "").lower()]
        if body_filter:
            products = [p for p in products if body_filter in p.get("body_html", "").lower()]
        all_products.extend(products)
        if raw_count < _PAGE_SIZE:
            break
        page += 1

    items: List[Item] = []
    for product in all_products:
        variants = product.get("variants", [])
        available_variants = [v for v in variants if v.get("available")]
        in_stock = bool(available_variants)

        title = product.get("title", "")
        vendor = product.get("vendor", "")
        handle = product.get("handle", "")

        if vendor and not title.lower().startswith(vendor.lower()):
            name = f"{vendor} {title}".strip()
        else:
            name = title

        price_variants = available_variants if in_stock else variants
        prices = [float(v["price"]) for v in price_variants if v.get("price")]
        if not prices:
            price = None
        else:
            # 割引率が正しく出るよう、セール価格と通常価格は同じバリアントの組で扱う
            sale_pairs = [
                (float(v["price"]), float(v["compare_at_price"]))
                for v in price_variants
                if v.get("price") and v.get("compare_at_price")
                and float(v["compare_at_price"]) > float(v["price"])
            ]
            if sale_pairs:
                sale_price, orig_price = min(sale_pairs)
                price = f"¥{int(sale_price):,} (通常¥{int(orig_price):,})"
            else:
                price = f"¥{int(min(prices)):,}"

        images = product.get("images", [])
        image_url = images[0]["src"] if images else None

        item_url = f"{base_url}/products/{handle}"

        published_at = product.get("published_at")  # ISO8601 with tz

        def _variant_label(v: Dict) -> str:
            parts = [v.get(f"option{i}") for i in (1, 2, 3) if v.get(f"option{i}") and v.get(f"option{i}") != "Default Title"]
            return " / ".join(parts) if parts else v.get("title", "")

        all_labels   = [_variant_label(v) for v in variants]
        avail_labels = [_variant_label(v) for v in available_variants]
        # バリアントが1種類で "Default Title" 相当なら省略
        variants_all       = json.dumps(all_labels,   ensure_ascii=False) if len(variants) > 1 else None
        variants_available = json.dumps(avail_labels, ensure_ascii=False) if len(variants) > 1 else None

        items.append(
            Item(
                site_name=site_name,
                name=name,
                price=price,
                image_url=image_url,
                in_stock=in_stock,
                variants_available=variants_available,
                variants_all=variants_all,
                published_at=published_at,
                item_url=item_url,
            )
        )

    return items

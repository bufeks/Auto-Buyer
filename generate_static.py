"""
Generates a self-contained static dashboard.html from the SQLite database.
"""
import json
import yaml
from datetime import datetime, timezone, timedelta
from pathlib import Path

from storage.database import get_items, get_scrape_log, get_sites

_JST = timezone(timedelta(hours=9))
OUTPUT = Path(__file__).parent / "dashboard.html"
_SITES_YAML = Path(__file__).parent / "config" / "sites.yaml"


def _brand_only_sites() -> list:
    """vendor_filter または body_filter が設定されたサイト名を返す（ブランド専用タブのみに表示）。"""
    try:
        cfg = yaml.safe_load(_SITES_YAML.read_text(encoding="utf-8"))
        return [s["name"] for s in cfg.get("sites", []) if s.get("vendor_filter") or s.get("body_filter")]
    except Exception:
        return []


def generate() -> None:
    items = get_items()
    sites = get_sites()
    log = get_scrape_log(20)
    updated = datetime.now(_JST).strftime("%Y-%m-%d %H:%M JST")
    pt12_sites = _brand_only_sites()

    items_json = json.dumps(items, ensure_ascii=False)
    sites_json = json.dumps(sites, ensure_ascii=False)
    log_json = json.dumps(log, ensure_ascii=False)
    pt12_sites_json = json.dumps(pt12_sites, ensure_ascii=False)

    OUTPUT.write_text(
        _build_html(items_json, sites_json, log_json, updated, pt12_sites_json),
        encoding="utf-8",
    )
    print(f"Generated {OUTPUT} ({len(items)} items)")


def _build_html(items_json: str, sites_json: str, log_json: str, updated: str, pt12_sites_json: str = "[]") -> str:
    return f"""<!DOCTYPE html>
<html lang="ja">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>SUPPLY TRACKER</title>
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <style>
    body {{ background:#f5f5f5; font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif; }}
    .navbar-brand {{ font-weight:700; letter-spacing:-.5px; }}
    .card {{ border:none; border-radius:12px; overflow:hidden; transition:transform .15s,box-shadow .15s; text-decoration:none; color:inherit; display:block; }}
    .card:hover {{ transform:translateY(-4px); box-shadow:0 8px 24px rgba(0,0,0,.12); color:inherit; text-decoration:none; }}
    .card-img-top {{ height:220px; object-fit:cover; background:#eee; }}
    .card-soldout {{ opacity:.6; }}
    .card-sale {{ border-top:3px solid #ef4444 !important; }}
    .badge-new {{ background:#22c55e; }}
    .badge-restock {{ background:#f97316; }}
    .badge-soldout {{ background:#6b7280; }}
    .badge-instock {{ background:#3b82f6; }}
    .badge-hot {{ background:#ef4444; }}
    .badge-fast {{ background:#a855f7; }}
    .badge-quick {{ background:#06b6d4; }}
    .price {{ color:#dc2626; font-weight:700; font-size:.95rem; }}
    .price-soldout {{ color:#9ca3af; font-weight:700; font-size:.95rem; text-decoration:line-through; }}
    .site-tag {{ font-size:.7rem; background:#374151; }}
    .item-name {{ font-size:.85rem; font-weight:600; line-height:1.3; }}
    .stat-card {{ background:#fff; border-radius:12px; padding:1rem 1.25rem; box-shadow:0 1px 4px rgba(0,0,0,.06); cursor:pointer; transition:transform .15s,box-shadow .15s; }}
    .stat-card:hover {{ transform:translateY(-2px); box-shadow:0 4px 12px rgba(0,0,0,.1); }}
    .stat-card.active {{ outline:2px solid currentColor; outline-offset:2px; }}
    .stat-num {{ font-size:1.8rem; font-weight:700; line-height:1; }}
    .log-table td, .log-table th {{ font-size:.78rem; }}
    .site-panel {{ background:#fff; border-radius:12px; padding:.75rem 1rem; box-shadow:0 1px 4px rgba(0,0,0,.06); }}
    .site-check label {{ font-size:.8rem; cursor:pointer; user-select:none; }}
    .site-check input {{ cursor:pointer; }}
    .brand-tabs {{ background:#111; }}
    .brand-tabs .nav-link {{ color:#aaa; font-size:.85rem; font-weight:600; letter-spacing:.05em; border:none; border-bottom:3px solid transparent; border-radius:0; padding:.6rem 1.2rem; }}
    .brand-tabs .nav-link:hover {{ color:#fff; background:transparent; }}
    .brand-tabs .nav-link.active {{ color:#fff; border-bottom-color:#fff; background:transparent; }}
    .pt12-filter-btn {{ font-size:.8rem; border-radius:20px; padding:.25rem .9rem; border:1px solid #ddd; background:#fff; cursor:pointer; transition:all .15s; }}
    .pt12-filter-btn.active {{ background:#111; color:#fff; border-color:#111; }}
  </style>
</head>
<body>
<nav class="navbar navbar-dark bg-dark">
  <div class="container-fluid px-4">
    <span class="navbar-brand">SUPPLY TRACKER</span>
    <span class="text-secondary small d-flex flex-column align-items-end gap-0">
      <span id="count-label"></span>
      <span style="font-size:.7rem;opacity:.7;">最終取得 {updated}</span>
    </span>
  </div>
</nav>

<div class="brand-tabs">
  <ul class="nav container-fluid px-4" id="brand-nav">
    <li class="nav-item">
      <button class="nav-link active" data-brand="tracker">新着</button>
    </li>
    <li class="nav-item">
      <button class="nav-link" data-brand="pt12">PRODUCT TWELVE</button>
    </li>
  </ul>
</div>

<!-- ══ SUPPLY TRACKER ══ -->
<div id="section-tracker" class="container-fluid px-4 py-4">

  <div class="row g-3 mb-4" id="stat-cards">
    <div class="col-6 col-md">
      <div class="stat-card active" data-status="all">
        <div class="stat-num" id="stat-all">—</div>
        <div class="text-muted small">すべて</div>
      </div>
    </div>
    <div class="col-6 col-md">
      <div class="stat-card" data-status="new">
        <div class="stat-num text-success" id="stat-new">—</div>
        <div class="text-muted small">新着</div>
      </div>
    </div>
    <div class="col-6 col-md">
      <div class="stat-card" data-status="restock">
        <div class="stat-num text-warning" id="stat-restock">—</div>
        <div class="text-muted small">リストック</div>
      </div>
    </div>
    <div class="col-6 col-md">
      <div class="stat-card" data-status="soldout">
        <div class="stat-num text-secondary" id="stat-soldout">—</div>
        <div class="text-muted small">SOLD OUT</div>
      </div>
    </div>
  </div>

  <details class="site-panel mb-4">
    <summary class="d-flex align-items-center gap-2" style="cursor:pointer;list-style:none;">
      <span class="small fw-semibold text-muted">▶ サイト絞り込み（<span id="stat-sites">—</span>サイト）</span>
      <button class="btn btn-outline-secondary btn-sm py-0 px-2" id="site-all-btn" style="font-size:.75rem;" onclick="event.preventDefault()">全選択</button>
      <button class="btn btn-outline-secondary btn-sm py-0 px-2" id="site-none-btn" style="font-size:.75rem;" onclick="event.preventDefault()">全解除</button>
    </summary>
    <div class="d-flex flex-wrap gap-3 mt-2" id="site-checkboxes"></div>
  </details>

  <div class="row row-cols-2 row-cols-md-3 row-cols-lg-4 row-cols-xl-5 g-3 mb-5" id="grid"></div>

  <details class="mb-4" id="log-section" style="display:none">
    <summary class="text-muted small mb-2" style="cursor:pointer;">取得ログ</summary>
    <div class="table-responsive">
      <table class="table table-sm log-table bg-white rounded">
        <thead class="table-light">
          <tr><th>サイト</th><th>取得日時</th><th>件数</th><th>新着</th><th>リストック</th><th>エラー</th></tr>
        </thead>
        <tbody id="log-body"></tbody>
      </table>
    </div>
  </details>

</div>

<!-- ══ PRODUCT TWELVE ══ -->
<div id="section-pt12" class="container-fluid px-4 py-4" style="display:none">

  <div class="d-flex align-items-center gap-3 mb-4 flex-wrap">
    <div>
      <div class="stat-num" id="pt12-stat-num" style="font-size:1.8rem;font-weight:700;line-height:1;">—</div>
      <div class="text-muted small">アイテム</div>
    </div>
    <div class="d-flex gap-2 ms-auto flex-wrap">
      <button class="pt12-filter-btn active" data-pt12status="all">すべて</button>
      <button class="pt12-filter-btn" data-pt12status="instock">在庫あり</button>
      <button class="pt12-filter-btn" data-pt12status="soldout">完売</button>
    </div>
  </div>

  <div class="row row-cols-2 row-cols-md-3 row-cols-lg-4 row-cols-xl-5 g-3 mb-5" id="pt12-grid"></div>

  <div class="site-panel mb-4">
    <div class="small fw-semibold text-muted mb-2">手動確認サイト（スクレイピング不可）</div>
    <div class="d-flex flex-wrap gap-2">
      <a href="https://www.beams.co.jp/brand/007300/" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">BEAMS JAPAN</a>
      <a href="https://store.united-arrows.co.jp/search?dbr=RKPTV,SOPTV&lm=10M1" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">UNITED ARROWS &amp; SONS</a>
      <a href="https://instant-bootleg.com/" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">Instant-bootleg</a>
      <a href="https://speace.jp/category/item/brands/product_twelve/" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">SPEACE</a>
      <a href="https://www.rerope.net/en/mens?bline_id=5683" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">HAMMOCK</a>
      <a href="https://store.h-l-jp.com/?mode=cate&amp;cbid=2964159&amp;csid=0&amp;sort=n" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">H-L</a>
      <a href="https://radical-vintage.com/?mode=srh&amp;keyword=product+twelve" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">RADICAL VINTAGE</a>
      <a href="https://grips-outdoor.jp/?mode=srh&amp;keyword=product+twelve" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">e.g.</a>
      <a href="https://www.us-onlinestore.com/Lhp/" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">LHP</a>
      <a href="https://www.urban-research.jp/shop/goods/search.aspx?keyword=product%20twelve&amp;type=MEN" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">URBAN RESEARCH</a>
      <a href="https://baycrews.jp/item/list?q_skeywd=Product+Twelve&amp;q_mtype=0" target="_blank" rel="noopener"
         class="btn btn-outline-dark btn-sm" style="font-size:.8rem;">BAYCREW&apos;S GROUP</a>
    </div>
  </div>

</div>

<script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
<script>
const ALL_ITEMS = {items_json};
const ALL_SITES = {sites_json};
const SCRAPE_LOG = {log_json};
const PT12_SITES = new Set({pt12_sites_json});

const NEW_WINDOW_MS = 72 * 3600 * 1000;

function isRecentNew(item) {{
  return (Date.now() - new Date(item.first_seen).getTime()) < NEW_WINDOW_MS;
}}

function isRecentRestock(item) {{
  return item.restock_at
    ? (Date.now() - new Date(item.restock_at).getTime()) < NEW_WINDOW_MS
    : false;
}}

function sellSpeedHours(item) {{
  if (!item.soldout_at) return Infinity;
  const baseDate = item.published_at || item.first_seen;
  if (!baseDate) return Infinity;
  const diffMs = new Date(item.soldout_at) - new Date(baseDate);
  if (diffMs <= 0) return Infinity;
  return diffMs / 3600000;
}}

function isPT12(item) {{
  return item.name.toUpperCase().includes('PRODUCT TWELVE');
}}

// ── SUPPLY TRACKER ────────────────────────────────────────
let currentStatus = "all";
let selectedSites = new Set(JSON.parse(localStorage.getItem("selectedSites") || "null") || ALL_SITES.filter(s => !PT12_SITES.has(s)));

function matchStatus(item, status) {{
  if (status === "all")     return item.is_active && !PT12_SITES.has(item.site_name);
  if (status === "new")     return item.is_active && !PT12_SITES.has(item.site_name) && !item.is_restock && item.in_stock && isRecentNew(item);
  if (status === "restock") return item.is_active && !PT12_SITES.has(item.site_name) && item.is_restock && isRecentRestock(item);
  if (status === "soldout") return item.is_active && !PT12_SITES.has(item.site_name) && !item.in_stock;
  return item.is_active && !PT12_SITES.has(item.site_name);
}}

function cardHTML(item) {{
  const soldout  = !item.in_stock;
  const restock  = item.in_stock && item.is_restock && isRecentRestock(item);
  const newItem  = item.in_stock && !item.is_restock && isRecentNew(item);
  let badgeCls, badgeTxt;
  if (soldout)        {{ badgeCls = "badge-soldout"; badgeTxt = "SOLD OUT"; }}
  else if (restock)   {{ badgeCls = "badge-restock"; badgeTxt = "リストック"; }}
  else if (newItem)   {{ badgeCls = "badge-new";     badgeTxt = "新着"; }}
  else                {{ badgeCls = "badge-instock";  badgeTxt = "在庫あり"; }}
  const img = item.image_url
    ? `<img src="${{item.image_url}}" class="card-img-top" alt="${{item.name}}" loading="lazy"
         onerror="this.src='https://placehold.co/300x220/eeeeee/999999?text=No+Image'">`
    : `<div class="card-img-top d-flex align-items-center justify-content-center bg-light text-muted small">No Image</div>`;
  const priceRaw = item.price ? item.price.replace(/\s*\(\$[\d,.]+\)/g, '') : null;
  const saleMatch = priceRaw ? priceRaw.match(/^(¥[\d,]+)\s+\(通常(¥[\d,]+)\)$/) : null;
  const onSale = !!saleMatch;
  const yen = t => Number(t.replace(/[¥,]/g, ''));
  const offPct = saleMatch ? Math.round((1 - yen(saleMatch[1]) / yen(saleMatch[2])) * 100) : 0;
  const priceTag = priceRaw
    ? saleMatch
      ? `<p class="mb-0"><span class="${{soldout ? 'price-soldout' : 'price'}}">${{saleMatch[1]}}</span>
         <span style="font-size:.7rem;color:#9ca3af;text-decoration:line-through;margin-left:3px;">${{saleMatch[2]}}</span>
         <span class="badge ms-1" style="background:#ef4444;font-size:.6rem;vertical-align:middle;">SALE${{offPct > 0 ? ` ${{offPct}}%OFF` : ""}}</span></p>`
      : `<p class="${{soldout ? 'price-soldout' : 'price'}} mb-0">${{priceRaw}}</p>`
    : "";
  const allV   = item.variants_all       ? JSON.parse(item.variants_all)       : [];
  const availV = item.variants_available ? JSON.parse(item.variants_available) : [];
  const variantTag = allV.length ? (() => {{
    return allV.map(v => {{
      const ok = availV.includes(v);
      return `<span style="font-size:.65rem;padding:1px 5px;border-radius:3px;margin:1px;display:inline-block;
        background:${{ok ? '#e0f2fe' : '#f3f4f6'}};color:${{ok ? '#0369a1' : '#9ca3af'}};
        text-decoration:${{ok ? 'none' : 'line-through'}}">${{v}}</span>`;
    }}).join("");
  }})() : "";
  const pubDate = item.published_at || item.first_seen;
  const publishedTag = pubDate ? (() => {{
    const d = new Date(pubDate);
    const label = d.toLocaleString("ja-JP", {{timeZone:"Asia/Tokyo",month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"}});
    const prefix = item.published_at ? "発売" : "初回確認";
    return `<p class="text-muted mb-0" style="font-size:.68rem;">${{prefix}} ${{label}}</p>`;
  }})() : "";
  const soldoutTag = (() => {{
    if (!soldout || !item.soldout_at) return "";
    const baseDate = item.published_at || item.first_seen;
    if (!baseDate) return "";
    const diffMs = new Date(item.soldout_at) - new Date(baseDate);
    if (diffMs <= 0) return "";
    const h = Math.floor(diffMs / 3600000);
    const m = Math.floor((diffMs % 3600000) / 60000);
    const d = Math.floor(h / 24);
    const label = d > 0 ? `${{d}}日${{h % 24}}時間で完売` : h > 0 ? `${{h}}時間${{m}}分で完売` : `${{m}}分で完売`;
    return `<p class="text-danger mb-0" style="font-size:.68rem;font-weight:600;">⏱ ${{label}}</p>`;
  }})();
  const popularityBadge = (() => {{
    if (!soldout) return "";
    const h = sellSpeedHours(item);
    if (h <= 1)   return `<span class="badge badge-hot">🔥 即完売</span>`;
    if (h <= 24)  return `<span class="badge badge-fast">⚡ 当日完売</span>`;
    if (h <= 168) return `<span class="badge badge-quick">💨 数日完売</span>`;
    return "";
  }})();
  const restockBadge = (item.restock_count && item.restock_count > 0)
    ? `<span class="badge" style="background:#8b5cf6;font-size:.65rem;">🔄 ${{item.restock_count}}回リストック</span>`
    : "";
  return `<div class="col">
  <div class="card h-100${{soldout ? ' card-soldout' : ''}}${{onSale ? ' card-sale' : ''}}">
    <a href="${{item.item_url}}" target="_blank" rel="noopener" class="text-decoration-none text-reset">
      ${{img}}
      <div class="card-body p-2">
        <div class="d-flex gap-1 mb-1 flex-wrap">
          <span class="badge ${{badgeCls}}">${{badgeTxt}}</span>
          ${{popularityBadge}}
          <span class="badge site-tag">${{item.site_name}}</span>
          ${{restockBadge}}
        </div>
        <p class="item-name mb-1">${{item.name}}</p>
        ${{priceTag}}
        ${{variantTag ? `<div class="mt-1">${{variantTag}}</div>` : ""}}
        ${{publishedTag}}
        ${{soldoutTag}}
      </div>
    </a>
    <div class="card-footer p-1 border-0 bg-transparent text-end">
      <a href="https://www.google.com/search?q=${{encodeURIComponent(item.name.replace(/[【】「」『』〔〕［］\[\]〈〉《》＜＞<>""''()（）"]/g, ' ').replace(/(?<=\s|^)-|-(?=\s|$)/g, '').replace(/\s+/g, ' ').trim())}}"
         target="_blank" rel="noopener"
         class="btn btn-outline-secondary btn-sm py-0 px-2"
         style="font-size:.65rem;">🔍 他で探す</a>
    </div>
  </div>
</div>`;
}}

function itemPriority(i) {{
  if (!i.in_stock)                               return 3;
  if (i.is_restock && isRecentRestock(i))        return 1;
  if (!i.is_restock && isRecentNew(i))           return 0;
  return 2;
}}

function updateStats(filtered) {{
  const tracker = ALL_ITEMS.filter(i => i.is_active && !PT12_SITES.has(i.site_name));
  document.getElementById("stat-all").textContent     = tracker.length;
  document.getElementById("stat-new").textContent     = tracker.filter(i => !i.is_restock && i.in_stock && isRecentNew(i)).length;
  document.getElementById("stat-restock").textContent = tracker.filter(i => i.is_restock && isRecentRestock(i)).length;
  document.getElementById("stat-soldout").textContent = tracker.filter(i => !i.in_stock).length;
  document.getElementById("stat-sites").textContent   = ALL_SITES.filter(s => !PT12_SITES.has(s)).length;
  document.getElementById("count-label").textContent  = filtered.length + " 件表示中";
}}

function render() {{
  const filtered = ALL_ITEMS
    .filter(i => matchStatus(i, currentStatus))
    .filter(i => selectedSites.has(i.site_name))
    .sort((a, b) => {{
      const pd = itemPriority(a) - itemPriority(b);
      if (pd !== 0) return pd;
      if (currentStatus === "soldout") {{
        const sa = sellSpeedHours(a), sb = sellSpeedHours(b);
        if (sa !== sb) return sa - sb;
        if ((b.restock_count || 0) !== (a.restock_count || 0))
          return (b.restock_count || 0) - (a.restock_count || 0);
      }}
      return (b.first_seen || "").localeCompare(a.first_seen || "");
    }});
  document.getElementById("grid").innerHTML = filtered.length
    ? filtered.map(cardHTML).join("")
    : `<div class="col-12 text-center py-5 text-muted"><p>アイテムがありません。</p></div>`;
  updateStats(filtered);
}}

function saveSites() {{
  localStorage.setItem("selectedSites", JSON.stringify([...selectedSites]));
}}
const cbContainer = document.getElementById("site-checkboxes");
ALL_SITES.filter(s => !PT12_SITES.has(s)).forEach(s => {{
  const id = "cb_" + s.replace(/\s+/g, "_");
  const wrap = document.createElement("div");
  wrap.className = "site-check d-flex align-items-center gap-1";
  wrap.innerHTML = `<input type="checkbox" id="${{id}}" value="${{s}}"${{selectedSites.has(s) ? " checked" : ""}}>
    <label for="${{id}}">${{s}}</label>`;
  wrap.querySelector("input").addEventListener("change", e => {{
    if (e.target.checked) selectedSites.add(s); else selectedSites.delete(s);
    saveSites(); render();
  }});
  cbContainer.appendChild(wrap);
}});
document.getElementById("site-all-btn").addEventListener("click", () => {{
  selectedSites = new Set(ALL_SITES.filter(s => !PT12_SITES.has(s)));
  cbContainer.querySelectorAll("input").forEach(cb => cb.checked = true);
  saveSites(); render();
}});
document.getElementById("site-none-btn").addEventListener("click", () => {{
  selectedSites = new Set();
  cbContainer.querySelectorAll("input").forEach(cb => cb.checked = false);
  saveSites(); render();
}});

document.getElementById("stat-cards").addEventListener("click", e => {{
  const card = e.target.closest(".stat-card[data-status]");
  if (!card) return;
  currentStatus = card.dataset.status;
  document.querySelectorAll("#stat-cards .stat-card[data-status]").forEach(c => c.classList.remove("active"));
  card.classList.add("active");
  render();
}});

// ── PRODUCT TWELVE ────────────────────────────────────────
let pt12Status = "all";

function pt12Items() {{
  return ALL_ITEMS.filter(i => i.is_active && (PT12_SITES.has(i.site_name) || isPT12(i)));
}}

function isSale(item) {{
  const p = item.price ? item.price.replace(/\s*\(\$[\d,.]+\)/g, '') : '';
  return /^¥[\d,]+ \(通常¥[\d,]+\)$/.test(p);
}}

function renderPT12() {{
  let items = pt12Items();
  if (pt12Status === "instock") items = items.filter(i => i.in_stock);
  if (pt12Status === "soldout") items = items.filter(i => !i.in_stock);
  items.sort((a, b) => {{
    // セール中の在庫ありアイテムを最上位に
    const aSaleActive = isSale(a) && a.in_stock;
    const bSaleActive = isSale(b) && b.in_stock;
    if (aSaleActive !== bSaleActive) return bSaleActive - aSaleActive;
    if (a.in_stock !== b.in_stock) return b.in_stock - a.in_stock;
    return (b.first_seen || "").localeCompare(a.first_seen || "");
  }});
  document.getElementById("pt12-stat-num").textContent = pt12Items().length;
  document.getElementById("pt12-grid").innerHTML = items.length
    ? items.map(cardHTML).join("")
    : `<div class="col-12 text-center py-5 text-muted"><p>アイテムがありません。</p></div>`;
}}

document.querySelectorAll(".pt12-filter-btn").forEach(btn => {{
  btn.addEventListener("click", () => {{
    pt12Status = btn.dataset.pt12status;
    document.querySelectorAll(".pt12-filter-btn").forEach(b => b.classList.remove("active"));
    btn.classList.add("active");
    renderPT12();
  }});
}});

// ── ブランドタブ切替 ──────────────────────────────────────
let currentBrand = localStorage.getItem("currentBrand") || "tracker";

function switchBrand(brand) {{
  currentBrand = brand;
  localStorage.setItem("currentBrand", brand);
  document.getElementById("section-tracker").style.display = brand === "tracker" ? "" : "none";
  document.getElementById("section-pt12").style.display    = brand === "pt12"    ? "" : "none";
  document.querySelectorAll("#brand-nav .nav-link").forEach(l => {{
    l.classList.toggle("active", l.dataset.brand === brand);
  }});
  document.getElementById("count-label").textContent = "";
  if (brand === "tracker") render();
  if (brand === "pt12")    renderPT12();
}}

document.getElementById("brand-nav").addEventListener("click", e => {{
  const btn = e.target.closest("[data-brand]");
  if (btn) switchBrand(btn.dataset.brand);
}});

if (SCRAPE_LOG.length) {{
  document.getElementById("log-section").style.display = "";
  document.getElementById("log-body").innerHTML = SCRAPE_LOG.map(r => `
    <tr class="${{r.error ? 'table-danger' : ''}}">
      <td>${{r.site_name}}</td>
      <td>${{(r.scraped_at||"").slice(0,16).replace("T"," ")}}</td>
      <td>${{r.items_found}}</td>
      <td>${{r.new_items}}</td>
      <td>${{r.restock_items}}</td>
      <td>${{r.error || ""}}</td>
    </tr>`).join("");
}}

switchBrand(currentBrand);

const CURRENT_UPDATED = "{updated}";
setInterval(async () => {{
  try {{
    const res = await fetch(location.href, {{ cache: "no-store" }});
    const text = await res.text();
    const m = text.match(/const CURRENT_UPDATED = "([^"]+)"/);
    if (m && m[1] !== CURRENT_UPDATED) location.reload();
  }} catch (e) {{ /* ignore */ }}
}}, 5 * 60 * 1000);
</script>
</body>
</html>"""


if __name__ == "__main__":
    from storage.database import init_db
    init_db()
    generate()

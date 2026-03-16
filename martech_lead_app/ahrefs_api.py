# ============================================================
# ahrefs_api.py — ดึงข้อมูลจาก Ahrefs Brand Radar API v3
# ============================================================

import json
import requests
from datetime import datetime, timedelta, timezone
from config import (
    AHREFS_API_KEY, DATA_SOURCES, DATA_SOURCE_LABELS,
    REPORT_COUNTRY, REPORT_PROMPTS
)

AHREFS_BASE = "https://api.ahrefs.com/v3"


def _headers():
    return {
        "Authorization": f"Bearer {AHREFS_API_KEY}",
        "Content-Type": "application/json",
    }


def _get(endpoint, params):
    """Generic GET helper — returns parsed JSON or None on error."""
    url = f"{AHREFS_BASE}/{endpoint}"
    try:
        resp = requests.get(url, headers=_headers(), params=params, timeout=30)
        if resp.status_code == 200:
            return resp.json()
        else:
            print(f"[Ahrefs API] {endpoint} → {resp.status_code}: {resp.text[:200]}")
            return None
    except Exception as e:
        print(f"[Ahrefs API] Exception on {endpoint}: {e}")
        return None


# ──────────────────────────────────────────────────────────
# 1. Mentions Overview — จำนวน mentions ต่อ platform
# ──────────────────────────────────────────────────────────
def get_mentions_overview(brand, competitors, market, data_source):
    """
    คืนค่า list ของ {brand, total} สำหรับ brand + ทุก competitor
    """
    result = _get("brand-radar/mentions-overview", {
        "brand":       brand,
        "competitors": competitors,
        "country":     REPORT_COUNTRY,
        "data_source": data_source,
        "market":      market,
        "prompts":     REPORT_PROMPTS,
        "select":      "brand,total",
    })
    if result and "metrics" in result:
        return result["metrics"]
    if result and "results" in result:   # fallback for any future API changes
        return result["results"]
    if isinstance(result, list):
        return result
    return []


# ──────────────────────────────────────────────────────────
# 2. Mentions History — Trend ย้อนหลัง 30 วัน
# ──────────────────────────────────────────────────────────
def get_mentions_history(brand, market, data_source="google_ai_overviews", days=30):
    # Use UTC so Thailand's UTC+7 timezone doesn't push date_to ahead of the server
    utc_today = datetime.now(timezone.utc)
    date_to   = utc_today.strftime("%Y-%m-%d")
    date_from = (utc_today - timedelta(days=days)).strftime("%Y-%m-%d")

    def _fetch(dt_from, dt_to):
        # Note: mentions-history does NOT support a "select" parameter
        return _get("brand-radar/mentions-history", {
            "brand":       brand,
            "country":     REPORT_COUNTRY,
            "data_source": data_source,
            "date_from":   dt_from,
            "date_to":     dt_to,
            "market":      market,
            "prompts":     REPORT_PROMPTS,
        })

    result = _fetch(date_from, date_to)

    # Retry with yesterday if API returns 400 (date_to may be ahead of server date)
    if result is None:
        print(f"  [mentions-history/{data_source}] Retrying with yesterday's date...")
        yesterday  = (utc_today - timedelta(days=1)).strftime("%Y-%m-%d")
        date_from2 = (utc_today - timedelta(days=days + 1)).strftime("%Y-%m-%d")
        result = _fetch(date_from2, yesterday)

    if result and "metrics" in result:
        rows = result["metrics"]
    elif result and "results" in result:
        rows = result["results"]
    elif result and "history" in result:
        rows = result["history"]
    elif result and "data" in result:
        rows = result["data"]
    elif isinstance(result, list):
        rows = result
    else:
        return []
    # Normalize: API may return "total" or "mentions"
    out = []
    for r in (rows or []):
        m = r.get("mentions") if "mentions" in r else r.get("total", 0)
        d = r.get("date") or r.get("timestamp", "")
        if d:
            out.append({"date": d[:10] if len(str(d)) >= 10 else str(d), "mentions": m or 0})
    return out


# ──────────────────────────────────────────────────────────
# 3. SOV Overview — AI Share of Voice
# ──────────────────────────────────────────────────────────
def get_sov_overview(brand, competitors, market, data_source="google_ai_overviews"):
    # Note: API field is "share_of_voice", not "sov"
    result = _get("brand-radar/sov-overview", {
        "brand":       brand,
        "competitors": competitors,
        "country":     REPORT_COUNTRY,
        "data_source": data_source,
        "market":      market,
        "prompts":     REPORT_PROMPTS,
        "select":      "brand,share_of_voice",
    })
    if result and "metrics" in result:
        return result["metrics"]
    if result and "results" in result:
        return result["results"]
    if isinstance(result, list):
        return result
    return []


# ──────────────────────────────────────────────────────────
# 4. Cited Domains — Domain ที่ถูก AI อ้างอิงบ่อยที่สุด
# ──────────────────────────────────────────────────────────
def get_cited_domains(brand, competitors, market, data_source="google_ai_overviews", limit=10):
    # Note: "prompts" removed — too restrictive, causes empty results
    result = _get("brand-radar/cited-domains", {
        "brand":       brand,
        "competitors": competitors,
        "country":     REPORT_COUNTRY,
        "data_source": data_source,
        "market":      market,
        "select":      "domain,responses,volume,pages",
        "limit":       limit,
        "order_by":    "responses:desc",
    })
    print(f"  [cited-domains/{data_source}] raw: {str(result)[:200]}")
    if result and "domains" in result:
        return result["domains"]
    if result and "metrics" in result:
        return result["metrics"]
    if result and "results" in result:
        return result["results"]
    if isinstance(result, list):
        return result
    return []


# ──────────────────────────────────────────────────────────
# 5. Cited Pages — Pages ที่ AI อ้างอิงบ่อยที่สุด
# ──────────────────────────────────────────────────────────
def get_cited_pages(brand, competitors, market, data_source="google_ai_overviews", limit=10):
    result = _get("brand-radar/cited-pages", {
        "brand":       brand,
        "competitors": competitors,
        "country":     REPORT_COUNTRY,
        "data_source": data_source,
        "market":      market,
        "select":      "url,responses,volume",
        "limit":       limit,
        "order_by":    "responses:desc",
    })
    print(f"  [cited-pages/{data_source}] raw: {str(result)[:200]}")
    if result and "pages" in result:
        return result["pages"]
    if result and "metrics" in result:
        return result["metrics"]
    if result and "results" in result:
        return result["results"]
    if isinstance(result, list):
        return result
    return []


# ──────────────────────────────────────────────────────────
# 6. AI Responses — คำถามที่ AI ตอบเกี่ยวกับ Brand
# ──────────────────────────────────────────────────────────
def get_ai_responses(brand, competitors, market, data_source="google_ai_overviews", limit=20):
    # Note: "prompts" removed — too restrictive, causes empty results
    result = _get("brand-radar/ai-responses", {
        "brand":       brand,
        "competitors": competitors,
        "country":     REPORT_COUNTRY,
        "data_source": data_source,
        "market":      market,
        "select":      "question,volume",
        "limit":       limit,
        "order_by":    "volume",
    })
    print(f"  [ai-responses/{data_source}] raw: {str(result)[:200]}")
    if result and "ai_responses" in result:
        return result["ai_responses"]
    if result and "metrics" in result:
        return result["metrics"]
    if result and "results" in result:
        return result["results"]
    if isinstance(result, list):
        return result
    return []


# ──────────────────────────────────────────────────────────
# 5b. AI Responses — Target only (Top 5 prompts where target brand is mentioned)
# ──────────────────────────────────────────────────────────
def _build_ai_responses_where(market):
    """Build JSON where filter: topic isubstring market.
    Note: country is filtered via top-level 'country' param, not here (not a valid where field)."""
    if market and market.strip():
        return json.dumps({"field": "topic", "is": ["isubstring", market.strip()]})
    return None


def _build_target_where(market, brand):
    """Build where filter for target-only prompts:
    - (question phrase_match brand OR response phrase_match brand)
    Note: market/topic filtering is handled by the top-level 'market' param,
    NOT via a where clause — the API's topic names are in English so using
    'topic isubstring market' with Thai market text returns 0 results."""
    brand_condition = {
        "or": [
            {"field": "question", "is": ["phrase_match", brand.strip()]},
            {"field": "response",  "is": ["phrase_match", brand.strip()]},
        ]
    }
    return json.dumps(brand_condition)


def _build_competitors_where(market, exclude_brand):
    """Build where filter for competitor-only prompts:
    - brand NOT mentioned in question
    - AND brand NOT mentioned in response
    Note: market/topic filtering is handled by the top-level 'market' param.
    Topic isubstring with Thai market text would return 0 results."""
    if not exclude_brand or not exclude_brand.strip():
        return None
    b = exclude_brand.strip()
    conditions = [
        {"not": {"field": "question", "is": ["phrase_match", b]}},
        {"not": {"field": "response",  "is": ["phrase_match", b]}},
    ]
    return json.dumps({"and": conditions})


def _parse_ai_responses(result, label=""):
    """Extract ai_responses list from API result."""
    print(f"  [{label}] raw: {str(result)[:400]}")
    if result and "ai_responses" in result:
        return result["ai_responses"]
    if result and "metrics" in result:
        return result["metrics"]
    if result and "results" in result:
        return result["results"]
    if isinstance(result, list):
        return result
    return []


def get_ai_responses_target(brand, market, data_source="google_ai_overviews", limit=10):
    """Prompts where target brand IS mentioned (question OR response phrase_match brand),
    filtered by topic isubstring market. Mirrors Ahrefs UI 'brand-only' filter."""
    params = {
        "brand":       brand,
        "competitors": "",
        "country":     REPORT_COUNTRY,
        "data_source": data_source,
        "market":      market,
        "select":      "question,response,volume,links",
        "limit":       limit,
        "order_by":    "volume",
    }
    if brand and brand.strip():
        params["where"] = _build_target_where(market, brand)
    elif market and market.strip():
        params["where"] = _build_ai_responses_where(market)
    return _parse_ai_responses(
        _get("brand-radar/ai-responses", params),
        f"ai-responses-target/{data_source}"
    )


# ──────────────────────────────────────────────────────────
# 5c. AI Responses — Competitors only (Top 5 prompts where competitors are mentioned)
# ──────────────────────────────────────────────────────────
def get_ai_responses_competitors(competitors, market, data_source="google_ai_overviews",
                                  limit=10, exclude_brand=""):
    """Prompts where competitor brands are mentioned, with target brand excluded.
    Uses API-level where filter to exclude prompts where target brand appears
    in question or response — mirrors the Ahrefs UI 'exclude target' filter."""
    if not competitors or not competitors.strip():
        return []
    params = {
        "brand":       "",
        "competitors": competitors,
        "country":     REPORT_COUNTRY,
        "data_source": data_source,
        "market":      market,
        "select":      "question,response,volume,links",
        "limit":       limit,
        "order_by":    "volume",
    }
    where = _build_competitors_where(market, exclude_brand)
    if where:
        params["where"] = where
    return _parse_ai_responses(
        _get("brand-radar/ai-responses", params),
        f"ai-responses-competitors/{data_source}"
    )


# ──────────────────────────────────────────────────────────
# Master function — ดึงข้อมูลทั้งหมดในครั้งเดียว
# ──────────────────────────────────────────────────────────
def get_brand_radar_data(brand, competitors, market):
    """
    ดึงข้อมูล Brand Radar ทั้งหมด คืนค่า dict สำหรับใช้ generate report
    """
    print(f"[Ahrefs] Fetching data for brand='{brand}' market='{market}'")
    data = {}

    # ── Mentions per platform ──────────────────────────────
    all_sources_data = {}
    for source in DATA_SOURCES:
        print(f"  → mentions-overview [{source}]")
        rows = get_mentions_overview(brand, competitors, market, source)
        all_sources_data[source] = rows

    data["mentions_by_source"] = all_sources_data

    # ── Compute "All Platforms" as sum across sources ─────
    # Aggregate brand totals across all sources
    brand_totals = {}
    for source, rows in all_sources_data.items():
        for row in rows:
            b = row.get("brand", "")
            t = row.get("total", 0) or 0
            brand_totals[b] = brand_totals.get(b, 0) + t
    data["brand_totals_all"] = brand_totals

    # ── SOV (Share of Voice) — AI Overviews ─────────────
    print("  → sov-overview")
    data["sov"] = get_sov_overview(brand, competitors, market)

    # ── Mentions History — ครบ 3 platforms, ทุก brand (Client + Competitors) ──────
    all_brands = [brand] + [c.strip() for c in competitors.split(",") if c.strip()]
    histories = {}  # {source: {brand_name: [{"date":..., "mentions":...}, ...]}}
    for source in DATA_SOURCES:
        histories[source] = {}
        for b in all_brands:
            print(f"  → mentions-history [{source}] brand={b}")
            rows = get_mentions_history(b, market, data_source=source, days=30)
            histories[source][b] = rows
    data["mentions_history"] = histories

    # ── Cited Domains — ครบ 3 platforms ─────────────────
    # Fallback: ถ้า platform มี mentions=0 → retry แบบ market-only (no brand filter)
    cited_by_src = {}
    for source in DATA_SOURCES:
        src_total = sum(
            r.get("total", 0) or 0
            for r in all_sources_data.get(source, [])
        )
        print(f"  → cited-domains [{source}] (mentions={src_total})")
        result = get_cited_domains(brand, competitors, market, data_source=source)
        if not result and src_total == 0:
            print(f"  → cited-domains [{source}] fallback: market-only")
            result = get_cited_domains("", "", market, data_source=source, limit=10)
        cited_by_src[source] = result
    data["cited_domains"] = cited_by_src

    # ── Cited Pages — ครบ 3 platforms ───────────────────
    cited_pages_by_src = {}
    for source in DATA_SOURCES:
        src_total = sum(
            r.get("total", 0) or 0
            for r in all_sources_data.get(source, [])
        )
        print(f"  → cited-pages [{source}] (mentions={src_total})")
        result = get_cited_pages(brand, competitors, market, data_source=source)
        if not result and src_total == 0:
            print(f"  → cited-pages [{source}] fallback: market-only")
            result = get_cited_pages("", "", market, data_source=source, limit=10)
        cited_pages_by_src[source] = result
    data["cited_pages"] = cited_pages_by_src

    # ── Top AI Responses — Target (10) vs Competitors (10) ──────────────────────
    responses_target = {}
    responses_competitors = {}
    for source in DATA_SOURCES:
        src_total = sum(
            r.get("total", 0) or 0
            for r in all_sources_data.get(source, [])
        )
        print(f"  → ai-responses target [{source}] (mentions={src_total})")
        result = get_ai_responses_target(brand, market, data_source=source, limit=10)
        if not result and src_total == 0:
            # Fallback: market-only — แสดง top prompts ของ market บน platform นี้
            print(f"  → ai-responses [{source}] fallback: market-only prompts")
            result = get_ai_responses_target("", market, data_source=source, limit=10)
        responses_target[source] = result

        print(f"  → ai-responses competitors [{source}] (excluding '{brand}')")
        comp_result = get_ai_responses_competitors(
            competitors, market, data_source=source, limit=10, exclude_brand=brand
        )
        if not comp_result and src_total == 0:
            print(f"  → ai-responses competitors [{source}] fallback: market-only")
            comp_result = get_ai_responses_competitors(
                "", market, data_source=source, limit=5, exclude_brand=""
            )
        responses_competitors[source] = comp_result

    data["ai_responses_target"] = responses_target
    data["ai_responses_competitors"] = responses_competitors

    print("[Ahrefs] Done fetching data")
    return data

"""
test_topic_filter.py — ทดสอบ where filter ของ Ahrefs brand-radar/ai-responses
รันบน Mac: python3 test_topic_filter.py
"""
import json
from ahrefs_api import _get, _build_ai_responses_where, get_ai_responses_target
from config import REPORT_COUNTRY

BRAND       = "KTC"
MARKET      = "credit card"
DATA_SOURCE = "google_ai_overviews"

BASE_PARAMS = {
    "brand":       BRAND,
    "country":     REPORT_COUNTRY,
    "data_source": DATA_SOURCE,
    "market":      MARKET,
    "select":      "question,volume",
    "limit":       5,
    "order_by":    "volume",
}

def show_result(label, where_val, result):
    print(f"\n{'='*55}")
    print(f"Test: {label}")
    if where_val:
        print(f"where: {where_val}")
    if result is None:
        print("  ❌ API returned error / None")
    elif "ai_responses" in result:
        rows = result["ai_responses"]
        print(f"  ✅ Got {len(rows)} rows")
        for r in rows:
            print(f"     Q: {r.get('question','')[:70]}  vol={r.get('volume',0)}")
    else:
        print(f"  ⚠️  Keys: {list(result.keys())}")
        print(f"  Raw: {str(result)[:200]}")

# ── Test 1: isubstring topic only (confirmed working) ──────────────
w1 = json.dumps({"field": "topic", "is": ["isubstring", MARKET]})
show_result("topic isubstring only", w1, _get("brand-radar/ai-responses", {**BASE_PARAMS, "where": w1}))

# ── Test 2: AND (topic + country=th) — new implementation ──────────
w2 = _build_ai_responses_where(MARKET)
print(f"\n[AND where built]: {w2}")
show_result("AND: topic isubstring + country=th", w2, _get("brand-radar/ai-responses", {**BASE_PARAMS, "where": w2}))

# ── Test 3: Full function get_ai_responses_target (with fallback) ──
print(f"\n{'='*55}")
print("Test: get_ai_responses_target() full function")
rows = get_ai_responses_target(BRAND, MARKET, DATA_SOURCE, limit=5)
print(f"  ✅ Got {len(rows)} rows")
for r in rows:
    print(f"     Q: {r.get('question','')[:70]}  vol={r.get('volume',0)}")

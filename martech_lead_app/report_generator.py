# ============================================================
# report_generator.py — สร้าง HTML Report จากข้อมูล Ahrefs
# ============================================================

import json
import re
from html import escape as _html_escape
from datetime import datetime
from urllib.parse import urlparse
from config import DATA_SOURCE_LABELS

PLATFORM_ORDER = [
    "google_ai_overviews",
    "chatgpt",
    "gemini",
]

BRAND_COLORS = [
    "#4d62a7",  # Calming blue — brand หลัก
    "#bf415c",  # Brand red
    "#44a2a5",  # Teal
    "#f7991a",  # Orange
    "#add099",  # Green
    "#1d252d",  # Navy black
]


def _safe_int(val):
    try:
        return int(val) if val else 0
    except Exception:
        return 0


def _fmt_num(n):
    n = _safe_int(n)
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}K"
    return str(n)


# ─── Build platform comparison table ──────────────────────
def _build_platform_table(brand, competitors_list, mentions_by_source, brand_totals_all):
    all_brands = [brand] + competitors_list

    # Gather totals per brand per source
    table = {}  # table[brand_name][source] = total
    for src, rows in mentions_by_source.items():
        for row in rows:
            b = row.get("brand", "")
            t = _safe_int(row.get("total", 0))
            if b not in table:
                table[b] = {}
            table[b][src] = t

    rows_html = ""
    for i, b in enumerate(all_brands):
        if b not in table and b.lower() not in [k.lower() for k in table]:
            continue
        # Find matching key (case insensitive)
        matched_key = b
        for k in table:
            if k.lower() == b.lower():
                matched_key = k
                break

        row_data = table.get(matched_key, {})
        all_total = _safe_int(brand_totals_all.get(matched_key, 0))

        # Use "YOU" badge (red) instead of "CLIENT" (blue)
        badge = '<span class="you-tag">YOU</span>' if i == 0 else ""
        row_class = "brand-row-highlight" if i == 0 else ""

        cells = f'<td class="brand-cell">{b} {badge}</td>'
        cells += f'<td class="num-cell"><b>{_fmt_num(all_total)}</b></td>'
        for src in PLATFORM_ORDER:
            val = row_data.get(src, 0)
            cells += f'<td class="num-cell">{_fmt_num(val)}</td>'

        rows_html += f'<tr class="{row_class}">{cells}</tr>\n'

    return rows_html


# ─── Date format: "2026-03-03T00:00:00Z" → "3 Mar" ───────
def _fmt_date_label(date_str):
    """Convert ISO date to '3 Mar' format."""
    if not date_str:
        return ""
    try:
        s = str(date_str)[:10]  # YYYY-MM-DD
        dt = datetime.strptime(s, "%Y-%m-%d")
        return f"{dt.day} {dt.strftime('%b')}"
    except Exception:
        return str(date_str)[:10]


# ─── SOV calculation ──────────────────────────────────────
def _calc_sov(brand, sov_data, brand_totals_all):
    """Return sov_pct"""
    # Try from API sov data first
    if sov_data:
        for row in sov_data:
            if row.get("brand", "").lower() == brand.lower():
                sov_val = row.get("share_of_voice", row.get("sov", 0))
                return round(float(sov_val) * 100, 1) if sov_val else 0.0

    # Fallback: calculate from mentions
    if brand_totals_all:
        total_all = sum(brand_totals_all.values())
        if total_all > 0:
            brand_val = 0
            for k, v in brand_totals_all.items():
                if k.lower() == brand.lower():
                    brand_val = v
                    break
            return round((brand_val / total_all) * 100, 1)
    return 0.0


def _calc_rank(brand, brand_totals_all):
    sorted_brands = sorted(brand_totals_all.items(), key=lambda x: x[1], reverse=True)
    for i, (b, _) in enumerate(sorted_brands, 1):
        if b.lower() == brand.lower():
            return i
    return len(sorted_brands)


# ─── AI Visibility Health Checklist ──────────────────────
def _compute_health_checklist(brand, competitors_list, mentions_by_source,
                               brand_totals_all, rank, total_brd,
                               cited_by_source, cited_pages_by_source,
                               responses_target):
    """Compute PASS/PARTIAL/NEEDS_WORK for 6 health dimensions per platform.
    Returns {src: [6 items]} — one panel per platform tab.
    """
    PLATFORMS = [
        ("google_ai_overviews", "Google AI Overviews"),
        ("chatgpt",             "ChatGPT"),
        ("gemini",              "Gemini"),
    ]

    def get_src_mentions(b, src):
        for row in mentions_by_source.get(src, []):
            if row.get("brand", "").lower() == b.lower():
                return _safe_int(row.get("total", 0))
        return 0

    def brand_in_domain(d):
        """True if brand name is likely represented in the domain."""
        b_clean = brand.lower().replace(" ", "").replace("-", "")
        d_clean = d.lower().replace("www.", "").replace("-", "").replace(".", "")
        return b_clean[:5] in d_clean or d_clean.startswith(b_clean[:5])

    # ─── Overall Competitiveness (all platforms combined) ──────
    brand_total = 0
    for k, v in brand_totals_all.items():
        if k.lower() == brand.lower():
            brand_total = _safe_int(v)
            break
    comp_totals_all = []
    for c in competitors_list:
        for k, v in brand_totals_all.items():
            if k.lower() == c.lower():
                comp_totals_all.append(_safe_int(v))
                break
    avg_comp_all = sum(comp_totals_all) / max(1, len(comp_totals_all)) if comp_totals_all else 0
    if avg_comp_all == 0:
        s_overall = "pass" if brand_total > 0 else "needs_work"
    elif brand_total >= avg_comp_all:
        s_overall = "pass"
    elif brand_total >= avg_comp_all * 0.5:
        s_overall = "partial"
    else:
        s_overall = "needs_work"
    d_overall = f"{_fmt_num(brand_total)} total mentions — competitor avg: {_fmt_num(int(avg_comp_all))}"

    result = {}
    for src, platform_label in PLATFORMS:
        # 1. Platform Visibility
        brand_vis = get_src_mentions(brand, src)
        comp_vis = [get_src_mentions(c, src) for c in competitors_list]
        avg_vis = sum(comp_vis) / max(1, len(comp_vis)) if comp_vis else 0
        if avg_vis == 0:
            s1 = "pass" if brand_vis > 0 else "needs_work"
        elif brand_vis >= avg_vis:
            s1 = "pass"
        elif brand_vis >= avg_vis * 0.5:
            s1 = "partial"
        else:
            s1 = "needs_work"
        d1 = f"{_fmt_num(brand_vis)} mentions — competitor avg: {_fmt_num(int(avg_vis))}"

        # ── AI Share of Voice (platform-specific rank) ───────
        src_rows = mentions_by_source.get(src, [])
        sorted_src = sorted(src_rows, key=lambda r: _safe_int(r.get("total", 0)), reverse=True)
        n_src_brands = max(len(sorted_src), 1)
        src_rank = next(
            (i for i, r in enumerate(sorted_src, 1) if r.get("brand", "").lower() == brand.lower()),
            n_src_brands + 1
        )
        if brand_vis == 0:
            s_sov = "needs_work"
        elif src_rank <= 2:
            s_sov = "pass"
        elif src_rank <= 4:
            s_sov = "partial"
        else:
            s_sov = "needs_work"
        d_sov = f"Ranked #{src_rank} of {n_src_brands} brands on {platform_label}"

        # 2. Domain in AI Citations (platform-specific)
        best_domain_rank = 999
        best_domain_name = None
        for i, row in enumerate(cited_by_source.get(src, []), 1):
            dom = row.get("domain", "")
            if brand_in_domain(dom) and i < best_domain_rank:
                best_domain_rank = i
                best_domain_name = dom
        if best_domain_rank <= 3:
            s2 = "pass"
        elif best_domain_rank <= 8:
            s2 = "partial"
        else:
            s2 = "needs_work"
        if best_domain_name:
            d2 = f"{best_domain_name} — #{best_domain_rank} in {platform_label} cited domains"
        else:
            d2 = f"Brand domain not found in {platform_label} cited domains"

        # 3. Page-level Citations (platform-specific)
        best_page_rank = 999
        for i, row in enumerate(cited_pages_by_source.get(src, []), 1):
            url = row.get("url", "")
            try:
                dom = urlparse(url).netloc
            except Exception:
                dom = url
            if brand_in_domain(dom) and i < best_page_rank:
                best_page_rank = i
        if best_page_rank <= 3:
            s3 = "pass"
        elif best_page_rank <= 10:
            s3 = "partial"
        else:
            s3 = "needs_work"
        if best_page_rank < 999:
            d3 = f"Brand page found at #{best_page_rank} in {platform_label} cited pages"
        else:
            d3 = f"No brand pages found in {platform_label} cited pages"

        # 4. AI Prompt Coverage (platform-specific)
        n_target = len(responses_target.get(src, []))
        if n_target >= 3:
            s4 = "pass"
        elif n_target >= 1:
            s4 = "partial"
        else:
            s4 = "needs_work"
        plural = "s" if n_target != 1 else ""
        d4 = f"Brand mentioned in {n_target} AI response{plural} on {platform_label}"

        result[src] = [
            {"label": "Platform Visibility",    "sublabel": f"Brand mentioned in {platform_label} answers",           "status": s1,       "detail": d1},
            {"label": "AI Share of Voice",       "sublabel": "Top ranking among tracked competitors",                  "status": s_sov,    "detail": d_sov},
            {"label": "Domain in AI Citations",  "sublabel": f"Brand domain cited by {platform_label}",                "status": s2,       "detail": d2},
            {"label": "Page-level Citations",    "sublabel": f"Brand pages linked in {platform_label} responses",      "status": s3,       "detail": d3},
            {"label": "AI Prompt Coverage",      "sublabel": f"Brand appears in {platform_label} topic responses",     "status": s4,       "detail": d4},
            {"label": "Overall Competitiveness", "sublabel": "Total AI mentions vs competitor average",                 "status": s_overall,"detail": d_overall},
        ]

    return result


def _build_health_checklist_html(items_by_src):
    """Return HTML string for per-platform health checklist panels.
    items_by_src is {src: [6 items]} — one .hc-panel per platform.
    """
    PLATFORM_ORDER = [
        ("google_ai_overviews", "Google AI Overviews"),
        ("chatgpt",             "ChatGPT"),
        ("gemini",              "Gemini"),
    ]
    STATUS_CFG = {
        "pass":       {"color": "#44a2a5", "bg": "#e6f6f6", "border": "#44a2a5", "label": "PASS",       "icon": "✓"},
        "partial":    {"color": "#f7991a", "bg": "#fef5e7", "border": "#f7991a", "label": "PARTIAL",    "icon": "◑"},
        "needs_work": {"color": "#bf415c", "bg": "#fce8ed", "border": "#bf415c", "label": "NEEDS WORK", "icon": "!"},
    }
    html = ""
    for idx, (src, _label) in enumerate(PLATFORM_ORDER):
        items = items_by_src.get(src, [])
        display = "" if idx == 0 else "display:none"
        cards = ""
        for item in items:
            cfg = STATUS_CFG.get(item["status"], STATUS_CFG["needs_work"])
            cards += (
                f'<div class="hc-item" style="border-left:4px solid {cfg["border"]}">'
                f'<div class="hc-dot" style="background:{cfg["color"]}">{cfg["icon"]}</div>'
                f'<div class="hc-body">'
                f'<div class="hc-label">{item["label"]}</div>'
                f'<div class="hc-sublabel">{item["sublabel"]}</div>'
                f'<div class="hc-detail">{item["detail"]}</div>'
                f'</div>'
                f'<div class="hc-badge" style="background:{cfg["bg"]};color:{cfg["color"]}">{cfg["label"]}</div>'
                f'</div>'
            )
        html += f'<div class="hc-panel hc-grid" data-src="{src}" style="{display}">{cards}</div>'
    return html


# ─── Highlight brand names inside response text ──────────
def _highlight_brands(text, brands, css_class="brand-mention"):
    """Wrap each brand name in <mark> tag for highlighting."""
    if not text:
        return ""
    result = str(text)
    for b in brands:
        if b and len(b.strip()) > 1:
            pattern = re.compile(re.escape(b.strip()), re.IGNORECASE)
            result = pattern.sub(
                f'<mark class="{css_class}">{b.strip()}</mark>', result
            )
    return result


def _render_citations(links):
    """Render a links list (from Ahrefs ai-responses) as favicon icon badges.
    Each link can be a URL string or a dict with a 'url' key.
    Shows up to 6 favicons; deduplicates by domain."""
    if not links:
        return '<span style="color:#a0aec0;font-size:11px">—</span>'
    # If stored as JSON string, parse it
    if isinstance(links, str):
        try:
            links = json.loads(links)
        except Exception:
            return '<span style="color:#a0aec0;font-size:11px">—</span>'
    if not isinstance(links, list):
        return '<span style="color:#a0aec0;font-size:11px">—</span>'

    items = []
    seen = set()
    for link in links[:8]:
        url = link.get("url", "") if isinstance(link, dict) else str(link)
        if not url:
            continue
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        try:
            domain = urlparse(url).netloc.lstrip("www.")
        except Exception:
            domain = url
        if not domain or domain in seen:
            continue
        seen.add(domain)
        safe_url    = _html_escape(url)
        safe_domain = _html_escape(domain)
        items.append(
            f'<a href="{safe_url}" target="_blank" rel="noopener" title="{safe_domain}" '
            f'style="display:inline-block;margin-right:3px;vertical-align:middle">'
            f'<img src="https://www.google.com/s2/favicons?domain={safe_domain}&sz=16" '
            f'width="16" height="16" style="border-radius:3px;vertical-align:middle" '
            f'onerror="this.style.display=\'none\'">'
            f'</a>'
        )
    return "".join(items) if items else '<span style="color:#a0aec0;font-size:11px">—</span>'


def _render_mention_tags(response_text, all_brands, brand_color_map):
    """Return colored brand tag chips for each brand found in response_text."""
    if not response_text:
        return '<span style="color:#a0aec0;font-size:11px">—</span>'
    tags = []
    for b in all_brands:
        if not b or len(b.strip()) < 2:
            continue
        if re.search(re.escape(b.strip()), response_text, re.IGNORECASE):
            color = brand_color_map.get(b, BRAND_COLORS[0])
            safe_b = _html_escape(b)
            # parse hex → rgba for transparent background
            try:
                r = int(color[1:3], 16)
                g = int(color[3:5], 16)
                bl = int(color[5:7], 16)
                bg = f"rgba({r},{g},{bl},0.12)"
            except Exception:
                bg = color + "20"
            tags.append(
                f'<span style="background:{bg};color:{color};font-size:10px;'
                f'font-weight:700;padding:2px 8px;border-radius:10px;'
                f'white-space:nowrap;display:inline-block;margin:1px 1px">'
                f'{safe_b}</span>'
            )
    return "".join(tags) if tags else '<span style="color:#a0aec0;font-size:11px">—</span>'


# ─── Master report HTML generator ─────────────────────────
def generate_report_html(brand, competitors_str, market, company, data, lead_id=""):
    competitors_list = [c.strip() for c in competitors_str.split(",") if c.strip()]
    report_date = datetime.now().strftime("%B %Y")
    report_datetime = datetime.now().strftime("%d %b %Y %H:%M")

    mentions_by_source    = data.get("mentions_by_source", {})
    brand_totals_all      = data.get("brand_totals_all", {})
    sov_data              = data.get("sov", [])
    history_by_source     = data.get("mentions_history", {})
    cited_by_source       = data.get("cited_domains", {})
    cited_pages_by_source = data.get("cited_pages", {})
    responses_target      = data.get("ai_responses_target", {})
    responses_competitors = data.get("ai_responses_competitors", {})

    # backward-compat: ai_responses (old) → ai_responses_target
    if not responses_target and data.get("ai_responses"):
        old = data["ai_responses"]
        responses_target = {k: v[:5] for k, v in old.items()}
        responses_competitors = {k: [] for k in old}

    # backward-compat: history format
    if isinstance(history_by_source, list):
        history_by_source = {"google_ai_overviews": history_by_source}
    if isinstance(cited_by_source, list):
        cited_by_source = {"google_ai_overviews": cited_by_source}

    # ── Brand color map (for mention tags) ───────────────
    all_brands_for_mentions = [brand] + competitors_list
    brand_color_map = {
        b: BRAND_COLORS[i % len(BRAND_COLORS)]
        for i, b in enumerate(all_brands_for_mentions)
    }

    # ── Key Metrics ────────────────────────────────────────
    sov_pct   = _calc_sov(brand, sov_data, brand_totals_all)
    rank      = _calc_rank(brand, brand_totals_all)
    total_brd = len(brand_totals_all)

    # All-platform total mentions for this brand
    all_platforms_total = 0
    for k, v in brand_totals_all.items():
        if k.lower() == brand.lower():
            all_platforms_total = _safe_int(v)
            break

    # ── Health Checklist ──────────────────────────────────
    health_items     = _compute_health_checklist(
        brand, competitors_list, mentions_by_source,
        brand_totals_all, rank, total_brd,
        cited_by_source, cited_pages_by_source, responses_target
    )
    health_checklist_html = _build_health_checklist_html(health_items)

    # ── Platform table ────────────────────────────────────
    platform_table_rows = _build_platform_table(
        brand, competitors_list, mentions_by_source, brand_totals_all
    )

    # ── Build per-platform JSON for multi-brand chart ───
    all_brands_ordered = [brand] + competitors_list
    history_json = {}
    for src, raw in history_by_source.items():
        if isinstance(raw, dict):
            # New: {brand: [rows]}
            date_to_mentions = {}
            all_dates = set()
            for b, rows in raw.items():
                date_to_mentions[b] = {}
                for r in rows:
                    d = r.get("date", "")
                    if d:
                        all_dates.add(d)
                        date_to_mentions[b][d] = _safe_int(r.get("mentions", 0))
            dates_sorted = sorted(all_dates)
            labels = [_fmt_date_label(d) for d in dates_sorted]
            datasets = []
            for i, b in enumerate(all_brands_ordered):
                if b not in date_to_mentions:
                    continue
                values = [date_to_mentions[b].get(d, 0) for d in dates_sorted]
                color = BRAND_COLORS[i % len(BRAND_COLORS)]
                datasets.append({"brand": b, "values": values, "color": color})
            history_json[src] = {"labels": labels, "datasets": datasets}
        else:
            # Old: [rows] single brand
            rows = raw if isinstance(raw, list) else []
            if rows:
                history_json[src] = {
                    "labels": [_fmt_date_label(r.get("date", "")) for r in rows],
                    "datasets": [{
                        "brand": brand,
                        "values": [_safe_int(r.get("mentions", 0)) for r in rows],
                        "color": BRAND_COLORS[0],
                    }],
                }
            else:
                history_json[src] = {"labels": [], "datasets": []}
    history_json_str = json.dumps(history_json)

    # ── Cited Pages HTML per source ───────────────────────
    cited_pages_html_by_src = {}
    for src, rows in cited_pages_by_source.items():
        rows_html = ""
        for i, row in enumerate(rows[:10], 1):
            url    = row.get("url", "-")
            # Ensure URL has a protocol so browsers don't treat it as a relative path
            if url and url != "-" and not url.startswith(("http://", "https://")):
                url = "https://" + url
            cited  = _fmt_num(row.get("responses", 0))
            volume = _fmt_num(row.get("volume", 0))
            # Extract domain for favicon + short display
            try:
                parsed = urlparse(url)
                domain = parsed.netloc or url
            except Exception:
                domain = url
            favicon = f"https://www.google.com/s2/favicons?domain={domain}&sz=32"
            # Truncate URL for display
            url_display = url.replace("https://", "").replace("http://", "")
            if len(url_display) > 65:
                url_display = url_display[:62] + "…"
            url_esc = _html_escape(url, quote=True)
            rows_html += (
                f'<tr>'
                f'<td class="rank-cell">{i}</td>'
                f'<td class="domain-cell" style="max-width:440px">'
                f'<img src="{favicon}" class="favicon-img" onerror="this.style.display=\'none\'">'
                f'<a href="{url_esc}" target="_blank" rel="noopener" '
                f'style="color:var(--navy);text-decoration:none;" '
                f'onmouseover="this.style.textDecoration=\'underline\'" '
                f'onmouseout="this.style.textDecoration=\'none\'">'
                f'{url_display}</a></td>'
                f'<td class="num-cell">{cited}</td>'
                f'<td class="num-cell">{volume}</td>'
                f'</tr>'
            )
        cited_pages_html_by_src[src] = (
            rows_html or
            '<tr><td colspan="4" class="empty-cell">No cited page data available</td></tr>'
        )

    # ── Cited Domains HTML per source (with favicons) ─────
    cited_html_by_src = {}
    for src, rows in cited_by_source.items():
        rows_html = ""
        for i, row in enumerate(rows[:8], 1):
            domain    = row.get("domain", "-")
            cited     = _fmt_num(row.get("responses", row.get("response", row.get("cited_in", 0))))
            volume    = _fmt_num(row.get("volume", 0))
            is_brand  = brand.lower() in domain.lower()
            highlight = ' class="cited-brand-row"' if is_brand else ""
            favicon   = f"https://www.google.com/s2/favicons?domain={domain}&sz=32"
            rows_html += (
                f'<tr{highlight}>'
                f'<td class="rank-cell">{i}</td>'
                f'<td class="domain-cell">'
                f'<img src="{favicon}" class="favicon-img" onerror="this.style.display=\'none\'">'
                f' {domain}</td>'
                f'<td class="num-cell">{cited}</td>'
                f'<td class="num-cell">{volume}</td>'
                f'</tr>'
            )
        cited_html_by_src[src] = rows_html or '<tr><td colspan="4" class="empty-cell">No cited domain data available</td></tr>'

    # ── AI Responses HTML ─────────────────────────────────
    # Pre-compute string snippets to avoid f-string backslash issues
    _no_resp_html = '<span class="no-resp">—</span>'
    _view_btn     = '<span class="view-more-btn">View full \u2197</span>'

    resp_html_by_src = {}
    for src in PLATFORM_ORDER:
        target_rows       = responses_target.get(src, [])[:10]
        # Competitor rows already filtered at API level (brand excluded from Q+R)
        comp_rows_deduped = responses_competitors.get(src, [])[:5]

        rows_html = ""
        counter = 1

        for row in target_rows:
            q         = row.get("question", "-")
            resp      = row.get("response") or row.get("ai_response") or row.get("answer") or ""
            resp_short = resp[:280] + ("\u2026" if len(resp) > 280 else "")
            resp_hl   = _highlight_brands(resp_short, [brand], "brand-mention-target") or _no_resp_html
            v         = _fmt_num(row.get("volume", 0))
            q_esc     = _html_escape(q, quote=True)
            resp_esc  = _html_escape(resp, quote=True)
            view_btn  = _view_btn if resp else ""
            links_raw = row.get("links")
            cites     = _render_citations(links_raw)
            mentions  = _render_mention_tags(resp, all_brands_for_mentions, brand_color_map)
            links_esc = _html_escape(json.dumps(links_raw if links_raw is not None else []), quote=True)

            rows_html += (
                f'<tr class="prompt-row"'
                f' data-question="{q_esc}"'
                f' data-response="{resp_esc}"'
                f' data-type="target"'
                f' data-volume="{v}"'
                f' data-platform="{src}"'
                f' data-links="{links_esc}">'
                f'<td class="rank-cell">{counter}</td>'
                f'<td><span class="type-badge you-badge">\U0001f3af You</span></td>'
                f'<td class="question-cell">{q}</td>'
                f'<td class="resp-cell">{resp_hl}{view_btn}</td>'
                f'<td class="mentions-cell">{mentions}</td>'
                f'<td class="cites-cell">{cites}</td>'
                f'<td class="num-cell">{v}</td>'
                f'</tr>'
            )
            counter += 1

        for comp_idx, row in enumerate(comp_rows_deduped):
            q         = row.get("question", "-")
            resp      = row.get("response") or row.get("ai_response") or row.get("answer") or ""
            resp_short = resp[:280] + ("\u2026" if len(resp) > 280 else "")
            resp_hl   = _highlight_brands(resp_short, competitors_list, "brand-mention-comp") or _no_resp_html
            v         = _fmt_num(row.get("volume", 0))
            q_esc     = _html_escape(q, quote=True)
            resp_esc  = _html_escape(resp, quote=True)
            view_btn  = _view_btn if resp else ""
            links_raw = row.get("links")
            cites     = _render_citations(links_raw)
            mentions  = _render_mention_tags(resp, all_brands_for_mentions, brand_color_map)
            links_esc = _html_escape(json.dumps(links_raw if links_raw is not None else []), quote=True)
            locked_cls = " comp-row-locked" if comp_idx >= 1 else ""

            rows_html += (
                f'<tr class="prompt-row comp-row{locked_cls}"'
                f' data-question="{q_esc}"'
                f' data-response="{resp_esc}"'
                f' data-type="comp"'
                f' data-volume="{v}"'
                f' data-platform="{src}"'
                f' data-links="{links_esc}">'
                f'<td class="rank-cell">{counter}</td>'
                f'<td><span class="type-badge comp-badge">\U0001f3c1 Competitor</span></td>'
                f'<td class="question-cell">{q}</td>'
                f'<td class="resp-cell">{resp_hl}{view_btn}</td>'
                f'<td class="mentions-cell">{mentions}</td>'
                f'<td class="cites-cell">{cites}</td>'
                f'<td class="num-cell">{v}</td>'
                f'</tr>'
            )
            counter += 1

        if not rows_html:
            rows_html = '<tr><td colspan="7" class="empty-cell">No AI response data available for this platform</td></tr>'
        resp_html_by_src[src] = rows_html

    # ── Build all_brands SOV list for sidebar ─────────────
    sorted_brands = sorted(brand_totals_all.items(), key=lambda x: x[1], reverse=True)
    sov_total = sum(v for _, v in sorted_brands) or 1
    sov_sidebar_html = ""
    for i, (b, total) in enumerate(sorted_brands[:6]):
        pct   = round(total / sov_total * 100, 1)
        color = BRAND_COLORS[i % len(BRAND_COLORS)]
        tag   = '<span class="you-tag">YOU</span>' if b.lower() == brand.lower() else ""
        sov_sidebar_html += (
            f'<div class="sov-row">'
            f'<div class="sov-label">{b} {tag}</div>'
            f'<div class="sov-bar-wrap">'
            f'<div class="sov-bar" style="width:{pct}%;background:{color}"></div>'
            f'</div>'
            f'<div class="sov-pct">{pct}%</div>'
            f'</div>'
        )

    # ── Pre-compute panel HTML ────────────────────────────
    cited_pages_panels_html = ""
    for i, src in enumerate(PLATFORM_ORDER):
        row_html = cited_pages_html_by_src.get(
            src,
            '<tr><td colspan="4" class="empty-cell">No cited page data available</td></tr>'
        )
        hidden = ' style="display:none"' if i > 0 else ''
        cited_pages_panels_html += (
            f'<div class="src-panel" data-src="{src}"{hidden}>'
            f'<table class="data-table"><thead><tr>'
            f'<th>#</th><th>Page URL</th>'
            f'<th style="text-align:right">Cited In</th>'
            f'<th style="text-align:right">Est. Volume</th>'
            f'</tr></thead><tbody>{row_html}</tbody></table></div>'
        )

    cited_panels_html = ""
    for i, (src, row_html) in enumerate(cited_html_by_src.items()):
        hidden = ' style="display:none"' if i > 0 else ''
        cited_panels_html += (
            f'<div class="src-panel" data-src="{src}"{hidden}>'
            f'<table class="data-table"><thead><tr>'
            f'<th>#</th><th>Domain</th>'
            f'<th style="text-align:right">Cited In</th>'
            f'<th style="text-align:right">Est. Volume</th>'
            f'</tr></thead><tbody>{row_html}</tbody></table></div>'
        )

    # Pass brand color map to JS
    brand_color_map_js = json.dumps(brand_color_map)

    resp_panels_html = ""
    for i, src in enumerate(PLATFORM_ORDER):
        rows_html = resp_html_by_src.get(src, '<tr><td colspan="7" class="empty-cell">No data available</td></tr>')
        hidden = ' style="display:none"' if i > 0 else ''
        resp_panels_html += (
            f'<div class="src-panel resp-panel-wrap" data-src="{src}"{hidden}>'
            f'<table class="data-table prompts-table"><thead><tr>'
            f'<th style="width:36px">#</th>'
            f'<th style="width:110px">Type</th>'
            f'<th style="width:200px">Prompt / Question</th>'
            f'<th>AI Response (excerpt)</th>'
            f'<th style="width:120px">Mentions</th>'
            f'<th style="width:130px">Citations</th>'
            f'<th style="text-align:right;width:80px">Volume</th>'
            f'</tr></thead><tbody>{rows_html}</tbody></table>'
            f'<div class="paywall-banner" onclick="openUnlockModal()">'
            f'<div class="paywall-fade"></div>'
            f'<div class="paywall-cta">'
            f'<div class="paywall-lock">🔒</div>'
            f'<div class="paywall-title">Unlock Competitor Intelligence</div>'
            f'<div class="paywall-sub">ดู AI Response ของคู่แข่งแบบเต็ม พร้อม Citation &amp; Mention analysis</div>'
            f'<button class="paywall-btn">รับ Full Report &rarr;</button>'
            f'</div>'
            f'</div>'
            f'</div>'
        )

    platform_thead = "".join(
        f'<th style="text-align:right">{DATA_SOURCE_LABELS[s]}</th>'
        for s in PLATFORM_ORDER
    )

    # Pre-compute strings that would be problematic inside f-string expressions
    _no_data_row    = ('<tr><td colspan="8" style="text-align:center;padding:20px;color:#a0aec0">'
                       'No data available \u2014 verify brand name and market</td></tr>')

    # Pre-compute JS-safe brand variables
    brand_js       = json.dumps(brand)
    competitors_js = json.dumps(competitors_list)
    competitors_joined = ', '.join(competitors_list)

    html = f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>AI Visibility Report \u2014 {brand}</title>
<script src="https://cdn.jsdelivr.net/npm/apexcharts@3.45.2/dist/apexcharts.min.js"></script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
<style>
  /* ── Brand Colors ── */
  :root {{
    --navy:   #1d252d;
    --blue:   #4d62a7;
    --smoky:  #dfe6ef;
    --egg:    #d9d4c8;
    --red:    #bf415c;
    --teal:   #44a2a5;
    --orange: #f7991a;
  }}

  /* ── Reset & Base ── */
  *, *::before, *::after {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:'Inter','Segoe UI',Arial,sans-serif;
    background:var(--smoky); color:var(--navy); }}
  a {{ color:inherit; text-decoration:none; }}

  /* ── Page Layout ── */
  .page {{ max-width:1100px; margin:0 auto; padding:20px; }}

  /* ── Header ── */
  .report-header {{
    background:var(--navy); color:#fff; border-radius:16px;
    padding:32px 40px 28px; margin-bottom:24px;
    position:relative; overflow:hidden;
  }}
  .report-header::before {{
    content:''; position:absolute; right:-80px; top:-80px;
    width:320px; height:320px; border-radius:50%;
    background:rgba(77,98,167,0.12);
  }}
  .report-header::after {{
    content:''; position:absolute; left:-40px; bottom:-60px;
    width:200px; height:200px; border-radius:50%;
    background:rgba(68,162,165,0.08);
  }}
  .header-top {{ display:flex; justify-content:space-between;
    align-items:flex-start; position:relative; z-index:1; }}
  .brand-logo img {{ height:26px; width:auto; display:block; margin-bottom:16px; }}
  .report-title {{ font-size:26px; font-weight:900; margin:0 0 6px;
    letter-spacing:-0.5px; }}
  .report-subtitle {{ font-size:13px; opacity:.7; line-height:1.6; }}
  .header-meta {{ text-align:right; font-size:12px; opacity:.55; line-height:1.7; }}
  .header-meta strong {{ color:rgba(255,255,255,0.8); }}
  .powered-by {{ margin-top:10px; font-size:11px; opacity:.4; }}

  /* ── Metric Cards ── */
  .metric-grid {{ display:grid; grid-template-columns:repeat(4,1fr); gap:16px;
    margin-bottom:24px; }}
  .metric-card {{ background:#fff; border-radius:12px; padding:20px 22px;
    box-shadow:0 2px 8px rgba(29,37,45,0.08); position:relative; }}
  .metric-card.highlight {{ border-top:3px solid var(--blue); }}
  .metric-label {{ font-size:10px; font-weight:700; color:#718096;
    text-transform:uppercase; letter-spacing:1.2px; margin-bottom:8px; }}
  .metric-value {{ font-size:30px; font-weight:900; color:var(--navy);
    line-height:1; letter-spacing:-1px; }}
  .metric-sub {{ font-size:12px; color:#718096; margin-top:5px; }}
  .metric-rank {{ position:absolute; right:16px; top:16px;
    background:var(--blue); color:#fff; font-size:10px; font-weight:700;
    padding:3px 9px; border-radius:20px; letter-spacing:.3px; }}

  /* ── Section ── */
  .section {{ background:#fff; border-radius:14px; padding:28px 30px;
    box-shadow:0 2px 8px rgba(29,37,45,0.07); margin-bottom:24px; }}
  .section-title {{
    font-size:11px; font-weight:800; letter-spacing:1.5px;
    text-transform:uppercase; color:var(--navy); margin-bottom:20px;
    padding-bottom:12px; border-bottom:2px solid var(--smoky);
    display:flex; align-items:center; gap:8px; flex-wrap:wrap;
  }}
  .section-title .dot {{
    width:9px; height:9px; border-radius:50%; background:var(--blue);
    display:inline-block; flex-shrink:0;
  }}

  /* ── Two-column layout ── */
  .two-col {{ display:grid; grid-template-columns:1fr 1fr; gap:20px;
    margin-bottom:24px; }}
  .two-col .section {{ margin-bottom:0; }}

  /* ── Table ── */
  .data-table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  .data-table th {{
    background:var(--smoky); color:var(--navy); font-weight:700;
    font-size:10px; text-transform:uppercase; letter-spacing:.8px;
    padding:10px 12px; text-align:left; border-bottom:2px solid var(--egg);
  }}
  .data-table td {{ padding:10px 12px; border-bottom:1px solid #f0f4f8; }}
  .data-table tr:last-child td {{ border-bottom:none; }}
  .brand-row-highlight {{ background:#f5f7ff; }}
  .brand-row-highlight td {{ font-weight:600; }}
  .brand-cell {{ font-weight:600; }}
  .num-cell {{ text-align:right; font-variant-numeric:tabular-nums; color:#4a5568; }}
  .rank-cell {{ width:36px; text-align:center; color:#a0aec0; font-size:12px; }}
  .domain-cell {{ font-weight:500; }}
  .question-cell {{ color:var(--navy); max-width:200px; font-weight:600; font-size:13px; }}
  .cited-brand-row td {{ color:var(--red) !important; font-weight:700 !important; }}
  .empty-cell {{ text-align:center; padding:20px; color:#a0aec0; font-style:italic; }}

  /* ── Favicon ── */
  .favicon-img {{
    width:16px; height:16px; vertical-align:middle;
    margin-right:6px; border-radius:2px; display:inline-block;
  }}

  /* ── AI Response Cell ── */
  .resp-cell {{ font-size:12px; color:#4a5568; line-height:1.55;
    max-width:480px; word-break:break-word; }}
  .no-resp {{ color:#cbd5e0; font-style:italic; }}
  .prompts-table .data-table td {{ vertical-align:top; padding:12px; }}

  /* ── Mentions Cell ── */
  .mentions-cell {{ width:120px; vertical-align:middle; line-height:1.6; }}

  /* ── Citations Cell ── */
  .cites-cell {{ width:130px; white-space:nowrap; vertical-align:middle; }}
  .cites-cell a {{ opacity:0.85; transition:opacity .15s; }}
  .cites-cell a:hover {{ opacity:1; }}

  /* ── View More Button ── */
  .view-more-btn {{
    display:inline-block; font-size:11px; font-weight:600;
    color:var(--blue); cursor:pointer; margin-left:6px;
    white-space:nowrap; opacity:.8; vertical-align:middle;
    pointer-events:auto;
  }}
  .view-more-btn:hover {{ opacity:1; text-decoration:underline; }}

  /* ── Prompt Row Hover ── */
  .prompt-row {{ cursor:pointer; transition:background .1s; }}
  .prompt-row:hover td {{ background:#f5f8ff !important; }}

  /* ── Brand Highlight ── */
  .brand-mention-target {{
    background:#fef9c3; color:#854d0e; font-weight:700;
    padding:0 3px; border-radius:3px; white-space:nowrap;
  }}
  .brand-mention-comp {{
    background:#fce7f3; color:#9d174d; font-weight:700;
    padding:0 3px; border-radius:3px; white-space:nowrap;
  }}

  /* ── Type Badges ── */
  .type-badge {{ font-size:10px; font-weight:700; padding:3px 8px;
    border-radius:20px; white-space:nowrap; display:inline-block; }}
  .you-badge  {{ background:var(--red); color:#fff; }}
  .comp-badge {{ background:#fce7f3; color:#9d174d; }}

  /* ── Legend Chips ── */
  .legend-chips {{ display:flex; gap:8px; margin-left:auto; flex-wrap:wrap; }}
  .legend-chip {{ font-size:11px; font-weight:600; padding:3px 10px;
    border-radius:20px; letter-spacing:.2px; }}
  .you-chip  {{ background:var(--red); color:#fff; }}
  .comp-chip {{ background:#fce7f3; color:#9d174d; }}

  /* ── Badges ── */
  .you-tag {{
    background:var(--red); color:#fff; font-size:9px; font-weight:700;
    padding:2px 6px; border-radius:8px; margin-left:4px;
  }}
  .brand-tag {{
    background:rgba(77,98,167,0.1); color:var(--blue); font-size:11px;
    font-weight:600; padding:2px 8px; border-radius:8px;
  }}

  /* ── SOV Bar Chart ── */
  .sov-row {{ display:flex; align-items:center; gap:8px; margin-bottom:10px; }}
  .sov-label {{ font-size:13px; font-weight:600; width:140px; flex-shrink:0;
    white-space:nowrap; overflow:hidden; text-overflow:ellipsis;
    color:var(--navy); }}
  .sov-bar-wrap {{ flex:1; background:var(--smoky); border-radius:6px; height:10px; }}
  .sov-bar {{ height:10px; border-radius:6px; transition:width .6s; }}
  .sov-pct {{ font-size:13px; font-weight:700; width:44px; text-align:right;
    color:var(--navy); }}

  /* ── Chart Container ── */
  .chart-wrap {{ position:relative; min-height:340px; }}
  #historyChart {{ min-height:300px; }}

  /* ── Modal Overlay ── */
  .modal-overlay {{
    position:fixed; top:0; left:0; right:0; bottom:0;
    background:rgba(29,37,45,0.6); z-index:9999;
    display:none; align-items:center; justify-content:center;
    backdrop-filter:blur(3px); padding:20px;
  }}
  .modal-overlay.active {{ display:flex; }}
  .modal-box {{
    background:#fff; border-radius:18px; max-width:740px; width:100%;
    max-height:85vh; overflow-y:auto;
    box-shadow:0 28px 90px rgba(0,0,0,0.25);
    animation:modalIn .22s cubic-bezier(.34,1.56,.64,1);
  }}
  @keyframes modalIn {{
    from {{ opacity:0; transform:scale(0.93) translateY(16px); }}
    to   {{ opacity:1; transform:scale(1) translateY(0); }}
  }}
  .modal-header {{
    background:var(--navy); color:#fff;
    border-radius:18px 18px 0 0; padding:22px 28px 20px;
    display:flex; align-items:flex-start; justify-content:space-between; gap:16px;
    position:sticky; top:0; z-index:1;
  }}
  .modal-header-inner {{ flex:1; min-width:0; }}
  .modal-platform-badge {{
    font-size:10px; font-weight:700; text-transform:uppercase; letter-spacing:1px;
    background:rgba(255,255,255,0.12); color:#fff;
    padding:3px 10px; border-radius:20px; display:inline-block; margin-bottom:10px;
  }}
  .modal-type-row {{ margin-bottom:8px; }}
  .modal-question {{
    font-size:17px; font-weight:800; line-height:1.4; letter-spacing:-0.3px;
  }}
  .modal-close {{
    background:rgba(255,255,255,0.12); border:none; color:#fff;
    width:34px; height:34px; border-radius:50%; font-size:18px;
    cursor:pointer; display:flex; align-items:center; justify-content:center;
    flex-shrink:0; transition:background .15s; line-height:1;
  }}
  .modal-close:hover {{ background:rgba(255,255,255,0.22); }}
  .modal-body {{ padding:26px 28px 30px; }}
  .modal-meta {{
    display:flex; gap:20px; margin-bottom:20px;
    padding-bottom:16px; border-bottom:1px solid var(--smoky);
    flex-wrap:wrap;
  }}
  .modal-meta-item {{
    font-size:11px; font-weight:700; text-transform:uppercase;
    letter-spacing:.8px; color:#a0aec0;
  }}
  .modal-meta-val {{ font-size:13px; font-weight:700; color:var(--navy); margin-left:4px; }}
  .modal-response-label {{
    font-size:10px; font-weight:700; text-transform:uppercase;
    letter-spacing:1px; color:#a0aec0; margin-bottom:12px;
  }}
  .modal-response-text {{
    font-size:14px; line-height:1.78; color:#2d3748;
    word-break:break-word;
  }}
  .modal-response-text h1,.modal-response-text h2,.modal-response-text h3 {{
    font-size:15px; font-weight:700; color:#1a202c;
    margin:16px 0 6px;
  }}
  .modal-response-text h1 {{ font-size:17px; }}
  .modal-response-text p {{ margin:0 0 10px; }}
  .modal-response-text ul,.modal-response-text ol {{
    padding-left:20px; margin:8px 0 12px;
  }}
  .modal-response-text li {{ margin-bottom:4px; }}
  .modal-response-text a {{
    color:#4d62a7; text-decoration:underline;
  }}
  .modal-response-text a:hover {{ color:#2d3a80; }}
  .modal-response-text strong {{ font-weight:700; color:#1a202c; }}
  .modal-response-text em {{ font-style:italic; }}
  .modal-response-text hr {{
    border:none; border-top:1px solid #e2e8f0; margin:14px 0;
  }}
  .modal-response-text code {{
    background:#f0f4f8; padding:1px 5px; border-radius:4px;
    font-size:12px; font-family:monospace;
  }}
  .modal-hint {{
    margin-top:18px; font-size:11px; color:#a0aec0; text-align:center;
  }}

  /* ── Modal Two-Column Body ── */
  .modal-box {{ max-width:960px; }}
  .modal-body-cols {{
    display:flex; gap:24px; align-items:flex-start;
  }}
  .modal-col-left {{ flex:1; min-width:0; }}
  .modal-col-right {{
    width:240px; flex-shrink:0;
    border-left:1px solid var(--smoky); padding-left:20px;
  }}
  .modal-sidebar-section {{ margin-bottom:20px; }}
  .modal-mentions-wrap {{ display:flex; flex-wrap:wrap; gap:4px; margin-top:8px; }}
  .modal-mention-tag {{
    font-size:11px; font-weight:700; padding:3px 9px; border-radius:10px;
    white-space:nowrap; display:inline-block;
  }}
  .modal-citations-list {{ margin-top:8px; }}
  .modal-citation-item {{
    display:flex; align-items:center; gap:7px;
    padding:5px 0; border-bottom:1px solid #f0f4f8;
    font-size:12px; color:#4a5568;
  }}
  .modal-citation-item:last-child {{ border-bottom:none; }}
  .modal-citation-item a {{
    color:var(--navy); text-decoration:none; word-break:break-all;
    font-weight:500; line-height:1.3;
  }}
  .modal-citation-item a:hover {{ text-decoration:underline; color:var(--blue); }}
  .modal-no-citations {{
    font-size:11px; color:#a0aec0; font-style:italic; margin-top:8px;
  }}
  @media (max-width:640px) {{
    .modal-body-cols {{ flex-direction:column; }}
    .modal-col-right {{ width:100%; border-left:none; padding-left:0;
      border-top:1px solid var(--smoky); padding-top:16px; }}
  }}

  /* ── Footer ── */
  .report-footer {{
    text-align:center; font-size:11px; color:#7a8fa3;
    padding:20px 0 10px; border-top:1px solid var(--egg); margin-top:8px;
  }}
  .report-footer img {{ height:18px; width:auto; vertical-align:middle;
    margin-right:8px; opacity:.6; }}

  /* ── Platform Tabs ── */
  .platform-tabs-bar {{
    display:flex; align-items:center; gap:12px;
    background:#fff; border-radius:12px; padding:12px 20px;
    margin-bottom:20px; box-shadow:0 2px 8px rgba(29,37,45,0.07);
  }}
  .tabs-label {{
    font-size:11px; font-weight:700; text-transform:uppercase;
    letter-spacing:1px; color:#a0aec0; flex-shrink:0;
  }}
  .platform-tabs {{ display:flex; gap:6px; flex-wrap:wrap; }}
  .ptab {{
    background:var(--smoky); color:var(--navy); border:none; cursor:pointer;
    padding:7px 16px; border-radius:20px; font-size:12px; font-weight:600;
    font-family:'Inter',sans-serif; transition:all .15s;
  }}
  .ptab:hover {{ background:var(--egg); }}
  .ptab.active {{
    background:var(--navy); color:#fff;
    box-shadow:0 2px 6px rgba(29,37,45,0.25);
  }}

  /* ── Health Checklist ── */
  .hc-grid {{
    display:grid; grid-template-columns:repeat(2, 1fr); gap:14px;
  }}
  .hc-item {{
    display:flex; align-items:flex-start; gap:12px;
    background:#fafbfc; border-radius:10px; padding:14px 16px;
    border-left:4px solid #ccc;
    transition: box-shadow .15s;
  }}
  .hc-item:hover {{ box-shadow:0 3px 12px rgba(29,37,45,0.08); }}
  .hc-dot {{
    width:32px; height:32px; border-radius:50%;
    display:flex; align-items:center; justify-content:center;
    font-size:14px; font-weight:900; color:#fff; flex-shrink:0;
    margin-top:2px;
  }}
  .hc-body {{ flex:1; min-width:0; }}
  .hc-label {{
    font-size:13px; font-weight:700; color:var(--navy);
    margin-bottom:2px; line-height:1.3;
  }}
  .hc-sublabel {{
    font-size:11px; color:#718096; margin-bottom:5px; line-height:1.4;
  }}
  .hc-detail {{
    font-size:11px; color:#4a5568; font-weight:500; line-height:1.4;
  }}
  .hc-badge {{
    font-size:10px; font-weight:800; letter-spacing:.8px;
    padding:4px 10px; border-radius:20px; white-space:nowrap;
    align-self:flex-start; flex-shrink:0;
  }}
  .hc-legend {{
    display:flex; gap:16px; margin-bottom:18px; flex-wrap:wrap;
  }}
  .hc-legend-item {{
    display:flex; align-items:center; gap:6px;
    font-size:11px; font-weight:600; color:#4a5568;
  }}
  .hc-legend-dot {{
    width:10px; height:10px; border-radius:50%;
  }}

  /* ── Print ── */
  @media print {{
    body {{ background:#fff; }}
    .page {{ max-width:100%; padding:10px; }}
    .section, .metric-card {{ box-shadow:none; border:1px solid #e2e8f0; }}
    .platform-tabs-bar {{ display:none; }}
    .src-panel {{ display:block !important; }}
    .modal-overlay {{ display:none !important; }}
  }}

  /* ── Competitor Paywall ─────────────────────────────── */
  tr.comp-row-locked td {{
    filter: blur(5px);
    user-select: none;
    pointer-events: none;
    opacity: 0.7;
  }}
  .resp-panel-wrap {{
    position: relative;
  }}
  .paywall-banner {{
    position: relative;
    margin-top: -130px;
    padding-top: 130px;
    cursor: pointer;
    z-index: 10;
  }}
  .paywall-fade {{
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 140px;
    background: linear-gradient(to bottom, rgba(255,255,255,0) 0%, rgba(255,255,255,0.97) 70%, #fff 100%);
    pointer-events: none;
  }}
  .paywall-cta {{
    background: #fff;
    border: 1.5px solid #e2e8f0;
    border-radius: 16px;
    padding: 32px 28px 28px;
    text-align: center;
    box-shadow: 0 4px 24px rgba(0,0,0,0.08);
    transition: box-shadow 0.2s;
  }}
  .paywall-banner:hover .paywall-cta {{
    box-shadow: 0 8px 32px rgba(0,0,0,0.13);
  }}
  .paywall-lock {{
    font-size: 28px;
    margin-bottom: 10px;
  }}
  .paywall-title {{
    font-size: 18px;
    font-weight: 700;
    color: #1a202c;
    margin-bottom: 8px;
  }}
  .paywall-sub {{
    font-size: 13px;
    color: #718096;
    margin-bottom: 20px;
    max-width: 420px;
    margin-left: auto;
    margin-right: auto;
    line-height: 1.6;
  }}
  .paywall-btn {{
    background: linear-gradient(135deg, #5570b8 0%, #3d5296 100%);
    color: #fff;
    border: none;
    border-radius: 8px;
    padding: 12px 32px;
    font-size: 15px;
    font-weight: 600;
    cursor: pointer;
    transition: opacity 0.2s, transform 0.15s;
    letter-spacing: 0.3px;
  }}
  .paywall-btn:hover {{
    opacity: 0.88;
    transform: translateY(-1px);
  }}

  /* ── Unlock Modal ───────────────────────────────────── */
  .unlock-overlay {{
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.55);
    z-index: 9000;
    align-items: center;
    justify-content: center;
    backdrop-filter: blur(3px);
  }}
  .unlock-overlay.active {{
    display: flex;
  }}
  .unlock-modal {{
    background: #fff;
    border-radius: 20px;
    box-shadow: 0 20px 60px rgba(0,0,0,0.25);
    max-width: 560px;
    width: 92%;
    overflow: hidden;
    position: relative;
    animation: unlockSlideIn 0.3s cubic-bezier(.34,1.56,.64,1);
  }}
  @keyframes unlockSlideIn {{
    from {{ opacity:0; transform:translateY(24px) scale(0.97); }}
    to   {{ opacity:1; transform:translateY(0) scale(1); }}
  }}
  .unlock-modal-close {{
    position: absolute;
    top: 14px; right: 18px;
    font-size: 22px;
    color: #a0aec0;
    cursor: pointer;
    line-height: 1;
    z-index: 2;
    background: none; border: none;
    transition: color 0.15s;
  }}
  .unlock-modal-close:hover {{ color: #1a202c; }}
  .unlock-modal-body {{
    display: flex;
    align-items: stretch;
    min-height: 360px;
  }}
  .unlock-modal-img {{
    width: 185px;
    flex-shrink: 0;
    background: #0e1621;
    overflow: hidden;
    position: relative;
  }}
  .unlock-modal-img img {{
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: top center;
  }}
  .unlock-modal-content {{
    flex: 1;
    padding: 36px 30px 30px;
    display: flex;
    flex-direction: column;
    justify-content: center;
  }}
  .unlock-modal-badge {{
    display: inline-block;
    background: #eef1f8;
    color: #4d62a7;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1px;
    text-transform: uppercase;
    padding: 4px 10px;
    border-radius: 20px;
    margin-bottom: 14px;
  }}
  .unlock-modal-title {{
    font-size: 21px;
    font-weight: 800;
    color: #1a202c;
    line-height: 1.35;
    margin-bottom: 10px;
  }}
  .unlock-modal-desc {{
    font-size: 13px;
    color: #718096;
    line-height: 1.65;
    margin-bottom: 24px;
  }}
  .unlock-modal-cta {{
    display: block;
    width: 100%;
    background: linear-gradient(135deg, #5570b8 0%, #3d5296 100%);
    color: #fff;
    text-align: center;
    text-decoration: none;
    border-radius: 10px;
    padding: 13px 0;
    font-size: 15px;
    font-weight: 700;
    letter-spacing: 0.3px;
    transition: opacity 0.2s, transform 0.15s;
    border: none;
    cursor: pointer;
  }}
  .unlock-modal-cta:hover {{
    opacity: 0.88;
    transform: translateY(-1px);
    color: #fff;
    text-decoration: none;
  }}
  .unlock-modal-note {{
    font-size: 11px;
    color: #a0aec0;
    text-align: center;
    margin-top: 10px;
  }}
  @media (max-width: 520px) {{
    .unlock-modal-img {{ display: none; }}
    .unlock-modal-content {{ padding: 28px 22px 22px; }}
  }}
</style>
</head>
<body>
<div class="page">

  <!-- ── Header ─────────────────────────────────────────── -->
  <div class="report-header">
    <div class="header-top">
      <div>
        <div class="brand-logo">
          <img src="https://nerdoptimize.com/wp-content/uploads/2024/09/main-logo-negative-2048x967.png"
               alt="NerdOptimize">
        </div>
        <div class="report-title">AI Visibility Report</div>
        <div class="report-subtitle">
          Brand: <b>{brand}</b> &nbsp;|&nbsp; Market: <b>{market}</b>
          &nbsp;|&nbsp; Location: Thailand &nbsp;|&nbsp; {report_date}
        </div>
        <div class="report-subtitle" style="margin-top:6px;font-size:12px;opacity:.6;">
          Competitors: {competitors_joined}
        </div>
      </div>
      <div class="header-meta">
        Generated: {report_datetime}<br>
        {f'Company: {company}' if company else ''}
        <div class="powered-by">Powered by Ahrefs Brand Radar API</div>
      </div>
    </div>
  </div>

  <!-- ── Key Metrics ─────────────────────────────────────── -->
  <div class="metric-grid">
    <div class="metric-card highlight">
      <div class="metric-label">AI Share of Voice</div>
      <div class="metric-value">{sov_pct}%</div>
      <div class="metric-sub">Weighted avg. across platforms</div>
      <div class="metric-rank">#{rank} of {total_brd}</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Total AI Mentions</div>
      <div class="metric-value">{_fmt_num(all_platforms_total)}</div>
      <div class="metric-sub">All platforms combined</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Total Platforms</div>
      <div class="metric-value">{len(PLATFORM_ORDER)}</div>
      <div class="metric-sub">AI sources tracked</div>
    </div>
    <div class="metric-card">
      <div class="metric-label">Competitors Tracked</div>
      <div class="metric-value">{len(competitors_list)}</div>
      <div class="metric-sub">In this report</div>
    </div>
  </div>

  <!-- ── Platform Comparison Table ──────────────────────── -->
  <div class="section">
    <div class="section-title"><span class="dot"></span>AI Visibility by Platform \u2014 Competitive Comparison</div>
    <table class="data-table">
      <thead>
        <tr>
          <th>Brand</th>
          <th style="text-align:right">All Platforms</th>
          {platform_thead}
        </tr>
      </thead>
      <tbody>
        {platform_table_rows if platform_table_rows else _no_data_row}
      </tbody>
    </table>
  </div>

  <!-- ── Platform Tab Switcher ──────────────────────────── -->
  <div class="platform-tabs-bar">
    <span class="tabs-label">Platform View:</span>
    <div class="platform-tabs" id="platformTabs">
      <button class="ptab active" data-src="google_ai_overviews">AI Overviews</button>
      <button class="ptab" data-src="chatgpt">ChatGPT</button>
      <button class="ptab" data-src="gemini">Gemini</button>
    </div>
  </div>

  <!-- ── AI Visibility Health Checklist ────────────────── -->
  <div class="section">
    <div class="section-title">
      <span class="dot" style="background:#44a2a5"></span>
      AI Visibility Health Checklist
    </div>
    <div class="hc-legend">
      <div class="hc-legend-item"><div class="hc-legend-dot" style="background:#44a2a5"></div>PASS &mdash; ทำได้ดีแล้ว</div>
      <div class="hc-legend-item"><div class="hc-legend-dot" style="background:#f7991a"></div>PARTIAL &mdash; มีโอกาสพัฒนา</div>
      <div class="hc-legend-item"><div class="hc-legend-dot" style="background:#bf415c"></div>NEEDS WORK &mdash; ต้องปรับปรุงด่วน</div>
    </div>
    {health_checklist_html}
  </div>

  <!-- ── AI Share of Voice Breakdown ────────────────────── -->
  <div class="section">
    <div class="section-title"><span class="dot"></span>AI Share of Voice Breakdown</div>
    {sov_sidebar_html if sov_sidebar_html else '<p style="color:#a0aec0;font-size:13px">No SOV data available</p>'}
  </div>

  <!-- ── AI Mentions Trend ───────────────────────────────── -->
  <div class="section">
    <div class="section-title">
      <span class="dot"></span>
      <span id="trendTitle">AI Mentions Trend \u2014 AI Overviews (30 days)</span>
    </div>
    <div class="chart-wrap">
      <div id="historyChart"></div>
    </div>
  </div>

  <!-- ── Top Cited Domains ───────────────────────────────── -->
  <div class="section">
    <div class="section-title"><span class="dot"></span>Top Cited Domains (AI Sources)</div>
    {cited_panels_html}
  </div>

  <!-- ── Top Cited Pages ────────────────────────────────── -->
  <div class="section">
    <div class="section-title">
      <span class="dot" style="background:var(--teal)"></span>
      Top Cited Pages (AI Sources)
    </div>
    {cited_pages_panels_html}
  </div>

  <!-- ── Top AI Prompts ─────────────────────────────────── -->
  <div class="section">
    <div class="section-title">
      <span class="dot"></span>Top AI Prompts Mentioning Brands
      <span class="legend-chips">
        <span class="legend-chip you-chip">\U0001f3af You = {brand}</span>
        <span class="legend-chip comp-chip">\U0001f3c1 Competitor = {competitors_joined}</span>
      </span>
    </div>
    {resp_panels_html}
  </div>

  <!-- ── Unlock Modal ───────────────────────────────────── -->
  <div class="unlock-overlay" id="unlockOverlay" onclick="closeUnlockModal(event)">
    <div class="unlock-modal" role="dialog" aria-modal="true">
      <button class="unlock-modal-close" onclick="document.getElementById('unlockOverlay').classList.remove('active')">&times;</button>
      <div class="unlock-modal-body">
        <div class="unlock-modal-img">
          <img src="https://nerdoptimize.com/wp-content/uploads/2025/04/NERD_1-1-768x908.png"
               alt="NerdOptimize Expert">
        </div>
        <div class="unlock-modal-content">
          <div class="unlock-modal-badge">Full Report</div>
          <div class="unlock-modal-title">รับ Full Report<br>จาก NerdOptimize</div>
          <div class="unlock-modal-desc">
            ปลดล็อก AI Response ของคู่แข่งแบบเต็ม พร้อม Competitive Intelligence
            ครบทุก Platform — ให้ทีม Expert ของเราช่วยวิเคราะห์และวางกลยุทธ์ให้คุณ
          </div>
          <a href="https://nerdoptimize.com/contact-us/" target="_blank" rel="noopener"
             class="unlock-modal-cta">
            ติดต่อ Sales ตอนนี้ &rarr;
          </a>
          <div class="unlock-modal-note">ฟรี ไม่มีค่าใช้จ่ายในการปรึกษาเบื้องต้น</div>
        </div>
      </div>
    </div>
  </div>

  <!-- ── Footer ──────────────────────────────────────────── -->
  <div class="report-footer">
    <img src="https://nerdoptimize.com/wp-content/uploads/2024/09/main-logo-negative-2048x967.png"
         alt="NerdOptimize" style="height:16px;width:auto;vertical-align:middle;opacity:0.8;margin-right:8px;">
    Confidential \u2014 <a href="https://nerdoptimize.com">nerdoptimize.com</a> &nbsp;|&nbsp;
    Powered by Ahrefs Brand Radar API &nbsp;|&nbsp;
    \u00a9 {datetime.now().year} NerdOptimize. All rights reserved.
  </div>

</div>

<!-- ── marked.js for Markdown rendering ─────────────────── -->
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/9.1.6/marked.min.js"></script>

<!-- ── Response Detail Modal ─────────────────────────────── -->
<div class="modal-overlay" id="responseModal">
  <div class="modal-box">
    <div class="modal-header">
      <div class="modal-header-inner">
        <div class="modal-platform-badge" id="modalPlatform"></div>
        <div class="modal-type-row" id="modalTypeRow"></div>
        <div class="modal-question" id="modalQuestion"></div>
      </div>
      <button class="modal-close" id="modalClose" aria-label="Close">&#x2715;</button>
    </div>
    <div class="modal-body">
      <div class="modal-meta">
        <div class="modal-meta-item">Search Volume: <span class="modal-meta-val" id="modalVolume"></span></div>
      </div>
      <div class="modal-body-cols">
        <div class="modal-col-left">
          <div class="modal-response-label">AI Response</div>
          <div class="modal-response-text" id="modalResponse"></div>
        </div>
        <div class="modal-col-right">
          <div class="modal-sidebar-section">
            <div class="modal-response-label">Mentions</div>
            <div class="modal-mentions-wrap" id="modalMentionTags"></div>
          </div>
          <div class="modal-sidebar-section">
            <div class="modal-response-label">Citations</div>
            <div class="modal-citations-list" id="modalCitationsList"></div>
          </div>
        </div>
      </div>
      <div class="modal-hint">Click anywhere outside to close &nbsp;&middot;&nbsp; Press Esc to dismiss</div>
    </div>
  </div>
</div>

<!-- ── ApexCharts + Tabs + Modal JS ──────────────────────── -->
<script>
(function() {{
  /* ── Data ──────────────────────────────────────────────── */
  const historyData      = {history_json_str};
  const targetBrand      = {brand_js};
  const competitorBrands = {competitors_js};
  const allBrands        = [targetBrand, ...competitorBrands];
  const brandColorMap    = {brand_color_map_js};
  const platformLabels   = {{
    "google_ai_overviews": "AI Overviews",
    "chatgpt":             "ChatGPT",
    "gemini":              "Gemini"
  }};

  /* ── ApexCharts ─────────────────────────────────────────── */
  let chart    = null;
  const chartEl = document.getElementById('historyChart');

  function buildChartOptions(src) {{
    const d       = historyData[src] || {{labels:[], datasets:[]}};
    const labels  = d.labels  || [];
    const dsets   = d.datasets || [];
    const series  = dsets.map(ds => ({{ name: ds.brand, data: ds.values }}));
    const colors  = dsets.map(ds => ds.color);
    const nPts    = labels.length;
    const fillTypes  = dsets.map((_, i) => i === 0 ? 'gradient' : 'solid');
    const fillOpacity = dsets.map((_, i) => i === 0 ? 1 : 0);
    return {{
      chart: {{
        type: 'area', height: 320,
        fontFamily: "'Inter', sans-serif",
        toolbar: {{ show: false }},
        animations: {{ enabled: true, easing: 'easeinout', speed: 500,
          dynamicAnimation: {{ enabled: true, speed: 350 }} }},
        background: 'transparent',
        zoom: {{ enabled: false }},
        selection: {{ enabled: false }}
      }},
      series: series,
      colors: colors.length ? colors : ['#4d62a7','#bf415c','#44a2a5','#f7991a','#add099'],
      xaxis: {{
        categories: labels,
        labels: {{
          style: {{ fontSize:'10px', fontFamily:"'Inter',sans-serif", colors:'#718096' }},
          rotate: nPts > 20 ? -30 : 0, rotateAlways: false
        }},
        axisBorder: {{ show: false }},
        axisTicks: {{ show: false }},
        tooltip: {{ enabled: false }}
      }},
      yaxis: {{
        min: 0,
        labels: {{
          style: {{ fontSize:'10px', fontFamily:"'Inter',sans-serif", colors:'#718096' }},
          formatter: function(val) {{ return Number.isInteger(val) ? String(val) : ''; }}
        }}
      }},
      stroke: {{
        curve: 'smooth',
        width: dsets.map((_, i) => i === 0 ? 3 : 2)
      }},
      fill: {{
        type: fillTypes,
        opacity: fillOpacity,
        gradient: {{ shade:'light', type:'vertical',
          opacityFrom: 0.20, opacityTo: 0.01, stops: [0, 95, 100] }}
      }},
      markers: {{
        size: nPts > 20 ? 0 : 3,
        strokeWidth: 0,
        hover: {{ size: 5 }}
      }},
      legend: {{
        position: 'top',
        fontFamily: "'Inter',sans-serif", fontSize: '12px', fontWeight: 600,
        itemMargin: {{ horizontal: 12, vertical: 4 }},
        markers: {{ width: 10, height: 10, radius: 5 }}
      }},
      tooltip: {{
        shared: true, intersect: false,
        style: {{ fontFamily:"'Inter',sans-serif", fontSize:'12px' }},
        y: {{ formatter: function(val) {{ return val + ' mentions'; }} }}
      }},
      grid: {{
        borderColor: '#f0f4f8', strokeDashArray: 3,
        xaxis: {{ lines: {{ show: false }} }},
        yaxis: {{ lines: {{ show: true }} }},
        padding: {{ top: 0, right: 10, bottom: 0, left: 0 }}
      }},
      dataLabels: {{ enabled: false }},
      noData: {{
        text: 'No trend data available for this platform',
        style: {{ fontSize:'13px', fontFamily:"'Inter',sans-serif", color:'#a0aec0' }}
      }}
    }};
  }}

  /* ── Platform Tab Switching ─────────────────────────────── */
  function updateChart(src) {{
    const titleEl = document.getElementById('trendTitle');
    if (titleEl) titleEl.textContent =
      'AI Mentions Trend \u2014 ' + (platformLabels[src] || src) + ' (30 days)';
    if (!chart) return;
    try {{
      chart.updateOptions(buildChartOptions(src), true, true);
    }} catch (e) {{
      console.warn('[Chart] updateOptions failed:', e);
    }}
  }}

  function switchPlatform(src) {{
    document.querySelectorAll('.ptab').forEach(btn =>
      btn.classList.toggle('active', btn.dataset.src === src));
    document.querySelectorAll('.src-panel').forEach(panel =>
      panel.style.display = panel.dataset.src === src ? '' : 'none');
    document.querySelectorAll('.hc-panel').forEach(panel =>
      panel.style.display = panel.dataset.src === src ? '' : 'none');
    updateChart(src);
  }}
  document.querySelectorAll('.ptab').forEach(btn =>
    btn.addEventListener('click', () => switchPlatform(btn.dataset.src)));

  /* Init tab/panel state first (synchronous), then render chart.
     Calling switchPlatform() before render() completes would trigger
     updateOptions() mid-render and leave the chart blank. */
  document.querySelectorAll('.ptab').forEach(btn =>
    btn.classList.toggle('active', btn.dataset.src === 'google_ai_overviews'));
  document.querySelectorAll('.src-panel').forEach(panel =>
    panel.style.display = panel.dataset.src === 'google_ai_overviews' ? '' : 'none');
  document.querySelectorAll('.hc-panel').forEach(panel =>
    panel.style.display = panel.dataset.src === 'google_ai_overviews' ? '' : 'none');

  if (chartEl && typeof ApexCharts !== 'undefined') {{
    try {{
      chart = new ApexCharts(chartEl, buildChartOptions('google_ai_overviews'));
      chart.render().then(function() {{
        // Chart ready — tab clicks will now update correctly
      }}).catch(function(err) {{
        console.warn('[Chart] Render failed:', err);
        chartEl.innerHTML = '<p style="padding:40px;text-align:center;color:#a0aec0;font-size:13px;">No trend data available. Check API response.</p>';
      }});
    }} catch (e) {{
      console.warn('[Chart] ApexCharts init failed:', e);
      chartEl.innerHTML = '<p style="padding:40px;text-align:center;color:#a0aec0;font-size:13px;">Chart failed to load. Check console.</p>';
    }}
  }}

  /* ── Modal ──────────────────────────────────────────────── */
  const modal      = document.getElementById('responseModal');
  const modalClose = document.getElementById('modalClose');

  function escHtml(s) {{
    return String(s)
      .replace(/&/g,'&amp;').replace(/</g,'&lt;')
      .replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }}

  function highlightBrands(text, brands, cls) {{
    let r = text;
    brands.forEach(function(b) {{
      if (!b || b.trim().length < 2) return;
      const esc = b.replace(/[.*+?^${{}}()|[\\]\\\\]/g, '\\\\$&');
      const re  = new RegExp(esc, 'gi');
      r = r.replace(re, m => '<mark class="' + cls + '">' + m + '</mark>');
    }});
    return r;
  }}

  function openModal(row) {{
    const q     = row.dataset.question  || '';
    const resp  = row.dataset.response  || '';
    const type  = row.dataset.type      || '';
    const vol   = row.dataset.volume    || '';
    const src   = row.dataset.platform  || '';
    const links = row.dataset.links     || '[]';

    document.getElementById('modalPlatform').textContent =
      platformLabels[src] || src;

    document.getElementById('modalTypeRow').innerHTML =
      type === 'target'
        ? '<span class="type-badge you-badge">\U0001f3af You</span>'
        : '<span class="type-badge comp-badge">\U0001f3c1 Competitor</span>';

    document.getElementById('modalQuestion').textContent = q;
    document.getElementById('modalVolume').textContent   = vol || '—';

    // ── Left column: AI Response (rendered markdown) ─────
    let html;
    if (typeof marked !== 'undefined') {{
      marked.setOptions({{ gfm: true, breaks: true }});
      html = marked.parse(resp);
      html = html.replace(/<a\\s+href=/gi, '<a target="_blank" rel="noopener" href=');
    }} else {{
      html = escHtml(resp).replace(/\\n/g, '<br>');
    }}
    if (type === 'target') {{
      html = highlightBrands(html, [targetBrand], 'brand-mention-target');
    }} else {{
      html = highlightBrands(html, competitorBrands, 'brand-mention-comp');
    }}
    document.getElementById('modalResponse').innerHTML =
      html || '<span style="color:#a0aec0">No AI response text available for this prompt.</span>';

    // ── Right column: Mentions tags ───────────────────────
    const mentionsEl = document.getElementById('modalMentionTags');
    if (mentionsEl) {{
      let tagsHtml = '';
      allBrands.forEach(function(b) {{
        if (!b || b.trim().length < 2) return;
        const esc = b.replace(/[.*+?^${{}}()|[\\]\\\\]/g, '\\\\$&');
        const re  = new RegExp(esc, 'gi');
        if (re.test(resp)) {{
          const color = brandColorMap[b] || '#4d62a7';
          // Convert hex to rgba for bg
          let bg = color + '20';
          try {{
            const r = parseInt(color.slice(1,3),16), g = parseInt(color.slice(3,5),16),
                  bl = parseInt(color.slice(5,7),16);
            bg = 'rgba(' + r + ',' + g + ',' + bl + ',0.12)';
          }} catch(e) {{}}
          tagsHtml += '<span class="modal-mention-tag" style="background:' + bg +
            ';color:' + color + '">' + escHtml(b) + '</span>';
        }}
      }});
      mentionsEl.innerHTML = tagsHtml ||
        '<span style="color:#a0aec0;font-size:11px">No brand mentions detected</span>';
    }}

    // ── Right column: Citations list ──────────────────────
    const citationsEl = document.getElementById('modalCitationsList');
    if (citationsEl) {{
      let parsedLinks = [];
      try {{ parsedLinks = JSON.parse(links); }} catch(e) {{}}
      if (!Array.isArray(parsedLinks)) parsedLinks = [];
      // Deduplicate by domain
      const seen = new Set();
      const unique = [];
      parsedLinks.forEach(function(item) {{
        const url = (typeof item === 'string') ? item : (item && item.url) || '';
        if (!url) return;
        try {{
          const domain = new URL(url.startsWith('http') ? url : 'https://' + url).hostname
            .replace(/^www\\./, '');
          if (!seen.has(domain)) {{ seen.add(domain); unique.push({{ url, domain }}); }}
        }} catch(e) {{ /* skip invalid */ }}
      }});
      if (unique.length === 0) {{
        citationsEl.innerHTML = '<div class="modal-no-citations">' +
          (src === 'gemini' ? 'Citations not provided by Gemini' : '—') + '</div>';
      }} else {{
        let listHtml = '';
        unique.slice(0, 10).forEach(function(item) {{
          const faviconUrl = 'https://www.google.com/s2/favicons?domain=' +
            encodeURIComponent(item.domain) + '&sz=16';
          const safeUrl = escHtml(item.url.startsWith('http') ? item.url : 'https://' + item.url);
          listHtml += '<div class="modal-citation-item">' +
            '<img src="' + faviconUrl + '" width="14" height="14" ' +
            'style="border-radius:2px;flex-shrink:0" onerror="this.style.display=\\'none\\'">' +
            '<a href="' + safeUrl + '" target="_blank" rel="noopener">' +
            escHtml(item.domain) + '</a></div>';
        }});
        citationsEl.innerHTML = listHtml;
      }}
    }}

    modal.classList.add('active');
    document.body.style.overflow = 'hidden';
  }}

  function closeModal() {{
    modal.classList.remove('active');
    document.body.style.overflow = '';
  }}

  if (modalClose) modalClose.addEventListener('click', closeModal);
  if (modal) modal.addEventListener('click', e => {{ if (e.target === modal) closeModal(); }});
  document.addEventListener('keydown', e => {{ if (e.key === 'Escape') closeModal(); }});

  // Event delegation: handle clicks on .prompt-row (including View full span inside)
  document.body.addEventListener('click', function(e) {{
    const row = e.target.closest('.prompt-row');
    if (row) {{
      openModal(row);
    }}
  }});

}})();

/* ── Unlock Modal ──────────────────────────────────── */
function openUnlockModal() {{
  document.getElementById('unlockOverlay').classList.add('active');
  document.body.style.overflow = 'hidden';
}}
function closeUnlockModal(e) {{
  if (e.target === document.getElementById('unlockOverlay')) {{
    document.getElementById('unlockOverlay').classList.remove('active');
    document.body.style.overflow = '';
  }}
}}
document.addEventListener('keydown', function(e) {{
  if (e.key === 'Escape') {{
    document.getElementById('unlockOverlay').classList.remove('active');
    document.body.style.overflow = '';
  }}
}});

</script>
</body>
</html>"""

    return html

#!/usr/bin/env python3
"""
export_report.py — Export a generated report from the database to an HTML file.
Usage:
  python export_report.py               # list all completed reports
  python export_report.py <id_or_brand> # export latest report for brand, or by ID
"""

import sys
import os
import sqlite3
from datetime import datetime

DB_PATH = os.path.join(os.path.dirname(__file__), "martech_lead_app", "leads.db")
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "exported_reports")

def list_reports(conn):
    c = conn.cursor()
    c.execute("""
        SELECT id, brand, competitors, market, company, created_at, status,
               CASE WHEN report_html IS NOT NULL AND report_html != '' THEN 'YES' ELSE 'NO' END as has_report
        FROM leads ORDER BY created_at DESC LIMIT 20
    """)
    rows = c.fetchall()
    print(f"\n{'#':<3} {'Brand':<18} {'Market':<22} {'Date':<22} {'Status':<10} {'Report'}")
    print("-" * 90)
    for i, row in enumerate(rows, 1):
        uid, brand, comp, market, company, created, status, has = row
        date_str = created[:16].replace("T", " ")
        print(f"{i:<3} {brand:<18} {(market or '')[:20]:<22} {date_str:<22} {status:<10} {has}  [{uid[:8]}...]")
    return rows

def export(conn, query):
    c = conn.cursor()
    # Try as UUID prefix or brand name
    c.execute("""
        SELECT id, brand, market, company, created_at, report_html
        FROM leads
        WHERE (id LIKE ? OR LOWER(brand) LIKE LOWER(?)) AND status = 'complete' AND report_html IS NOT NULL
        ORDER BY created_at DESC LIMIT 1
    """, (query + "%", query + "%"))
    row = c.fetchone()
    if not row:
        print(f"No completed report found for: '{query}'")
        return
    uid, brand, market, company, created, html = row
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    date_tag = created[:10]
    brand_slug = brand.lower().replace(" ", "_")
    filename = f"{brand_slug}_{date_tag}_{uid[:8]}.html"
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nExported: {filepath}")
    print(f"Brand   : {brand}")
    print(f"Market  : {market}")
    print(f"Date    : {created[:16].replace('T', ' ')}")
    print(f"\nShare this file with your team — it opens in any browser, no install needed.")

def main():
    conn = sqlite3.connect(DB_PATH)
    if len(sys.argv) < 2:
        rows = list_reports(conn)
        print(f"\nUsage: python export_report.py <brand_name_or_id>")
        print(f"Example: python export_report.py KTC")
    else:
        export(conn, sys.argv[1])
    conn.close()

if __name__ == "__main__":
    main()

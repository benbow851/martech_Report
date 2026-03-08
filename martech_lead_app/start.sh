#!/bin/bash
# ============================================================
# start.sh — รัน NerdOptimize AI Visibility Lead App
# ============================================================

set -e

echo ""
echo "=================================================="
echo "  NerdOptimize — AI Visibility Lead App"
echo "  Martech Thailand 2026"
echo "=================================================="
echo ""

# Check Python
if ! command -v python3 &> /dev/null; then
  echo "❌ ไม่พบ Python3 กรุณาติดตั้ง Python 3.10+ ก่อน"
  exit 1
fi

# Install dependencies
echo "📦 Installing dependencies..."
pip install -r requirements.txt -q

echo ""
echo "✅ พร้อมแล้ว!"
echo ""
echo "⚠️  อย่าลืมตั้งค่า Gmail App Password ใน config.py ก่อนใช้งาน"
echo ""
echo "🌐 เปิดเบราว์เซอร์ไปที่: http://localhost:5001"
echo "🔧 Admin Dashboard:      http://localhost:5001/admin"
echo ""

python3 app.py

#!/usr/bin/env python3
"""คำนวณทุนทรัพย์ ดอกเบี้ยผิดนัดก่อนฟ้อง และจำนวนเงินเป็นตัวอักษร สำหรับคำฟ้องแพ่งเรียกเงินตามใบแจ้งหนี้

วิธีใช้:
  python3 calc_claim.py input.json            # พิมพ์ผลเป็นข้อความพร้อมใช้ในคำฟ้อง
  python3 calc_claim.py input.json --json     # พิมพ์ผลเป็น JSON
  python3 calc_claim.py --bahttext 764663.27  # แปลงจำนวนเงินเป็นตัวอักษรอย่างเดียว

รูปแบบ input.json (วันที่ใช้ พ.ศ. หรือ ค.ศ. ก็ได้ รูปแบบ YYYY-MM-DD):
{
  "filing_date": "2569-11-30",          # วันฟ้อง (ดอกเบี้ยก่อนฟ้องคิดถึงวันนี้ รวมวันนี้)
  "rate": 5,                            # อัตราดอกเบี้ยต่อปี (ค่าเริ่มต้น 5 = ม.224 ประกอบ ม.7)
  "items": [
    {"ref": "INSI26080020", "doc_date": "2569-08-07", "amount": 121968.90,
     "due_date": "2569-09-06"},          # ผิดนัดนับแต่วันถัดจาก due_date
    {"ref": "X", "amount": 1000, "default_from": "2569-10-01"}   # หรือระบุวันเริ่มผิดนัดเอง
  ]
}
amount = ต้นเงินที่ยังค้างของรายการนั้น (หักที่ชำระบางส่วนแล้ว)

หลักการคำนวณ (ตรงกับคำฟ้องที่ผ่านมา):
- ดอกเบี้ยรายรายการ = ต้นเงิน x อัตรา/100 x จำนวนวัน / 365 ปัดเศษ 2 ตำแหน่งต่อรายการ
- จำนวนวัน = นับแต่วันผิดนัด (วันถัดจากวันครบกำหนด) ถึงวันฟ้อง รวมทั้งสองวัน
- ทุนทรัพย์ = ต้นเงินรวม + ดอกเบี้ยก่อนฟ้องรวม
- ดอกเบี้ยหลังฟ้องคิดจาก "ต้นเงินรวม" เท่านั้น ไม่ใช่จากทุนทรัพย์ (ห้ามคิดดอกเบี้ยซ้อนดอกเบี้ย)
"""
import datetime as dt
import json
import sys
from decimal import Decimal, ROUND_HALF_UP

THAI_MONTHS = ["", "มกราคม", "กุมภาพันธ์", "มีนาคม", "เมษายน", "พฤษภาคม", "มิถุนายน",
               "กรกฎาคม", "สิงหาคม", "กันยายน", "ตุลาคม", "พฤศจิกายน", "ธันวาคม"]
DIGITS = ["", "หนึ่ง", "สอง", "สาม", "สี่", "ห้า", "หก", "เจ็ด", "แปด", "เก้า"]
PLACES = ["", "สิบ", "ร้อย", "พัน", "หมื่น", "แสน"]


def parse_date(s):
    y, m, d = (int(x) for x in s.split("-"))
    if y > 2400:
        y -= 543
    return dt.date(y, m, d)


def thai_date(d):
    return f"{d.day} {THAI_MONTHS[d.month]} {d.year + 543}"


def _read_under_million(n):
    s = str(n)
    out = []
    length = len(s)
    for i, ch in enumerate(s):
        digit = int(ch)
        place = length - i - 1
        if digit == 0:
            continue
        if place == 1 and digit == 1:
            out.append("สิบ")
        elif place == 1 and digit == 2:
            out.append("ยี่สิบ")
        elif place == 0 and digit == 1 and length > 1:
            out.append("เอ็ด")
        else:
            out.append(DIGITS[digit] + PLACES[place])
    return "".join(out)


def _read_int(n):
    if n == 0:
        return "ศูนย์"
    if n < 1_000_000:
        return _read_under_million(n)
    high, low = divmod(n, 1_000_000)
    return _read_int(high) + "ล้าน" + (_read_under_million(low) if low else "")


def bahttext(amount):
    q = Decimal(str(amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    baht = int(q)
    satang = int((q - baht) * 100)
    text = _read_int(baht) + "บาท"
    text += (_read_under_million(satang) + "สตางค์") if satang else "ถ้วน"
    return text


def money(x):
    return f"{Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP):,.2f}"


def calculate(data):
    filing = parse_date(data["filing_date"])
    rate = Decimal(str(data.get("rate", 5)))
    rows = []
    total_principal = Decimal("0")
    total_interest = Decimal("0")
    for it in data["items"]:
        principal = Decimal(str(it["amount"])).quantize(Decimal("0.01"))
        if "default_from" in it:
            start = parse_date(it["default_from"])
        else:
            start = parse_date(it["due_date"]) + dt.timedelta(days=1)
        days = (filing - start).days + 1
        if days < 0:
            days = 0
        interest = (principal * rate / 100 * days / Decimal(365)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        total_principal += principal
        total_interest += interest
        rows.append({
            "ref": it.get("ref", ""),
            "doc_date": thai_date(parse_date(it["doc_date"])) if it.get("doc_date") else "",
            "due_date": thai_date(parse_date(it["due_date"])) if it.get("due_date") else "",
            "default_from": thai_date(start),
            "principal": money(principal),
            "days": days,
            "interest": money(interest),
        })
    claim = total_principal + total_interest
    return {
        "filing_date": thai_date(filing),
        "rate": str(rate),
        "items": rows,
        "total_principal": money(total_principal),
        "total_principal_text": bahttext(total_principal),
        "total_interest": money(total_interest),
        "total_interest_text": bahttext(total_interest),
        "claim_amount": money(claim),
        "claim_amount_text": bahttext(claim),
        "claim_baht": f"{int(claim):,}",
        "claim_satang": f"{int((claim - int(claim)) * 100):02d}",
        "post_filing_interest_base": money(total_principal),
    }


def render(r):
    lines = [f"วันฟ้อง: {r['filing_date']} | อัตราดอกเบี้ย ร้อยละ {r['rate']} ต่อปี", ""]
    lines.append("| รายการ | ลงวันที่ | ครบกำหนด | ผิดนัดนับแต่ | ต้นเงิน (บาท) | จำนวนวัน | ดอกเบี้ย (บาท) |")
    lines.append("|---|---|---|---|---:|---:|---:|")
    for x in r["items"]:
        lines.append(f"| {x['ref']} | {x['doc_date']} | {x['due_date']} | {x['default_from']} | {x['principal']} | {x['days']} | {x['interest']} |")
    lines += [
        "",
        f"ต้นเงินรวม {r['total_principal']} บาท ({r['total_principal_text']})",
        f"ดอกเบี้ยก่อนฟ้องรวม {r['total_interest']} บาท ({r['total_interest_text']})",
        f"ทุนทรัพย์ {r['claim_amount']} บาท ({r['claim_amount_text']})",
        f"ช่องทุนทรัพย์ในแบบพิมพ์: {r['claim_baht']} บาท {r['claim_satang']} สตางค์",
        f"ดอกเบี้ยหลังฟ้องคิดจากต้นเงิน {r['post_filing_interest_base']} บาท (ไม่ใช่จากทุนทรัพย์)",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "--bahttext":
        print(bahttext(sys.argv[2].replace(",", "")))
        sys.exit(0)
    with open(sys.argv[1], encoding="utf-8") as f:
        result = calculate(json.load(f))
    print(json.dumps(result, ensure_ascii=False, indent=2) if "--json" in sys.argv else render(result))

#!/usr/bin/env python3
"""Deterministic synthetic dataset generator for Mycelium Next preview samples.

Generates 26 weeks of synthetic business CSVs + meta.json ending 2026-12-27
for three fictional businesses:
  - vendor (Nairobi street food cart, KES, d/m/yyyy)
  - repair (Dubai 12-person appliance repair shop, AED, dd-Mon-yy)
  - distributor (UK 200-person 4-branch distributor, GBP, YYYY-MM-DD)

Stdlib only. Re-running produces byte-identical files.
"""

from __future__ import annotations

import csv
import datetime as dt
import json
import random
from pathlib import Path

AS_OF = dt.date(2026, 12, 27)  # Sunday
NUM_WEEKS = 26
START_DATE = AS_OF - dt.timedelta(days=NUM_WEEKS * 7 - 1)  # 2026-06-29 (Monday)

MONTH_ABBR = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)

OUT_ROOT = Path(__file__).resolve().parent


def week_num(d: dt.date) -> int:
    """Return 1-based week number (1..26) within the 26-week window."""
    return ((d - START_DATE).days // 7) + 1


def fmt_dmy(d: dt.date) -> str:
    """Format date as d/m/yyyy without leading zeros."""
    return f"{d.day}/{d.month}/{d.year}"


def fmt_dmony(d: dt.date) -> str:
    """Format date as dd-Mon-yy using fixed English month abbreviations."""
    return f"{d.day:02d}-{MONTH_ABBR[d.month - 1]}-{d.year % 100:02d}"


def fmt_iso(d: dt.date) -> str:
    """Format date as YYYY-MM-DD."""
    return d.isoformat()


def fmt_amount(rng: random.Random, value: float, allow_commas: bool = True) -> str:
    """Format numeric amount with 2 decimals, occasionally using thousands commas."""
    rounded = round(value, 2)
    if allow_commas and rounded >= 1000.0 and rng.random() < 0.35:
        return f"{rounded:,.2f}"
    return f"{rounded:.2f}"


def weekly_counts(
    rng: random.Random,
    target_total: int,
    dec_boost: float = 1.45,
) -> list[int]:
    """Allocate ~target_total items across 26 weeks with noise and a December bump."""
    weights: list[float] = []
    for w in range(1, NUM_WEEKS + 1):
        w_start = START_DATE + dt.timedelta(days=(w - 1) * 7)
        noise = rng.uniform(0.82, 1.18)
        bump = dec_boost if w_start.month == 12 or (w_start + dt.timedelta(days=6)).month == 12 and w >= 23 else 1.0
        weights.append(noise * bump)
    total_w = sum(weights)
    counts = [max(1, round(target_total * w / total_w)) for w in weights]
    return counts


def random_day_in_week(rng: random.Random, week_idx_1: int, weekdays_only: bool = False) -> dt.date:
    """Pick a random date within 1-based week index, optionally Mon-Fri."""
    w_start = START_DATE + dt.timedelta(days=(week_idx_1 - 1) * 7)
    max_offset = 4 if weekdays_only else 6
    d = w_start + dt.timedelta(days=rng.randint(0, max_offset))
    return min(d, AS_OF)


def write_csv(path: Path, headers: list[str], rows: list[list[str]]) -> int:
    """Write CSV deterministically with LF line endings and minimal quoting."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
        writer.writerow(headers)
        writer.writerows(rows)
    return len(rows)


def write_json(path: Path, payload: dict) -> None:
    """Write formatted JSON deterministically."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. VENDOR (Nairobi street food cart)
# ---------------------------------------------------------------------------

def generate_vendor() -> dict:
    rng = random.Random(20260101)
    vdir = OUT_ROOT / "vendor"

    # --- supplies.csv (~150 rows, 3 suppliers) ---
    # Flour/maize supplier is late ~40% of the time by 1-3 days.
    suppliers = {
        "Savannah Maize & Flour": [
            ("Maize Flour (2kg bale)", 1850.0),
            ("Wheat Flour (2kg bale)", 2150.0),
            ("Dry Maize (10kg)", 980.0),
        ],
        "Ngara Farm Greens": [
            ("Sukuma Wiki (crate)", 650.0),
            ("Tomatoes (crate)", 1400.0),
            ("Red Onions (net)", 850.0),
            ("Coriander & Chilies", 320.0),
        ],
        "Kilimani Pantry Oils": [
            ("Cooking Oil (5L)", 1450.0),
            ("Spiced Chai Leaves (1kg)", 720.0),
            ("Sugar (5kg)", 880.0),
            ("Paper Wraps (pack)", 420.0),
        ],
    }

    sup_counts = weekly_counts(rng, 154, dec_boost=1.35)
    sup_rows: list[list[str]] = []
    sup_stats = {s: {"total": 0, "closed": 0, "late": 0} for s in suppliers}

    for w, n in enumerate(sup_counts, start=1):
        for _ in range(n):
            order_d = random_day_in_week(rng, w)
            r = rng.random()
            if r < 0.38:
                supplier = "Savannah Maize & Flour"
            elif r < 0.70:
                supplier = "Ngara Farm Greens"
            else:
                supplier = "Kilimani Pantry Oils"

            item, unit_cost = rng.choice(suppliers[supplier])
            qty = rng.randint(1, 5)
            cost = unit_cost * qty * rng.uniform(0.95, 1.06)
            lead = rng.randint(1, 2)
            promised_d = order_d + dt.timedelta(days=lead)

            if supplier == "Savannah Maize & Flour":
                is_late = rng.random() < 0.42
                delay = rng.randint(1, 3) if is_late else 0
            else:
                is_late = rng.random() < 0.06
                delay = 1 if is_late else 0

            came_d = promised_d + dt.timedelta(days=delay)
            sup_stats[supplier]["total"] += 1

            if came_d > AS_OF:
                came_str = "not yet" if rng.random() < 0.5 else ""
            else:
                came_str = fmt_dmy(came_d)
                sup_stats[supplier]["closed"] += 1
                if delay > 0:
                    sup_stats[supplier]["late"] += 1

            sup_rows.append([
                fmt_dmy(order_d),
                supplier,
                item,
                str(qty),
                fmt_amount(rng, cost),
                fmt_dmy(promised_d),
                came_str,
            ])

    # Ensure a few recent open rows with a mix of blank and "not yet"
    open_indices = [i for i, r in enumerate(sup_rows) if r[6] in ("", "not yet")]
    if len(open_indices) < 3:
        for idx in range(len(sup_rows) - 3, len(sup_rows)):
            if idx not in open_indices:
                open_indices.append(idx)
    for k, idx in enumerate(open_indices):
        sup_rows[idx][6] = "not yet" if k % 2 == 0 else ""

    # Messy cells for vendor (1 & 2 of 3: extra spaces in Supplier, "pending" in Came on)
    sup_rows[18][1] = f"  {sup_rows[18][1]}  "
    sup_rows[open_indices[-1]][6] = "pending"

    write_csv(
        vdir / "supplies.csv",
        ["Date ordered", "Supplier", "Item", "Qty", "Cost (KSh)", "Promised", "Came on"],
        sup_rows,
    )

    # --- tab.csv (~60 rows, 2 regulars often pay late, a few open past due with "-") ---
    customers = [
        "Juma Otieno",        # late regular 1
        "Beatrice Akinyi",    # late regular 2
        "Samuel Kariuki",
        "Grace Wambui",
        "Brian Mutua",
        "Faith Chebet",
        "Dennis Mwangi",
        "Mercy Naliaka",
        "Kevin Omondi",
        "Esther Njoki",
        "Peter Kiprop",
        "Lydia Muthoni",
    ]
    late_regulars = {"Juma Otieno", "Beatrice Akinyi"}
    tab_counts = weekly_counts(rng, 62, dec_boost=1.35)
    tab_rows: list[list[str]] = []
    tab_stats = {"regular_late": 0, "regular_total": 0, "other_late": 0, "other_total": 0, "open_past_due": 0}

    for w, n in enumerate(tab_counts, start=1):
        for _ in range(n):
            d = random_day_in_week(rng, w)
            if rng.random() < 0.30:
                cust = rng.choice(["Juma Otieno", "Beatrice Akinyi"])
            else:
                cust = rng.choice(customers[2:])

            amt = rng.choice([120, 150, 180, 220, 260, 340, 450, 620, 1150]) + rng.choice([0.0, 0.50])
            pay_by = d + dt.timedelta(days=rng.choice([3, 5, 7]))

            if cust in late_regulars:
                is_late = rng.random() < 0.72
                delay = rng.randint(4, 14) if is_late else rng.randint(-2, 0)
            else:
                is_late = rng.random() < 0.08
                delay = rng.randint(1, 3) if is_late else rng.randint(-1, 0)

            paid_d = pay_by + dt.timedelta(days=delay)
            if paid_d > AS_OF and pay_by < AS_OF:
                paid_str = "-"
                tab_stats["open_past_due"] += 1
            elif paid_d > AS_OF:
                paid_str = "-"
            else:
                paid_str = fmt_dmy(paid_d)
                if cust in late_regulars:
                    tab_stats["regular_total"] += 1
                    if paid_d > pay_by:
                        tab_stats["regular_late"] += 1
                else:
                    tab_stats["other_total"] += 1
                    if paid_d > pay_by:
                        tab_stats["other_late"] += 1

            tab_rows.append([
                cust,
                fmt_amount(rng, amt),
                fmt_dmy(d),
                fmt_dmy(pay_by),
                paid_str,
            ])

    # Ensure at least 3 open past due rows with Paid on = "-"
    if tab_stats["open_past_due"] < 3:
        forced_dates = [AS_OF - dt.timedelta(days=9), AS_OF - dt.timedelta(days=6), AS_OF - dt.timedelta(days=4)]
        for k, fd in enumerate(forced_dates):
            idx = len(tab_rows) - 3 + k
            tab_rows[idx][2] = fmt_dmy(fd - dt.timedelta(days=5))
            tab_rows[idx][3] = fmt_dmy(fd)
            tab_rows[idx][4] = "-"
            tab_stats["open_past_due"] += 1

    # Messy cell 3 of 3 for vendor: extra spaces in Customer
    tab_rows[11][0] = f"  {tab_rows[11][0]} "

    write_csv(
        vdir / "tab.csv",
        ["Customer", "Amount", "Date", "Pay by", "Paid on"],
        tab_rows,
    )

    # --- wallet.csv (~250 rows; PesaPoa agreed 1%, last 8 weeks 1.5% on > 1000) ---
    wal_counts = weekly_counts(rng, 256, dec_boost=1.40)
    wal_rows: list[list[str]] = []
    txn_seq = 1001
    overcharge_total = 0.0
    overcharge_count = 0

    for w, n in enumerate(wal_counts, start=1):
        for _ in range(n):
            d = random_day_in_week(rng, w)
            if rng.random() < 0.36:
                amt = round(rng.uniform(1050.0, 4800.0), 2)
            else:
                amt = round(rng.uniform(80.0, 960.0), 2)

            agreed_fee = round(amt * 0.01, 2)
            if w >= 19 and amt > 1000.0:
                charged_fee = round(amt * 0.015, 2)
                overcharge_total += round(charged_fee - agreed_fee, 2)
                overcharge_count += 1
            else:
                charged_fee = agreed_fee

            wal_rows.append([
                f"PP-{txn_seq}",
                fmt_dmy(d),
                fmt_amount(rng, amt),
                fmt_amount(rng, charged_fee, allow_commas=False),
            ])
            txn_seq += 1

    write_csv(
        vdir / "wallet.csv",
        ["Txn", "Date", "Amount", "Fee"],
        wal_rows,
    )

    meta = {
        "id": "vendor",
        "name": "Mama Zawadi's Chapati Cart",
        "blurb": "Street food cart in Nairobi selling chapati, mandazi, smokies, and spiced chai to daily commuters.",
        "size": "street vendor",
        "currency": "KES",
        "as_of": AS_OF.isoformat(),
        "date_style": "d/m/yyyy",
        "agreed_fees": {"PesaPoa": 1.0},
        "planted": [
            "supplies.csv: Flour and maize supplier 'Savannah Maize & Flour' delivers 1-3 days late ~40% of the time; other 2 suppliers rarely late.",
            "supplies.csv: A few recent open supply orders have blank or 'not yet' (plus one messy 'pending') in 'Came on'.",
            "tab.csv: Regulars 'Juma Otieno' and 'Beatrice Akinyi' frequently pay 4-14 days past 'Pay by'; several open past-due tabs have Paid on = '-'.",
            "wallet.csv: Mobile-money provider 'PesaPoa' agreed fee is 1.0%, but in the last 8 weeks (weeks 19-26, starting 2/11/2026) it silently charges 1.5% on transactions over 1000 KES.",
            "Messy cells: extra spaces around one Supplier in supplies.csv and one Customer in tab.csv, and one 'pending' status in supplies.csv.",
        ],
    }
    write_json(vdir / "meta.json", meta)

    return {
        "files": {
            "supplies.csv": len(sup_rows),
            "tab.csv": len(tab_rows),
            "wallet.csv": len(wal_rows),
        },
        "sup_stats": sup_stats,
        "tab_stats": tab_stats,
        "overcharge_total": round(overcharge_total, 2),
        "overcharge_count": overcharge_count,
    }


# ---------------------------------------------------------------------------
# 2. REPAIR (Dubai 12-person appliance repair shop)
# ---------------------------------------------------------------------------

def generate_repair() -> dict:
    rng = random.Random(20260202)
    rdir = OUT_ROOT / "repair"

    suppliers = {
        "Deira Cooling Components": [
            ("Inverter Compressor", 420.0),
            ("Condenser Fan Motor", 185.0),
            ("Evaporator Thermostat", 110.0),
            ("Refrigerant Valve Kit", 95.0),
        ],
        "Al Quoz Electronics Supply": [
            ("Main Control PCB", 340.0),
            ("Touch Display Module", 260.0),
            ("Thermal Fuse Pack", 55.0),
        ],
        "Gulf Spares Trading": [
            ("Washer Drum Bearing", 160.0),
            ("Drain Pump Assembly", 145.0),
            ("Door Interlock Switch", 75.0),
        ],
        "Emirates Motor & Coil": [
            ("Oven Heating Element", 190.0),
            ("Blower Motor Unit", 230.0),
            ("Drive Belt Set", 65.0),
        ],
    }

    # --- parts.csv (~300 rows, 4 suppliers; Deira Cooling Components late often, worse in Dec) ---
    part_counts = weekly_counts(rng, 304, dec_boost=1.45)
    part_rows: list[list[str]] = []
    part_records: list[dict] = []
    part_stats = {s: {"total": 0, "closed": 0, "late": 0, "dec_closed": 0, "dec_late": 0} for s in suppliers}
    po_seq = 3001

    for w, n in enumerate(part_counts, start=1):
        for _ in range(n):
            order_d = random_day_in_week(rng, w)
            r = rng.random()
            if r < 0.30:
                supplier = "Deira Cooling Components"
            elif r < 0.54:
                supplier = "Al Quoz Electronics Supply"
            elif r < 0.78:
                supplier = "Gulf Spares Trading"
            else:
                supplier = "Emirates Motor & Coil"

            part_name, base_cost = rng.choice(suppliers[supplier])
            cost = base_cost * rng.uniform(0.90, 1.15)
            expected_d = order_d + dt.timedelta(days=rng.randint(1, 3) if order_d.month == 12 else rng.randint(2, 4))
            is_dec = expected_d.month == 12

            if supplier == "Deira Cooling Components":
                late_prob = 0.76 if is_dec else 0.36
                is_late = rng.random() < late_prob
                delay = rng.randint(2, 5) if (is_late and is_dec) else (rng.randint(1, 3) if is_late else 0)
            else:
                is_late = rng.random() < 0.06
                delay = rng.randint(1, 2) if is_late else 0

            received_d = expected_d + dt.timedelta(days=delay)
            po_no = f"PO-{po_seq}"
            po_seq += 1

            part_stats[supplier]["total"] += 1
            if received_d > AS_OF:
                rec_str = "" if rng.random() < 0.7 else "pending"
                closed = False
            else:
                rec_str = fmt_dmony(received_d)
                closed = True
                part_stats[supplier]["closed"] += 1
                if delay > 0:
                    part_stats[supplier]["late"] += 1
                if is_dec:
                    part_stats[supplier]["dec_closed"] += 1
                    if delay > 0:
                        part_stats[supplier]["dec_late"] += 1

            part_rows.append([
                po_no,
                supplier,
                part_name,
                fmt_amount(rng, cost),
                fmt_dmony(expected_d),
                rec_str,
            ])
            part_records.append({
                "po": po_no,
                "expected": expected_d,
                "received": received_d if closed else None,
                "is_late": closed and delay > 0,
                "appliance_hint": part_name,
            })

    # Messy cell 1 of 3 for repair: extra spaces on Supplier
    part_rows[27][1] = f" {part_rows[27][1]} "

    write_csv(
        rdir / "parts.csv",
        ["PO No", "Supplier", "Part", "Cost AED", "Expected", "Received"],
        part_rows,
    )

    # --- jobs.csv (~450 rows; ~70% of late parts lead to a late job within 7 days) ---
    technicians = ["Tariq Hassan", "Rami Al-Saleh", "Bilal Qureshi", "Faisal Darwish", "Samer Nassar"]
    corp_customers = [
        "Palm Horizon Facility Mgmt",
        "Dune Tower Property Services",
        "Marina Gate Estates",
    ]
    res_customers = [
        "Nadia Al-Mansoor", "Khalid Haddad", "Laila Farooq", "Omar Al-Zaabi",
        "Samira Khoury", "Ziad Masri", "Huda Al-Hashimi", "Yusuf Dar",
        "Amira Suleiman", "Rashed Al-Nuaimi", "Salma Barakat", "Nabil Hamdan",
        "Farah Al-Suwaidi", "Karim Jabbour", "Dana Al-Maktoum", "Walid Saab",
    ]
    appliances = ["Split AC", "Front-Load Washer", "Built-in Oven", "Double-Door Fridge", "Dishwasher"]

    # Map closed POs to jobs (~280-300 jobs use a part)
    closed_parts = [p for p in part_records if p["received"] is not None]
    rng.shuffle(closed_parts)

    job_counts = weekly_counts(rng, 456, dec_boost=1.45)
    total_jobs_target = sum(job_counts)

    # Bucket closed parts by the week of their expected date so jobs occur in natural weeks
    parts_by_week: dict[int, list[dict]] = {w: [] for w in range(1, NUM_WEEKS + 1)}
    for p in closed_parts:
        w = max(1, min(NUM_WEEKS, week_num(p["expected"])))
        parts_by_week[w].append(p)

    job_rows: list[list[str]] = []
    job_records: list[dict] = []
    job_seq = 5001
    late_part_jobs = 0
    late_part_caused_late_job_within_7d = 0

    for w, n in enumerate(job_counts, start=1):
        week_parts = parts_by_week[w]
        part_slots = set(rng.sample(range(n), min(len(week_parts), n))) if week_parts else set()
        for idx in range(n):
            cust = rng.choice(corp_customers) if rng.random() < 0.28 else rng.choice(res_customers)
            tech = rng.choice(technicians)
            appliance = rng.choice(appliances)

            if idx in part_slots and week_parts:
                part = week_parts.pop()
                po_no = part["po"]
                expected_d = part["expected"]
                received_d = part["received"]
                promised_d = expected_d + dt.timedelta(days=2)

                if part["is_late"]:
                    late_part_jobs += 1
                    # ~70% of late parts lead to a late job within 7 days
                    if rng.random() < 0.70:
                        ret_d = max(promised_d, received_d) + dt.timedelta(days=1)
                        # Keep within 7 days of both Promised and Received when possible
                        if (ret_d - promised_d).days <= 7:
                            late_part_caused_late_job_within_7d += 1
                    else:
                        # Absorbed by expedited repair on the same day or buffer
                        ret_d = promised_d
                else:
                    ret_d = promised_d + (dt.timedelta(days=1) if rng.random() < 0.05 else dt.timedelta(days=rng.choice([-1, 0])))
            else:
                po_no = ""
                drop_d = random_day_in_week(rng, w)
                promised_d = drop_d + dt.timedelta(days=rng.randint(2, 4))
                if rng.random() < 0.06:
                    ret_d = promised_d + dt.timedelta(days=rng.randint(1, 2))
                else:
                    ret_d = promised_d + dt.timedelta(days=rng.choice([-1, 0]))

            inv_amt = rng.uniform(220.0, 1450.0) if po_no else rng.uniform(140.0, 580.0)
            if ret_d > AS_OF:
                ret_str = ""
                closed_job = False
            else:
                ret_str = fmt_dmony(ret_d)
                closed_job = True

            job_no = f"JOB-{job_seq}"
            job_seq += 1
            job_rows.append([
                job_no,
                cust,
                tech,
                appliance,
                fmt_dmony(promised_d),
                ret_str,
                fmt_amount(rng, inv_amt),
                po_no,
            ])
            job_records.append({
                "job_no": job_no,
                "cust": cust,
                "date": ret_d if closed_job else promised_d,
                "amt": inv_amt,
            })

    # Messy cells 2 & 3 of 3 for repair: extra spaces in Customer, blank Appliance
    job_rows[44][1] = f"  {job_rows[44][1]}  "
    job_rows[120][3] = ""

    write_csv(
        rdir / "jobs.csv",
        ["Job No", "Customer", "Technician", "Appliance", "Promised date", "Returned date", "Invoice AED", "Part PO"],
        job_rows,
    )

    # --- invoices.csv (~350 rows; corporate customers pay 20-45 days late) ---
    inv_counts = weekly_counts(rng, 354, dec_boost=1.45)
    inv_rows: list[list[str]] = []
    inv_seq = 7001
    corp_delays: list[int] = []
    res_delays: list[int] = []
    open_inv_count = 0

    for w, n in enumerate(inv_counts, start=1):
        for _ in range(n):
            inv_d = random_day_in_week(rng, w)
            is_corp = rng.random() < 0.28
            cust = rng.choice(corp_customers) if is_corp else rng.choice(res_customers)
            due_d = inv_d + dt.timedelta(days=14 if is_corp else 7)
            amt = rng.uniform(450.0, 2800.0) if is_corp else rng.uniform(160.0, 980.0)

            if is_corp:
                delay = rng.randint(20, 45)
            else:
                delay = rng.randint(1, 5) if rng.random() < 0.09 else rng.randint(-3, 0)

            paid_d = due_d + dt.timedelta(days=delay)
            if paid_d > AS_OF:
                paid_str = "unpaid" if rng.random() < 0.5 else ""
                open_inv_count += 1
            else:
                paid_str = fmt_dmony(paid_d)
                if is_corp:
                    corp_delays.append(delay)
                else:
                    res_delays.append(delay)

            inv_rows.append([
                f"INV-{inv_seq}",
                cust,
                fmt_amount(rng, amt),
                fmt_dmony(due_d),
                paid_str,
            ])
            inv_seq += 1

    write_csv(
        rdir / "invoices.csv",
        ["Invoice", "Customer", "Amount (AED)", "Due", "Paid"],
        inv_rows,
    )

    # --- card_fees.csv (~300 rows; TapGulf agreed 2.2%, every Friday charges 2.9%) ---
    card_counts = weekly_counts(rng, 306, dec_boost=1.45)
    card_rows: list[list[str]] = []
    ref_seq = 80001
    friday_overcharge = 0.0
    friday_count = 0

    for w, n in enumerate(card_counts, start=1):
        for _ in range(n):
            d = random_day_in_week(rng, w)
            sale = round(rng.uniform(150.0, 2400.0), 2)
            agreed = round(sale * 0.022, 2)
            if d.weekday() == 4:  # Friday
                charged = round(sale * 0.029, 2)
                friday_overcharge += round(charged - agreed, 2)
                friday_count += 1
            else:
                charged = agreed

            card_rows.append([
                fmt_dmony(d),
                f"TG-{ref_seq}",
                fmt_amount(rng, sale),
                fmt_amount(rng, charged, allow_commas=False),
            ])
            ref_seq += 1

    write_csv(
        rdir / "card_fees.csv",
        ["Date", "Ref", "Sale AED", "Charged"],
        card_rows,
    )

    meta = {
        "id": "repair",
        "name": "Al Mina Appliance Care",
        "blurb": "Twelve-person appliance repair shop in Dubai fixing fridges, washers, ovens, and AC units for homes and property managers.",
        "size": "12 people",
        "currency": "AED",
        "as_of": AS_OF.isoformat(),
        "date_style": "dd-Mon-yy",
        "agreed_fees": {"TapGulf": 2.2},
        "planted": [
            "parts.csv: 'Deira Cooling Components' delivers late ~38% of the time in Jun-Nov and worsens to ~72% late (2-5 days) in December; recent open POs have blank or 'pending' in Received.",
            "jobs.csv: ~70% of late parts in parts.csv (linked via 'Part PO') cause the repair job to be returned late within 7 days.",
            "invoices.csv: Three corporate building-management customers ('Palm Horizon Facility Mgmt', 'Dune Tower Property Services', 'Marina Gate Estates') pay 20-45 days past Due; recent open invoices are blank or 'unpaid'.",
            "card_fees.csv: Terminal 'TapGulf' agreed rate is 2.2%, but every Friday it charges 2.9%.",
            "Messy cells: extra spaces around one Supplier in parts.csv and one Customer in jobs.csv, plus one blank Appliance cell in jobs.csv.",
        ],
    }
    write_json(rdir / "meta.json", meta)

    return {
        "files": {
            "parts.csv": len(part_rows),
            "jobs.csv": len(job_rows),
            "invoices.csv": len(inv_rows),
            "card_fees.csv": len(card_rows),
        },
        "part_stats": part_stats,
        "late_part_jobs": late_part_jobs,
        "late_part_caused_late_job_within_7d": late_part_caused_late_job_within_7d,
        "avg_corp_delay": round(sum(corp_delays) / max(1, len(corp_delays)), 1),
        "avg_res_delay": round(sum(res_delays) / max(1, len(res_delays)), 1),
        "friday_overcharge": round(friday_overcharge, 2),
        "friday_count": friday_count,
    }


# ---------------------------------------------------------------------------
# 3. DISTRIBUTOR (200-person UK 4-branch food & household goods distributor)
# ---------------------------------------------------------------------------

def generate_distributor() -> dict:
    rng = random.Random(20260303)
    ddir = OUT_ROOT / "distributor"

    branches = ["Alderford", "Bramley", "Wychbury", "Thornmere"]
    suppliers = [
        "Cotswold Pantry Foods",
        "Trent Valley Paper & Foil",
        "Midland Brew & Bean",
        "Harbourside Provisions",
        "Pennine Dairy Co",
        "Fenside Cleaning Goods",
        "Wessex Grain & Pasta",
        "Clyde Bottling Works",
    ]
    late_suppliers = {"Harbourside Provisions", "Clyde Bottling Works"}

    skus = [
        ("TEA-B100", "Midland Brew & Bean", 240.0),
        ("COF-R500", "Midland Brew & Bean", 410.0),
        ("OAT-25KG", "Wessex Grain & Pasta", 195.0),
        ("PST-12PK", "Wessex Grain & Pasta", 160.0),
        ("FLR-16KG", "Wessex Grain & Pasta", 145.0),
        ("OIL-20LT", "Cotswold Pantry Foods", 310.0),
        ("JAM-24JR", "Cotswold Pantry Foods", 185.0),
        ("BIS-36PK", "Cotswold Pantry Foods", 220.0),
        ("TNR-24PK", "Harbourside Provisions", 275.0),
        ("TOM-24CN", "Harbourside Provisions", 155.0),
        ("SOUP-24C", "Harbourside Provisions", 170.0),
        ("MLK-UHT6", "Pennine Dairy Co", 210.0),
        ("BTR-40PK", "Pennine Dairy Co", 360.0),
        ("CHS-10KG", "Pennine Dairy Co", 430.0),
        ("TIS-48RL", "Trent Valley Paper & Foil", 280.0),
        ("FOIL-12R", "Trent Valley Paper & Foil", 190.0),
        ("BIN-20PK", "Trent Valley Paper & Foil", 205.0),
        ("BLE-12BT", "Fenside Cleaning Goods", 130.0),
        ("DSH-24BT", "Fenside Cleaning Goods", 175.0),
        ("LAU-10BX", "Fenside Cleaning Goods", 295.0),
        ("WTR-24PK", "Clyde Bottling Works", 120.0),
        ("JCE-12CT", "Clyde Bottling Works", 215.0),
        ("SDA-24CN", "Clyde Bottling Works", 165.0),
    ]

    # --- purchase_orders.csv (~1400 rows, 8 suppliers) ---
    po_counts = weekly_counts(rng, 1410, dec_boost=1.40)
    po_rows: list[list[str]] = []
    po_index: dict[tuple[str, str, int], list[dict]] = {}
    po_seq = 10001
    po_sup_stats = {s: {"closed": 0, "late": 0} for s in suppliers}

    for w, n in enumerate(po_counts, start=1):
        for _ in range(n):
            order_d = random_day_in_week(rng, w, weekdays_only=True)
            branch = rng.choice(branches)
            sku, supplier, unit_val = rng.choice(skus)
            line_val = unit_val * rng.randint(2, 10) * rng.uniform(0.92, 1.08)
            promised_d = order_d + dt.timedelta(days=rng.randint(3, 6))

            if supplier in late_suppliers:
                is_late = rng.random() < 0.28
                delay = rng.randint(2, 5) if is_late else 0
            else:
                is_late = rng.random() < 0.08
                delay = rng.randint(1, 3) if is_late else 0

            arrived_d = promised_d + dt.timedelta(days=delay)
            po_id = f"PO-{po_seq}"
            po_seq += 1

            if arrived_d > AS_OF:
                arr_str = ""
                closed = False
            else:
                arr_str = fmt_iso(arrived_d)
                closed = True
                po_sup_stats[supplier]["closed"] += 1
                if delay > 0:
                    po_sup_stats[supplier]["late"] += 1

            po_rows.append([
                po_id,
                branch,
                supplier,
                sku,
                fmt_amount(rng, line_val),
                fmt_iso(promised_d),
                arr_str,
            ])
            rec = {
                "po": po_id,
                "branch": branch,
                "sku": sku,
                "promised": promised_d,
                "arrived": arrived_d if closed else None,
                "is_late": closed and delay > 0,
            }
            po_index.setdefault((branch, sku, w), []).append(rec)

    # Messy cell 1 of 3 for distributor: "pending" in Arrived on a recent open PO
    for row in reversed(po_rows):
        if row[6] == "":
            row[6] = "pending"
            break

    write_csv(
        ddir / "purchase_orders.csv",
        ["PO", "Branch", "Supplier", "SKU", "Line value £", "Promised", "Arrived"],
        po_rows,
    )

    # --- 60 invented UK retailers ---
    prefixes = [
        "Cornerstone", "Maple", "Oakridge", "Highfield", "Meadowbrook",
        "Bridgeway", "Station", "Parkview", "Greenlane", "Millpond",
        "Clocktower", "Elmwood", "Hillcrest", "Riverside", "Lantern",
    ]
    suffixes = ["Grocers", "Mini-Mart", "Stores", "Pantry"]
    retailers = [f"{p} {s}" for p in prefixes for s in suffixes]  # 15 * 4 = 60
    chronically_late_retailers = set(retailers[:5])

    # Build lookup by (branch, sku) across nearby weeks for matching Inbound POs
    po_by_branch_sku: dict[tuple[str, str], list[dict]] = {}
    for (b, s, _), recs in po_index.items():
        for r in recs:
            if r["arrived"] is not None:
                po_by_branch_sku.setdefault((b, s), []).append(r)

    # --- deliveries.csv (~2200 rows; ~60% cascade from late Inbound PO; Wychbury much worse from week 20 on) ---
    del_counts = weekly_counts(rng, 2220, dec_boost=1.40)
    del_rows: list[list[str]] = []
    ord_seq = 40001
    del_records: list[dict] = []

    cascade_total = 0
    cascade_late = 0
    branch_del_stats: dict[str, dict[str, int]] = {
        b: {"w1_19_total": 0, "w1_19_late": 0, "w20_26_total": 0, "w20_26_late": 0}
        for b in branches
    }

    for w, n in enumerate(del_counts, start=1):
        for _ in range(n):
            branch = rng.choice(branches)
            retailer = rng.choice(retailers)
            sku, _, base_val = rng.choice(skus)
            order_d = random_day_in_week(rng, w, weekdays_only=True)
            promised_del = order_d + dt.timedelta(days=rng.randint(2, 4))

            # Try to link an Inbound PO for (branch, sku) whose promised date is near order_d
            candidates = po_by_branch_sku.get((branch, sku), [])
            near = [
                p for p in candidates
                if abs((p["promised"] - order_d).days) <= 14
            ]
            inbound = rng.choice(near) if (near and rng.random() < 0.78) else None

            if inbound is not None:
                inbound_po = inbound["po"]
                if inbound["is_late"]:
                    cascade_total += 1
                    is_late = rng.random() < 0.62
                    if is_late:
                        cascade_late += 1
                        delay = rng.randint(1, 4)
                    else:
                        delay = 0
                else:
                    # Wychbury deteriorates sharply from week 20 on
                    if branch == "Wychbury" and w >= 20:
                        is_late = rng.random() < 0.48
                        delay = rng.randint(2, 6) if is_late else 0
                    else:
                        is_late = rng.random() < 0.06
                        delay = rng.randint(1, 2) if is_late else 0
            else:
                inbound_po = ""
                if branch == "Wychbury" and w >= 20:
                    is_late = rng.random() < 0.48
                    delay = rng.randint(2, 6) if is_late else 0
                else:
                    is_late = rng.random() < 0.07
                    delay = rng.randint(1, 2) if is_late else 0

            delivered_d = promised_del + dt.timedelta(days=delay)
            val = base_val * rng.uniform(0.6, 3.2)

            if delivered_d > AS_OF:
                del_str = ""
                closed = False
            else:
                del_str = fmt_iso(delivered_d)
                closed = True
                if w < 20:
                    branch_del_stats[branch]["w1_19_total"] += 1
                    if delay > 0:
                        branch_del_stats[branch]["w1_19_late"] += 1
                else:
                    branch_del_stats[branch]["w20_26_total"] += 1
                    if delay > 0:
                        branch_del_stats[branch]["w20_26_late"] += 1

            ord_id = f"ORD-{ord_seq}"
            ord_seq += 1
            del_rows.append([
                ord_id,
                branch,
                retailer,
                sku,
                fmt_amount(rng, val),
                fmt_iso(promised_del),
                del_str,
                inbound_po,
            ])
            del_records.append({
                "branch": branch,
                "retailer": retailer,
                "date": order_d,
                "val": val,
            })

    # Messy cell 2 of 3 for distributor: extra spaces around Retailer
    del_rows[155][2] = f"  {del_rows[155][2]}  "

    write_csv(
        ddir / "deliveries.csv",
        ["Order ID", "Branch", "Retailer", "SKU", "Value (GBP)", "Promised delivery", "Delivered", "Inbound PO"],
        del_rows,
    )

    # --- receivables.csv (~1200 rows; 5 chronically late retailers; 2 exact duplicate rows; 1 Paid < Invoice date) ---
    rec_counts = weekly_counts(rng, 1198, dec_boost=1.40)
    rec_rows: list[list[str]] = []
    inv_seq = 90001
    chronic_stats = {"late_cnt": 0, "total_cnt": 0, "other_late": 0, "other_total": 0}

    for w, n in enumerate(rec_counts, start=1):
        for _ in range(n):
            inv_d = random_day_in_week(rng, w, weekdays_only=True)
            retailer = rng.choice(retailers[:12] if rng.random() < 0.25 else retailers)
            branch = rng.choice(branches)
            due_d = inv_d + dt.timedelta(days=30)
            amt = rng.uniform(380.0, 4200.0)

            if retailer in chronically_late_retailers:
                is_late = rng.random() < 0.82
                delay = rng.randint(15, 42) if is_late else rng.randint(-3, 0)
            else:
                is_late = rng.random() < 0.08
                delay = rng.randint(1, 5) if is_late else rng.randint(-4, 0)

            paid_d = due_d + dt.timedelta(days=delay)
            if paid_d > AS_OF:
                paid_str = ""
            else:
                paid_str = fmt_iso(paid_d)
                if retailer in chronically_late_retailers:
                    chronic_stats["total_cnt"] += 1
                    if delay > 0:
                        chronic_stats["late_cnt"] += 1
                else:
                    chronic_stats["other_total"] += 1
                    if delay > 0:
                        chronic_stats["other_late"] += 1

            rec_rows.append([
                f"INV-{inv_seq}",
                retailer,
                branch,
                fmt_amount(rng, amt),
                fmt_iso(inv_d),
                fmt_iso(due_d),
                paid_str,
            ])
            inv_seq += 1

    # Plant 1 row whose Paid date is before its Invoice date (for tidy pass)
    bad_idx = 312
    bad_inv_date = dt.date.fromisoformat(rec_rows[bad_idx][4])
    rec_rows[bad_idx][6] = fmt_iso(bad_inv_date - dt.timedelta(days=5))
    bad_date_inv = rec_rows[bad_idx][0]

    # Plant 2 exact duplicate rows (for tidy pass)
    dup1 = list(rec_rows[85])
    dup2 = list(rec_rows[540])
    rec_rows.insert(86, dup1)
    rec_rows.insert(542, dup2)

    write_csv(
        ddir / "receivables.csv",
        ["Invoice No", "Retailer", "Branch", "Amount", "Invoice date", "Due date", "Paid date"],
        rec_rows,
    )

    # --- carrier_fees.csv (~1500 rows; Northway Freight agreed 3.0% but charges 3.4% at Bramley) ---
    carriers = {
        "Northway Freight": 3.0,
        "Midland Parcel Link": 2.5,
        "Crownway Haulage": 2.8,
    }
    cf_counts = weekly_counts(rng, 1520, dec_boost=1.40)
    cf_rows: list[list[str]] = []
    ship_seq = 60001
    northway_bramley_overcharge = 0.0
    northway_bramley_count = 0

    for w, n in enumerate(cf_counts, start=1):
        for _ in range(n):
            branch = rng.choice(branches)
            r = rng.random()
            if r < 0.48:
                carrier = "Northway Freight"
            elif r < 0.76:
                carrier = "Midland Parcel Link"
            else:
                carrier = "Crownway Haulage"

            agreed_pct = carriers[carrier]
            goods_val = round(rng.uniform(450.0, 5200.0), 2)

            if carrier == "Northway Freight" and branch == "Bramley":
                actual_pct = 3.4
                agreed_fee = round(goods_val * (agreed_pct / 100.0), 2)
                charged_fee = round(goods_val * (actual_pct / 100.0), 2)
                northway_bramley_overcharge += round(charged_fee - agreed_fee, 2)
                northway_bramley_count += 1
            else:
                charged_fee = round(goods_val * (agreed_pct / 100.0), 2)

            cf_rows.append([
                f"SHP-{ship_seq}",
                branch,
                carrier,
                fmt_amount(rng, goods_val),
                f"{agreed_pct:.1f}",
                fmt_amount(rng, charged_fee, allow_commas=False),
            ])
            ship_seq += 1

    # Messy cell 3 of 3 for distributor: blank Agreed % on one non-Northway row
    for row in cf_rows:
        if row[2] == "Midland Parcel Link":
            row[4] = ""
            break

    write_csv(
        ddir / "carrier_fees.csv",
        ["Shipment", "Branch", "Carrier", "Goods value", "Agreed %", "Fee charged"],
        cf_rows,
    )

    meta = {
        "id": "distributor",
        "name": "Severn & Vale Wholesale",
        "blurb": "Regional UK food and household goods distributor with 200 staff across four branches supplying independent grocers and convenience stores.",
        "size": "200 people, 4 branches",
        "currency": "GBP",
        "as_of": AS_OF.isoformat(),
        "date_style": "YYYY-MM-DD",
        "agreed_fees": {
            "Northway Freight": 3.0,
            "Midland Parcel Link": 2.5,
            "Crownway Haulage": 2.8,
        },
        "planted": [
            "purchase_orders.csv: Suppliers 'Harbourside Provisions' and 'Clyde Bottling Works' deliver late ~28% of the time vs ~8% for the other 6 suppliers.",
            "deliveries.csv: When a linked Inbound PO is late, the downstream retailer delivery is late ~62% of the time.",
            "deliveries.csv: Branch 'Wychbury' degrades sharply from week 20 on (weeks 20-26: ~48% late deliveries even on on-time/stock orders vs ~7% earlier and at other branches).",
            "receivables.csv: Five chronically late retailers ('Cornerstone Grocers', 'Cornerstone Mini-Mart', 'Cornerstone Stores', 'Cornerstone Pantry', 'Maple Grocers') pay 15-42 days past Due date ~82% of the time.",
            f"receivables.csv (tidy pass): 2 exact duplicate rows ({dup1[0]} and {dup2[0]}) and 1 row ({bad_date_inv}) whose Paid date is 5 days before its Invoice date.",
            "carrier_fees.csv: Carrier 'Northway Freight' agreed rate is 3.0%, but silently charges 3.4% at branch 'Bramley'.",
            "Messy cells: one 'pending' in purchase_orders.csv Arrived, extra spaces around one Retailer in deliveries.csv, and one blank 'Agreed %' cell in carrier_fees.csv.",
        ],
    }
    write_json(ddir / "meta.json", meta)

    return {
        "files": {
            "purchase_orders.csv": len(po_rows),
            "deliveries.csv": len(del_rows),
            "receivables.csv": len(rec_rows),
            "carrier_fees.csv": len(cf_rows),
        },
        "po_sup_stats": po_sup_stats,
        "cascade_total": cascade_total,
        "cascade_late": cascade_late,
        "branch_del_stats": branch_del_stats,
        "chronic_stats": chronic_stats,
        "northway_bramley_overcharge": round(northway_bramley_overcharge, 2),
        "northway_bramley_count": northway_bramley_count,
        "dup_invoices": [dup1[0], dup2[0]],
        "bad_date_inv": bad_date_inv,
    }


def validate_csvs() -> tuple[dict[str, tuple[int, int]], int]:
    """Validate every generated CSV with csv.reader and gather row counts & byte sizes."""
    stats: dict[str, tuple[int, int]] = {}
    total_bytes = 0
    for biz in ("vendor", "repair", "distributor"):
        bdir = OUT_ROOT / biz
        for p in sorted(bdir.iterdir()):
            size = p.stat().st_size
            total_bytes += size
            rel = f"{biz}/{p.name}"
            if p.suffix == ".csv":
                with p.open("r", encoding="utf-8", newline="") as f:
                    rows = list(csv.reader(f))
                assert len(rows) > 1, f"{rel} has no data rows"
                ncols = len(rows[0])
                for i, r in enumerate(rows[1:], start=2):
                    assert len(r) == ncols, f"{rel}:{i} column count {len(r)} != {ncols}"
                stats[rel] = (len(rows) - 1, size)
            else:
                stats[rel] = (1, size)
    return stats, total_bytes


def build_readme(v: dict, r: dict, d: dict, file_stats: dict[str, tuple[int, int]], total_bytes: int) -> str:
    """Format summary and self-check into README.md."""
    lines = [
        "# Mycelium Next — Synthetic Preview Samples",
        "",
        f"Generated deterministically by `make_samples.py` (26 weeks: `{START_DATE.isoformat()}` to `{AS_OF.isoformat()}`).",
        f"Total size across all 3 folders: **{total_bytes:,} bytes** ({total_bytes / 1024:.1f} KB, limit 1.5 MB).",
        "",
        "## File Inventory",
        "",
        "| File | Data Rows | Size (bytes) |",
        "| --- | ---: | ---: |",
    ]
    for rel, (rows, size) in file_stats.items():
        row_label = str(rows) if rel.endswith(".csv") else "-"
        lines.append(f"| `{rel}` | {row_label} | {size:,} |")

    lines.extend([
        "",
        "## Self-Check Summary",
        "",
        "### 1. Vendor (`vendor/` — Mama Zawadi's Chapati Cart, KES, `d/m/yyyy`)",
        "- **Supplier lateness (`supplies.csv`)**:",
    ])
    for sup, st in v["sup_stats"].items():
        pct = 100.0 * st["late"] / max(1, st["closed"])
        lines.append(f"  - {sup}: {st['late']}/{st['closed']} closed orders late ({pct:.1f}%)")
    lines.extend([
        f"- **Tab regulars (`tab.csv`)**: late regulars paid late {v['tab_stats']['regular_late']}/{v['tab_stats']['regular_total']} ({100*v['tab_stats']['regular_late']/max(1,v['tab_stats']['regular_total']):.1f}%) vs others {v['tab_stats']['other_late']}/{v['tab_stats']['other_total']} ({100*v['tab_stats']['other_late']/max(1,v['tab_stats']['other_total']):.1f}%); open past due (`-`): {v['tab_stats']['open_past_due']}",
        f"- **Wallet overcharge (`wallet.csv`)**: PesaPoa charged 1.5% instead of 1.0% on {v['overcharge_count']} txns > 1000 KES in weeks 19-26 -> total overcharge **KES {v['overcharge_total']:,.2f}**",
        "",
        "### 2. Repair (`repair/` — Al Mina Appliance Care, AED, `dd-Mon-yy`)",
        "- **Supplier lateness (`parts.csv`)**:",
    ])
    for sup, st in r["part_stats"].items():
        pct = 100.0 * st["late"] / max(1, st["closed"])
        dec_pct = 100.0 * st["dec_late"] / max(1, st["dec_closed"])
        lines.append(f"  - {sup}: {st['late']}/{st['closed']} late ({pct:.1f}%), Dec: {st['dec_late']}/{st['dec_closed']} ({dec_pct:.1f}%)")
    lines.extend([
        f"- **Late part -> late job cascade (`jobs.csv`)**: {r['late_part_caused_late_job_within_7d']}/{r['late_part_jobs']} late-part jobs returned late within 7 days ({100*r['late_part_caused_late_job_within_7d']/max(1,r['late_part_jobs']):.1f}%)",
        f"- **Corporate invoices (`invoices.csv`)**: avg delay corporate **{r['avg_corp_delay']} days** vs residential **{r['avg_res_delay']} days**",
        f"- **Friday card fee overcharge (`card_fees.csv`)**: TapGulf charged 2.9% instead of 2.2% on {r['friday_count']} Friday txns -> total overcharge **AED {r['friday_overcharge']:,.2f}**",
        "",
        "### 3. Distributor (`distributor/` — Severn & Vale Wholesale, GBP, `YYYY-MM-DD`)",
        "- **Supplier lateness (`purchase_orders.csv`)**:",
    ])
    for sup, st in d["po_sup_stats"].items():
        pct = 100.0 * st["late"] / max(1, st["closed"])
        lines.append(f"  - {sup}: {st['late']}/{st['closed']} late ({pct:.1f}%)")
    lines.append(f"- **Inbound PO -> delivery cascade (`deliveries.csv`)**: {d['cascade_late']}/{d['cascade_total']} late-PO deliveries were late ({100*d['cascade_late']/max(1,d['cascade_total']):.1f}%)")
    lines.append("- **Branch delivery lateness (`deliveries.csv`, weeks 1-19 vs 20-26)**:")
    for b, st in d["branch_del_stats"].items():
        p1 = 100.0 * st["w1_19_late"] / max(1, st["w1_19_total"])
        p2 = 100.0 * st["w20_26_late"] / max(1, st["w20_26_total"])
        lines.append(f"  - {b}: w1-19 {st['w1_19_late']}/{st['w1_19_total']} ({p1:.1f}%), w20-26 {st['w20_26_late']}/{st['w20_26_total']} ({p2:.1f}%)")
    cs = d["chronic_stats"]
    lines.extend([
        f"- **Chronic late retailers (`receivables.csv`)**: {cs['late_cnt']}/{cs['total_cnt']} ({100*cs['late_cnt']/max(1,cs['total_cnt']):.1f}%) vs others {cs['other_late']}/{cs['other_total']} ({100*cs['other_late']/max(1,cs['other_total']):.1f}%)",
        f"- **Tidy anomalies (`receivables.csv`)**: 2 duplicate rows (`{d['dup_invoices'][0]}`, `{d['dup_invoices'][1]}`), 1 Paid < Invoice date (`{d['bad_date_inv']}`)",
        f"- **Carrier fee overcharge (`carrier_fees.csv`)**: Northway Freight charged 3.4% instead of 3.0% at Bramley on {d['northway_bramley_count']} shipments -> total overcharge **GBP {d['northway_bramley_overcharge']:,.2f}**",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    v = generate_vendor()
    r = generate_repair()
    d = generate_distributor()
    file_stats, total_bytes = validate_csvs()
    assert total_bytes < 1_500_000, f"Total size {total_bytes} exceeds 1.5 MB"

    readme_text = build_readme(v, r, d, file_stats, total_bytes)
    (OUT_ROOT / "README.md").write_text(readme_text, encoding="utf-8")
    print(readme_text)


if __name__ == "__main__":
    main()

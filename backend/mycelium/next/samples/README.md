# Mycelium Next — Synthetic Preview Samples

Generated deterministically by `make_samples.py` (26 weeks: `2026-06-29` to `2026-12-27`).
Total size across all 3 folders: **588,942 bytes** (575.1 KB, limit 1.5 MB).

## File Inventory

| File | Data Rows | Size (bytes) |
| --- | ---: | ---: |
| `vendor/meta.json` | - | 1,071 |
| `vendor/supplies.csv` | 153 | 12,487 |
| `vendor/tab.csv` | 63 | 3,253 |
| `vendor/wallet.csv` | 256 | 8,068 |
| `repair/card_fees.csv` | 307 | 10,199 |
| `repair/invoices.csv` | 355 | 18,824 |
| `repair/jobs.csv` | 459 | 39,949 |
| `repair/meta.json` | - | 1,128 |
| `repair/parts.csv` | 300 | 23,353 |
| `distributor/carrier_fees.csv` | 1522 | 85,660 |
| `distributor/deliveries.csv` | 2220 | 180,270 |
| `distributor/meta.json` | - | 1,567 |
| `distributor/purchase_orders.csv` | 1410 | 111,514 |
| `distributor/receivables.csv` | 1201 | 91,599 |

## Self-Check Summary

### 1. Vendor (`vendor/` — Mama Zawadi's Chapati Cart, KES, `d/m/yyyy`)
- **Supplier lateness (`supplies.csv`)**:
  - Savannah Maize & Flour: 19/51 closed orders late (37.3%)
  - Ngara Farm Greens: 5/49 closed orders late (10.2%)
  - Kilimani Pantry Oils: 3/51 closed orders late (5.9%)
- **Tab regulars (`tab.csv`)**: late regulars paid late 20/28 (71.4%) vs others 2/30 (6.7%); open past due (`-`): 4
- **Wallet overcharge (`wallet.csv`)**: PesaPoa charged 1.5% instead of 1.0% on 35 txns > 1000 KES in weeks 19-26 -> total overcharge **KES 552.58**

### 2. Repair (`repair/` — Al Mina Appliance Care, AED, `dd-Mon-yy`)
- **Supplier lateness (`parts.csv`)**:
  - Deira Cooling Components: 34/80 late (42.5%), Dec: 9/12 (75.0%)
  - Al Quoz Electronics Supply: 4/70 late (5.7%), Dec: 0/18 (0.0%)
  - Gulf Spares Trading: 4/90 late (4.4%), Dec: 1/17 (5.9%)
  - Emirates Motor & Coil: 2/55 late (3.6%), Dec: 0/12 (0.0%)
- **Late part -> late job cascade (`jobs.csv`)**: 36/44 late-part jobs returned late within 7 days (81.8%)
- **Corporate invoices (`invoices.csv`)**: avg delay corporate **32.0 days** vs residential **-1.1 days**
- **Friday card fee overcharge (`card_fees.csv`)**: TapGulf charged 2.9% instead of 2.2% on 45 Friday txns -> total overcharge **AED 378.89**

### 3. Distributor (`distributor/` — Severn & Vale Wholesale, GBP, `YYYY-MM-DD`)
- **Supplier lateness (`purchase_orders.csv`)**:
  - Cotswold Pantry Foods: 15/198 late (7.6%)
  - Trent Valley Paper & Foil: 8/178 late (4.5%)
  - Midland Brew & Bean: 5/89 late (5.6%)
  - Harbourside Provisions: 48/180 late (26.7%)
  - Pennine Dairy Co: 11/172 late (6.4%)
  - Fenside Cleaning Goods: 17/197 late (8.6%)
  - Wessex Grain & Pasta: 11/185 late (5.9%)
  - Clyde Bottling Works: 35/175 late (20.0%)
- **Inbound PO -> delivery cascade (`deliveries.csv`)**: 106/172 late-PO deliveries were late (61.6%)
- **Branch delivery lateness (`deliveries.csv`, weeks 1-19 vs 20-26)**:
  - Alderford: w1-19 29/385 (7.5%), w20-26 15/171 (8.8%)
  - Bramley: w1-19 46/412 (11.2%), w20-26 9/159 (5.7%)
  - Wychbury: w1-19 41/365 (11.2%), w20-26 68/142 (47.9%)
  - Thornmere: w1-19 41/378 (10.8%), w20-26 25/175 (14.3%)
- **Chronic late retailers (`receivables.csv`)**: 121/148 (81.8%) vs others 63/789 (8.0%)
- **Tidy anomalies (`receivables.csv`)**: 2 duplicate rows (`INV-90086`, `INV-90541`), 1 Paid < Invoice date (`INV-90313`)
- **Carrier fee overcharge (`carrier_fees.csv`)**: Northway Freight charged 3.4% instead of 3.0% at Bramley on 182 shipments -> total overcharge **GBP 1,972.80**

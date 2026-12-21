# Mycelium

An AI organism that joins a business as one cell, splits into specialists (axis 1) and delegates or
reclaims control per capability (axis 2), with one shared hivemind memory partitioned for data residency
(India / UAE). Decisions are tested in a World Engine fed real local signals and scored by an independent
Referee. Everything is visible in a "glass box" UI.

Demo company: **Dum & Co. Biryani** — a SYNTHETIC Hyderabad cloud-kitchen brand with one Dubai outlet,
driven by real local signals (mandi prices, weather, iftar times, festivals, cricket).

- Interfaces: [docs/interfaces-v0.md](docs/interfaces-v0.md) (code: `backend/mycelium/contracts/`)
- Third-party code and data: [CREDITS.md](CREDITS.md)

## Dev
```bash
python3 -m venv .venv && .venv/bin/pip install -e 'backend[dev]'
cd backend && ../.venv/bin/python -m pytest -q
```

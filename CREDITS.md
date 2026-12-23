# Credits

All Mycelium code in this repository was written from scratch starting 21 Dec 2026.
Open-source libraries and data sources we use are listed here.

## Libraries
| Library | Licence | Used for |
|---|---|---|
| [pydantic](https://github.com/pydantic/pydantic) | MIT | typed contracts / validation |
| [pytest](https://github.com/pytest-dev/pytest) | MIT | tests |
| [FastAPI](https://github.com/fastapi/fastapi) | MIT | glass-box HTTP API |
| [Uvicorn](https://github.com/encode/uvicorn) | BSD-3 | ASGI server |
| [HTTPX](https://github.com/encode/httpx) | BSD-3 | API tests |
| [Meko](https://github.com/yugabyte/meko) | Apache-2.0 | context/memory engine behind the hivemind (ContextCon); used as a service over REST, no code copied |

## Fonts
| Font | Licence | Used for |
|---|---|---|
| [Geist and Geist Mono](https://github.com/vercel/geist-font) | OFL-1.1 | glass box UI and numbers (`ui/src/brand/fonts/`) |
| [Instrument Serif](https://github.com/Instrument/instrument-serif) | OFL-1.1 | display type, 24px and up (`ui/src/brand/fonts/`) |

Licence texts sit next to the font files (`OFL-*.txt`).

## Data sources
(see also docs/research/data-sources.md)

Cached under `backend/data/drivers/`; refresh with `python -m mycelium.drivers.fetch`.

- **Weather**: [Open-Meteo](https://open-meteo.com/) (archive/historical-forecast + forecast APIs, no key), licensed CC BY 4.0. Hyderabad and Dubai daily max temperature and precipitation, fetched 2026-12-22.
- **Cricket fixtures**: India men's internationals, hand-curated from Wikipedia (CC BY-SA 4.0): "Sri Lankan cricket team in India in 2026-27" and "Zimbabwean cricket team in India in 2026-27", with BCCI as the originating schedule. Coverage 2026-12-13 to 2027-01-31 only; outside it the feed reports real=False.
- **Festivals and holidays**: hand-curated JSON; Telangana 2027 holiday list as published by secondary sources (InstaPDF, niyuk.ai), not checked against the official GAD notification; Makar Sankranti / Pongal dates from public panchang sources.
- **Ramadan 2027**: Hyderabad window 9 Feb to 9 Mar from India moon-sighting expectations (sources differ by a day; real moon sighting decides). Dubai window is an assumption (real=False).
- **Mandi prices**: [Agmarknet via data.gov.in](https://data.gov.in/) (Government Open Data License - India). Needs a key (`DATA_GOV_IN_KEY`, never committed). Without it, prices are labelled assumptions (real=False).

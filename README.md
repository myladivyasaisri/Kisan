# KisanRoute AI — Pan-India Post-Harvest Logistics & Net-Profit Optimization Agent

**Tagline:** *Your Harvest. Your Best Market. Your Better Profit.*

**KisanRoute AI** is a voice-first, bilingual (**తెలుగు & English**) post-harvest logistics platform that helps farmers across **all of India** decide where to sell their harvested crop for the highest **Net Estimated Profit** after transportation, handling, spoilage risk, and storage costs.

---

## Key Features

- **5-Step Farmer-First Guided Journey:**
  1. **Language & Location (Pan-India):** Choose Telugu or English (persisted in `localStorage`). Use explicit browser GPS (reverse geocoded) or search any Indian village, town, district, or PIN code via Nominatim + offline Pan-India gazetteer fallback.
  2. **Speak About Your Harvest:** Voice-first intake using Web Speech API (`te-IN` / `en-IN`) or manual text input.
  3. **Mandatory Repeat-Back & Confirm:** Displays and reads back what the AI understood (`speechSynthesis` with honest Telugu-voice availability check) and lets the farmer confirm or edit crop, quantity (`kg` / `quintals` / `tons`), harvest age, and storage preference before analysis runs.
  4. **Weather & Spoilage Check:** Shows a friendly 6-step progress sequence and crop-specific weather/spoilage risk advisory.
  5. **Best Market, Leaflet Map & Booking:** Highlights the highest net-profit market, shows an interactive **Leaflet + OpenStreetMap** map with **OSRM road route polylines**, lets farmers compare alternatives or enter known local prices, and generates a printable/downloadable **Digital Dispatch Pass** with a genuine **QR code** (`qrcode.react`) upon explicit confirmation.
- **Separate Judge / Technical View:** Displays the 6 AP & Pan-India demo scenarios, multi-step tool execution trace, structured JSON extraction, coordinates, progressive discovery radius (`25 → 50 → 100 → 250 km`), detailed cost formulas, and offline queue sync.
- **Data Transparency & Offline Fallback:** Clearly distinguishes `LIVE`, `CACHED`, `FARMER_PROVIDED`, `SIMULATED`, and `UNAVAILABLE` data; never invents live prices or books transport without farmer confirmation.

---

## Project Structure

```text
kisan/
├── backend/
│   ├── main.py                      # FastAPI app & Pan-India REST endpoints
│   ├── agent_tools.py               # Multi-step extraction, profit optimizer & Gemini tool calling
│   ├── config.py                    # Pydantic settings (.env)
│   ├── models.py                    # Pydantic schemas
│   ├── storage.py                   # MongoDB + automatic JSON/in-memory fallback
│   ├── mock_data.py                 # Crop profiles, vehicle tiers, demo scenarios
│   ├── data/
│   │   └── india_mandis.py          # Curated Pan-India APMC directory & gazetteer
│   ├── services/
│   │   ├── geocoding_service.py     # Nominatim forward/reverse geocoding + rate limiter + fallback
│   │   ├── location_service.py      # Origin coordinate normalization
│   │   ├── market_discovery_service.py # Progressive 25->50->100->250km crop-filtered discovery
│   │   ├── mandi_price_service.py   # AGMARKNET / data.gov.in adapter + farmer overrides
│   │   ├── weather_service.py       # OpenWeatherMap integration + fallback
│   │   ├── routing_service.py       # OSRM road distance, duration & GeoJSON polyline
│   │   └── notification_service.py  # Telegram Bot API + honest SMS preview
│   ├── tests/
│   │   └── test_kisanroute.py
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── App.jsx                  # 5-step Farmer View + Judge View switcher
│   │   ├── components/
│   │   │   ├── AgriSceneBanner.jsx  # Layered animated agricultural SVG landscape
│   │   │   ├── LeafletRouteMap.jsx  # Interactive Leaflet + OpenStreetMap + OSRM polylines
│   │   │   ├── DispatchPassCard.jsx # Printable ticket with genuine QRCodeSVG
│   │   │   ├── JudgeTechnicalView.jsx
│   │   │   ├── AgentTraceTimeline.jsx
│   │   │   ├── MandiComparisonCards.jsx
│   │   │   ├── MarketPricesTable.jsx
│   │   │   └── ProfitChart.jsx
│   │   ├── i18n/translations.js     # Complete English & Telugu UI dictionary
│   │   └── utils/offlineStore.js    # localStorage persistence & offline draft queue
│   ├── package.json
│   └── vite.config.js
└── README.md
```

---

## Quick Start (Runs Out-of-the-Box Without API Keys)

### 1. Backend Setup (FastAPI)

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --reload
```

Backend runs at `http://127.0.0.1:8000` (Swagger UI: `http://127.0.0.1:8000/docs`).

### 2. Frontend Setup (React + Vite)

Open a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at `http://localhost:5173` and proxies `/api/*` to `http://127.0.0.1:8000`.

### 3. Running Tests

```bash
cd backend
pytest -v
```

---

## Environment Configuration (`backend/.env`)

Copy `backend/.env.example` to `backend/.env`:

| Variable | Purpose | Works Without Key? |
|---|---|---|
| `GEMINI_API_KEY` / `GEMINI_MODEL` | Gemini structured extraction & tool calling (`gemini-2.5-flash`) | Yes — deterministic pipeline fallback |
| `MONGODB_URI` | Persist bookings to MongoDB | Yes — JSON + in-memory store fallback |
| `OPENWEATHER_API_KEY` | Live weather at any Indian coordinates | Yes — latitude-aware baseline estimate |
| `DATA_GOV_IN_API_KEY` | Live AGMARKNET mandi prices across India | Yes — curated baseline directory (labeled simulated) |
| `GEOCODING_PROVIDER` / `ROUTING_PROVIDER` | Nominatim + OSRM public endpoints (default) | Yes — offline gazetteer & straight-line estimate |
| `TELEGRAM_BOT_TOKEN` & `TELEGRAM_CHAT_ID` | Live Digital Dispatch Pass alerts to Telegram | Yes — simulated SMS/Pass preview |

---

## API Endpoints

- `GET /api/location/search?q=` — Forward geocode any Indian village, town, district, or PIN
- `GET /api/location/reverse?lat=&lon=` — Reverse geocode GPS coordinates
- `GET /api/location/nearby-markets?lat=&lon=&crop=&radius_km=` — Crop-filtered dynamic market discovery
- `GET /api/markets/prices?market_id=&crop=` — Market price lookup with freshness metadata
- `GET /api/weather?lat=&lon=` — Weather & rain probability at coordinates
- `POST /api/extract-harvest` — Pre-confirmation voice/text extraction for Repeat-Back screen
- `POST /api/analyze-route` — Full multi-step net-profit optimization across discovered markets
- `POST /api/book-dispatch` — Farmer-confirmed booking with duplicate prevention & QR payload
- `GET /api/bookings` & `GET /api/bookings/{booking_id}` — Booking history & lookup
- `POST /api/bookings/sync` — Synchronize offline queued drafts
- `GET /api/health` & `GET /api/presets` — Service readiness & demo scenarios

# DukaanMitra

**A voice-first multilingual business assistant for India's kirana stores.**

> “Let every Indian shopkeeper manage their business simply by speaking.”

DukaanMitra lets a shopkeeper record sales, udhaar (customer credit), repayments, stock and
expenses by talking in **Marathi, Hindi or English** — then verifies everything on a clean,
large-print dashboard. It is a working full-stack application, not a mockup: React frontend,
Python API, SQLite database, real inventory and ledger logic, and a deterministic command
parser that saves clear commands automatically and asks only when something is ambiguous.

This project extends the Round 1 DukaanMitra idea (a voice-first kirana assistant) into a
complete, runnable product for the **Small Business / Livelihoods** track, Maharashtra.

---

## Table of contents

- [Why it exists](#why-it-exists)
- [Feature tour](#feature-tour)
- [Quick start with Docker](#quick-start-with-docker)
- [Run locally without Docker](#run-locally-without-docker)
- [Demo data](#demo-data)
- [Using the voice assistant](#using-the-voice-assistant)
- [How the money math works](#how-the-money-math-works)
- [Architecture](#architecture)
- [Database schema](#database-schema)
- [API reference](#api-reference)
- [Testing](#testing)
- [Security and privacy](#security-and-privacy)
- [Project structure](#project-structure)
- [Known limitations](#known-limitations)
- [Demo video and pitch deck](#demo-video-and-pitch-deck)
- [License](#license)

---

## Why it exists

A kirana shop owner already knows the business. What they do not need is accounting software
with fifty fields, or a laptop login before every sale. They need three things:

1. Record what happened, in the language they think in.
2. See what is pending — stock, udhaar, today’s numbers.
3. Never lose money because a notebook page was missed.

DukaanMitra turns a spoken sentence into a **validated, persistent transaction**:

```
Speech → text → intent + entities → product/customer match → validation
       → one database transaction → spoken confirmation
```

Clear commands are saved immediately. Missing products, quantities or prices produce a short
clarifying question instead of a wrong entry, and every number on the dashboard comes from
real database rows.

---

## Feature tour

| Module | What works |
| --- | --- |
| **Dashboard** | Today’s sales, expenses, gross profit (exact / estimate / unavailable), outstanding udhaar, product count, stock value, low-stock list, sales-and-expense chart (7/14/30 days), recent transactions, date picker, demo-data badge, empty state for a new shop |
| **Voice assistant** | Browser speech recognition, Marathi/Hindi/English, live transcript, voice-activity indicator, interpreted entities (items, quantities, payments), automatic save with a visible “Saved automatically” result, spoken replies via browser TTS, manual text fallback, example phrases, command history |
| **Sales** | One bill with multiple products, quantity + editable price, automatic total, stock validation, customer selection, paid / partly paid / udhaar sales, cash / UPI / card / digital payment split, payment details on each sale, aggregate “total amount only” entry, history filtered by date and status, cancel with stock restore, permanent delete of cancelled sales |
| **Customers / Udhaar** | Add customer with optional phone, give credit, record repayment, balance calculated only from the ledger, full customer ledger, delete an entry, search, “only pending” filter, overdue totals |
| **Inventory** | Add/edit/delete products, purchase and selling price, unit (kg, g, litre, ml, packet, bottle, box, dozen, pcs, bag), low-stock threshold, stock purchases that record a new purchase price and selling price, stock add/reduce with reasons, costed stock movement history, low-stock alerts, inventory value at cost, product search and category filter |
| **Expenses** | Add expense with category, amount, date, description; monthly view; category totals and bars; delete; dashboard updates automatically |
| **Reports** | Daily, weekly (Monday–Sunday) and monthly reports; revenue, cash and digital money collected, credit sales, cost of goods sold, gross profit, operating expenses, estimated net operating result, credit given/repaid/outstanding, inventory value, transaction count, top products, expense breakdown, and a plain-language summary generated in Marathi, Hindi or English and readable aloud |
| **History** | One searchable record of sales, udhaar given, repayments, stock purchases, stock adjustments and expenses; filters for period, custom date range, customer, product, type, payment status and source; amounts and totals; transaction detail with payment split |
| **Settings** | Shop name, owner name, interface language, optional demo data (load/remove), full data reset with confirmation, data counts, voice-capability check, about |

The app is mobile-first: a sticky header, a bottom bar with a raised microphone button, and a
desktop sidebar.

---

## Quick start with Docker

Requirements: Docker Desktop (or Docker Engine + Compose v2). No API keys, no paid services.

```bash
git clone <your-repo-url> dukaanmitra
cd dukaanmitra
docker compose up --build
```

Then open:

| Service | URL |
| --- | --- |
| Application | https://dukaanmitra-brown.vercel.app/ |
| API health check | http://localhost:8000/api/health |
| Interactive API docs | http://localhost:8000/docs |

The SQLite database lives in the named volume `dukaanmitra-data`, so **stopping the containers
does not lose data**. `docker compose down` keeps the volume; `docker compose down -v` deletes it.

The frontend container waits for the API health check before starting. Stop everything with
`Ctrl+C` or `docker compose down`.

---

## Run locally without Docker

**Backend** — Python 3.12:

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The database and all tables are created automatically on first start at
`backend/data/dukaanmitra.db`.

**Frontend** — Node 20+ or Bun:

```bash
cd frontend
npm install                        # or: bun install
npm run dev                        # or: bun run dev
```

Open **http://127.0.0.1:5173**. Vite proxies `/api` to `http://127.0.0.1:8000`.

Health check: `curl http://127.0.0.1:8000/api/health`.

---

## Demo data

The Settings page (or the dashboard empty state) can load a **fictional** demo shop:
7 products, 3 customers, 8 sales, 4 expenses and 5 udhaar entries spread over the last week.
Every record is flagged `is_demo` and labelled “Demo data” in the interface.

- Load: **Settings → Load demo data**
- Remove: **Settings → Remove demo data** (only demo records are deleted)
- Wipe everything: **Settings → Reset all data** (asks for confirmation)

No real customer information is used. Demo phone numbers are intentionally absent.

API equivalents: `POST /api/settings/demo-data`, `DELETE /api/settings/demo-data`,
`POST /api/settings/reset`.

---

## Using the voice assistant

1. Open **Voice assistant**.
2. Choose मराठी / हिंदी / English.
3. Allow microphone access when the browser asks.
4. Tap the large mic and speak — or type in the fallback box.

The assistant shows what it understood and saves a clear command immediately — no confirmation
button for routine sales, expenses, stock or repayments. It asks a short question when a
product is unknown, a quantity or price is missing, or the command is ambiguous. Questions
(“How much sales today?”) are answered from the database and create nothing.

Destructive operations are never exposed through voice; deleting a record remains a manual,
confirmed action in the UI.

### Example commands

| Action | Marathi | Hindi | English |
| --- | --- | --- | --- |
| Sale | आज २५०० रुपयांची विक्री झाली | आज 2500 रुपये की बिक्री हुई | Record a sale of 2500 rupees |
| Expense | आज २०० रुपये दुकानाचा खर्च झाला | आज 200 रुपये का खर्च हुआ | Record an expense of 200 rupees |
| Credit given | रमेशने आज ५०० रुपये उधार घेतले | रमेश ने 500 रुपये उधार लिए | Ramesh took 500 rupees on credit |
| Repayment | रमेशने ३०० रुपये उधारीचे दिले | रमेश ने 300 रुपये उधार चुकाया | Ramesh paid 300 rupees towards his credit |
| Add stock | साखरेचे ५ किलो स्टॉकमध्ये जोडा | साखर 5 किलो स्टॉक में जोड़ो | Add 5 kg sugar to stock |
| Sales query | आजची विक्री किती? | आज की बिक्री कितनी है? | How much sales today? |
| Udhaar query | रमेशची उधारी किती बाकी आहे? | रमेश का उधार कितना बाकी है? | How much udhaar is pending? |
| Multi-item udhaar | प्रेमने तेल, बेकिंग सोडा, ३ किलो साखर आणि ४ पॅकेट दूध उधार घेतले | प्रेम ने तेल, बेकिंग सोडा, 3 किलो चीनी और 4 पैकेट दूध उधार लिया | Prem took oil, baking soda, 3 kg sugar and 4 packets of milk on udhaar |
| Priced stock | नवीन स्प्राइट स्टॉक आला. खरेदी १२५ रुपये, १५ बाटल्या, विक्री ३६० रुपये | नया स्प्राइट स्टॉक आया. खरीद 125 रुपये, 15 बोतलें, बिक्री 360 रुपये | New Sprite stock arrived. Purchase price 125 rupees, 15 bottles, selling price 360 rupees |
| Multiple expenses | भाडे ५०००, वीज १२००, पॅकिंग ३०० | किराया 5000, बिजली 1200, पैकिंग 300 | Rent 5000 rupees, electricity 1200 rupees, packaging 300 rupees |
| Weekly report | माझा साप्ताहिक अहवाल द्या | मेरी साप्ताहिक रिपोर्ट दो | Give me my weekly report |

The parser understands Devanagari digits (२५००), Arabic digits (2500), comma grouping (2,500),
and “हजार / हज़ार / thousand” multipliers. Expense categories are detected from words such as
वीज / बिजली / electricity, भाडे / किराया, वाहतूक / transport, पॅकिंग / packaging.

### Honest voice limitations

- Speech **recognition** uses the browser Web Speech API. It works in Chrome and Edge; Firefox
  does not implement it and Safari support varies. The app detects this and explains it instead
  of pretending.
- Browser speech recognition may send audio to the browser vendor’s speech service; the
  application itself never uploads audio anywhere.
- **Text-to-speech** uses the operating system’s installed voices. The “Speak replies” switch
  turns it off.
- Typing works everywhere. Every voice action is also available as a normal form.
- This is a **rule-based parser**, deliberately. It supports common kirana phrasings, asks a
  clarifying question when the amount, customer, product or quantity is missing, and never
  invents a transaction. It is isolated in `backend/app/voice/` so it can be upgraded to an LLM
  later without touching the API.

---

## How the money math works

Deliberate rules keep revenue, profit and credit honest:

- **Sale total** = Σ (quantity × unit price), or an explicit total for a quick “amount only”
  entry. Price defaults to the product’s selling price and can be edited per line.
- **Stock** is validated and decreased **in the same transaction** as the sale. If any line
  exceeds available stock, the API returns `400` and writes nothing.
- **Cancelling** a sale restores stock, marks the sale `cancelled`, and excludes it from all
  totals. The record is kept for audit; cancelled sales can then be deleted permanently.
- **Cost of goods sold** uses the purchase-price snapshot stored on each sale item.
- **Profit** has three explicit states:
  - `exact` — every sale has line items with a purchase cost;
  - `estimated` — some sales lack item costs (for example an “amount only” voice entry);
  - `unavailable` — no purchase cost is known, so no profit figure is shown.
  Net profit = gross profit − expenses, and is also withheld when gross profit is unavailable.
- **Udhaar balance** = Σ credit − Σ repayments. It is **never** stored or edited directly on
  the customer. A repayment larger than the outstanding balance is rejected. Credit sales create
  a linked ledger entry in the same transaction.
- **Money is stored and calculated in integer paise**, never floating point. Rupees appear only
  at the JSON boundary. Quantities are rounded to 3 decimals (so 0.5 kg works).
- **Revenue is not cash.** Reports show sales revenue, money collected on sales, credit sales,
  repayments, expenses, COGS and the estimated net operating result as separate lines.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│ Browser (React 19 + Vite + TypeScript + Tailwind CSS 4)      │
│  • pages: dashboard, voice, sales, customers, inventory,     │
│    expenses, reports, history, settings                      │
│  • Web Speech API (recognition) + speechSynthesis (replies)  │
│  • language context (mr / hi / en)                           │
└───────────────┬──────────────────────────────────────────────┘
                │ fetch("/api/...")         (Vite proxy in dev,
                ▼                            nginx proxy in Docker)
┌──────────────────────────────────────────────────────────────┐
│ FastAPI (Python 3.12, Pydantic validation)                   │
│  routers: dashboard · products · customers · sales ·         │
│           expenses · reports · history · voice · settings    │
│  services: ledger (writes) · reports (reads) · history       │
│  voice: normalizer → deterministic parser → validation       │
│         → auto-save → spoken result                          │
└───────────────┬──────────────────────────────────────────────┘
                │ SQLModel / SQLAlchemy
                ▼
┌──────────────────────────────────────────────────────────────┐
│ SQLite (WAL mode) — persistent file or Docker volume         │
└──────────────────────────────────────────────────────────────┘
```

Design decisions:

- **The server is the source of truth.** The browser sends a transcript; the server parses it,
  validates products, units, prices and payment state, and calculates every total. Clients
  cannot supply their own financial result.
- **Automatic save with a safety net.** Clear commands execute in one request. Ambiguous ones
  return a clarification and write nothing.
- **Duplicate protection.** The same transcript executed within 10 seconds returns a
  “just recorded” response instead of writing twice.
- **One transaction per write.** Sale + items + stock movements + stock levels either all
  commit or all roll back.
- **Money and quantities centralised** in `services/money.py` and `services/ledger.py`.

---

## Database schema

| Table | Purpose |
| --- | --- |
| `shop_profile` | Single local shop: name, owner, preferred language |
| `products` | Name, category, purchase/selling price, stock, unit, low-stock threshold, demo flag |
| `customers` | Name, optional phone, demo flag |
| `sales` | Date, subtotal, amount paid, credit amount, payment status/method, customer snapshot, item count, note, source (`manual`/`voice`/`demo`), status, demo flag |
| `sale_items` | Product snapshot, quantity, unit price, unit cost, line total |
| `sale_payments` | Split payments for a sale (cash, UPI, card, digital, other) |
| `credit_transactions` | Ledger of `credit` and `repayment` entries with date, method, source and linked sale |
| `expenses` | Category, amount, date, description, source, demo flag |
| `stock_movements` | Every stock change: purchase, adjustment, sale, sale cancellation, demo; includes unit/total cost and source |
| `voice_command_logs` | Transcript, language, intent, confidence, status, reply, auto-saved entity link |

Foreign keys are enforced (`PRAGMA foreign_keys=ON`), WAL is enabled, and an index supports
date filtering on sales, expenses and ledger entries.

---

## API reference

Base URL: `/api`. Interactive documentation is at `/docs`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/health` | Health + database status and counts |
| GET | `/dashboard?date=&chart_days=` | Dashboard payload |
| GET/POST | `/products` | List (search, category, low stock) / create |
| GET/PATCH/DELETE | `/products/{id}` | Read / update / delete |
| POST | `/products/{id}/stock` | Add or adjust stock with a movement record |
| GET | `/products/{id}/movements` | Stock history |
| GET/POST | `/customers` | List with balances / create |
| GET/PATCH/DELETE | `/customers/{id}` | Detail with ledger / update / delete |
| GET/POST | `/customers/{id}/entries` | Ledger entries / add credit or repayment |
| DELETE | `/customers/{id}/entries/{entry_id}` | Remove a ledger entry |
| GET/POST | `/sales` | List (date, range, status, customer, payment status) / record a paid, partial or credit sale |
| GET | `/sales/{id}` | Sale with items |
| POST | `/sales/{id}/cancel` | Cancel and restore stock |
| DELETE | `/sales/{id}` | Permanently delete a cancelled sale |
| GET/POST | `/expenses` | List / create |
| DELETE | `/expenses/{id}` | Delete |
| GET | `/expenses/summary?month=YYYY-MM` | Monthly totals by category and day |
| GET | `/reports/daily?date=&language=` | Daily report + narrative |
| GET | `/reports/weekly?date=&language=` | Weekly report (Monday–Sunday) + narrative |
| GET | `/reports/monthly?month=&language=` | Monthly report + narrative |
| GET | `/history` | Unified history with period/date, type, customer, product, payment and source filters |
| POST | `/voice/command` | Understand and automatically execute a clear command (`confirm` is accepted for compatibility and no longer gates writes) |
| GET | `/voice/examples?language=` | Example phrases |
| GET | `/voice/history` | Recent voice commands |
| GET/PATCH | `/settings` | Shop profile and data counts |
| POST/DELETE | `/settings/demo-data` | Load / remove demo data |
| POST | `/settings/reset` | Delete all business data |

Validation errors return `422`, business-rule violations `400` with a readable `detail`, and
missing records `404`.

---

## Testing

### Automated backend suite

```bash
cd backend
pytest
```

**36 tests pass**, covering:

- startup, health and automatic table creation, plus the legacy rupee→paise migration
- product CRUD, duplicate names, validation, low-stock flag, priced stock purchases and inventory value
- sale creation with multiple items, stock decrease, totals, payment split and cost of goods sold
- paid, partly paid and unpaid sales; credit ledger increases and repayments
- insufficient stock rejection with no side effects
- sale cancellation restoring stock, reversing credit and excluding revenue
- profit `exact` / `estimated` / `unavailable` behaviour
- over-repayment rejection, duplicate customer rejection and decimal-safe paise arithmetic
- expenses, category totals, daily/weekly/monthly report ranges and narratives in three languages
- all eight required voice scenarios: Srishti paid sale, Prem ₹5,000 udhaar, Prem multi-item
  udhaar, Sprite stock purchase, three expenses, weekly report, Prem repayment, unknown product
- trilingual sale, credit, repayment, stock, expense and query phrasing, ml→litre conversion
- unknown products/quantities asking for clarification and writing nothing
- duplicate protection and voice history logging
- unified history filters: period, custom dates, customer, product, type, payment status, source
- demo data load/remove, settings updates, full reset, SQLite file persistence

### Frontend checks

```bash
cd frontend
npm run typecheck     # TypeScript strict mode
npm run build         # production bundle
```

### Manual smoke checklist (matches the hackathon readiness list)

- [ ] `docker compose up --build`, open http://localhost:8080
- [ ] Load demo data from the dashboard empty state
- [ ] Record a sale with two products, a customer and “Udhaar”; check stock and the ledger
- [ ] Add a customer, give ₹1,000 credit, record a ₹400 repayment, check balance ₹600
- [ ] Add stock with new purchase/selling prices; check cost and the movement history
- [ ] Record several expenses; check the dashboard and report totals
- [ ] Open Reports → weekly and monthly tabs → listen to the summary
- [ ] Speak or type “Prem took oil, baking soda, 3 kilos of sugar and 4 packets of milk on
      udhaar”; check the saved bill appears as one transaction with all four items
- [ ] Open History and filter by voice, customer, product and payment status
- [ ] Restart the containers and confirm the data is still there

---

## Security and privacy

- **No secrets.** There are no API keys, passwords or paid services anywhere in the project.
- **Local-first.** Business data stays in the SQLite file (or Docker volume) on your machine.
  The app has no analytics, trackers or outbound calls except the browser’s own speech service.
- **Validation everywhere.** Pydantic models reject blank names, negative money, zero
  quantities and malformed dates; SQLModel uses bound parameters (no string-built SQL).
- **Rule-enforced writes.** Stock can never go negative through a sale or an adjustment;
  repayments cannot exceed the outstanding balance; ledger balances are derived, never edited.
- **Demo data is fictional** and clearly flagged and removable.
- **Single-shop by design.** There is no login. Run it on `localhost` or a trusted shop network;
  if you expose it publicly, put authentication in front of it first (see limitations).

---

## Project structure

```
dukaanmitra/
├── backend/
│   ├── app/
│   │   ├── main.py              FastAPI app, CORS, error handlers
│   │   ├── database.py          SQLite engine, WAL, auto-create tables
│   │   ├── models.py            SQLModel tables
│   │   ├── schemas.py           Pydantic request validation
│   │   ├── routers/             one module per feature
│   │   ├── services/            ledger, reports, dashboard, demo, money
│   │   └── voice/               normalizer, parser, replies, service
│   ├── tests/                   36 pytest API tests
│   ├── requirements.txt
│   ├── pytest.ini
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── pages/               Dashboard, VoiceAssistant, Sales, Customers,
│   │   │                        Inventory, Expenses, Reports, History, Settings
│   │   ├── components/          AppShell, design-system components
│   │   └── lib/                 api client, types, i18n, speech, formatting
│   ├── index.html
│   ├── vite.config.ts
│   ├── nginx.conf
│   └── Dockerfile
├── docs/
│   ├── DEMO_SCRIPT.md           3-minute recording plan
│   └── PITCH_DECK.md            slide-by-slide deck outline
├── docker-compose.yml
├── .env.example                 optional configuration (no secrets)
├── .gitignore
├── LICENSE                      MIT
└── README.md
```

---

## Known limitations

- **Deterministic parser, not an LLM.** It handles the phrasings in the table above plus common
  variants. Unusual sentences get a clarification instead of a wrong entry. This is a
  reliability choice, and the parser is isolated so it can be upgraded.
- **Voice understands relative dates** (today, yesterday, this week, this month, last week,
  last month). An arbitrary spoken calendar date is not yet extracted; use the manual forms for
  those.
- **One voice command is one bill.** A product can appear once per bill, so “2 kg rice and 1 kg
  rice” must be spoken as one quantity. Custom expense categories can be typed in the manual
  expense form; voice maps to the standard categories plus “Other”.
- **Profit is an estimate when purchase costs are incomplete.** The report labels the basis and
  never hides which accounting method produced the number.
- **One shop per database, no accounts.** Deliberate for a hackathon MVP; adding auth and
  per-shop scoping is the obvious next step before public deployment.
- **SQLite** fits a single shop. Multiple simultaneous billing counters would need PostgreSQL.
- **Speech support depends on the browser** (Chrome/Edge recommended). Voice is an accelerator,
  never a requirement.
- **Aggregate sales** (amount only, including quick voice entries) make profit an estimate until
  item-level costs exist. The UI says so instead of guessing.
- **No GST invoice printing, CSV export or backup UI** yet. The database file is easy to copy,
  and both are natural next features.
- **Currency is INR only**, with Indian digit grouping.
- Docker images are defined and health-checked, but the build environment used to create this
  project did not have Docker installed; run `docker compose up --build` to verify on your
  machine. The native setup and the entire test suite were executed and pass.

---

## Demo video and pitch deck

- [**DukaanMitra-demo.mp4**](DukaanMitra-demo.mp4) — the full 5-minute narrated walkthrough
  (1280×720): dashboard tour, a Marathi voice sale, an udhaar query, a repayment, command
  history and settings. Narration text: [docs/VIDEO_NARRATION.md](docs/VIDEO_NARRATION.md).
  Direct link for sharing: `https://github.com/Audumber-11/dukaanmitra/raw/main/DukaanMitra-demo.mp4`
- [docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md) — a shot-by-shot 3-minute recording plan with the
  exact phrases to speak and what should appear on screen.
- [docs/PITCH_DECK.md](docs/PITCH_DECK.md) — a 10-slide deck outline, visual direction and a
  2-minute speaking flow.

---

## License

MIT — see [LICENSE](LICENSE).

Built for the Small Business / Livelihoods track. DukaanMitra is an independent project and is
not affiliated with any government scheme or company.

# DukaanMitra — pitch deck outline

10 slides, 16:9. Aim for 2 minutes of speaking plus a live or recorded demo.

## Visual direction

- **Palette:** deep emerald `#0F6B4C`, dark green `#072E24`, warm saffron `#D97B21`,
  off-white `#F4F6F2`, ink `#0F231C`.
- **Type:** a clean sans (Inter / Segoe UI) with Devanagari support (Noto Sans Devanagari /
  Nirmala UI). Titles large, one idea per slide, no paragraphs.
- **Imagery:** a real kirana counter, a shopkeeper’s hands, a notebook and calculator. Avoid
  generic “AI robot” imagery. Use actual product screenshots, never fake dashboards.
- **Motif:** a sound wave turning into a ledger line — speaking becomes a record.

## Slide 1 — Title

**DukaanMitra**
*Let every Indian shopkeeper manage their business simply by speaking.*

- Small Business / Livelihoods track · Maharashtra
- Team name, college, contact
- One line: “A voice-first business assistant for kirana stores.”

Speaker note: “Kirana shops run India’s daily economy. We built the interface they already
know how to use: their voice.”

## Slide 2 — The problem

**Running a shop is easy. Recording it is not.**

- Sales, udhaar, repayments, stock and expenses live in notebooks and memory.
- Existing apps demand typing, forms and accounting terms.
- Missed udhaar is direct lost income; unknown stock means lost sales.
- Language is a barrier: most software assumes English.

Use one concrete vignette: “Ramesh takes ₹500 of groceries on credit. The shopkeeper is busy.
The notebook entry is forgotten. The money is gone.”

## Slide 3 — The insight

**The shopkeeper already speaks the data. Software should listen.**

- Voice is faster than typing for a busy counter.
- Marathi/Hindi are the working languages of the shop, not a “feature”.
- Trust needs validation, not friction: clear commands save immediately; ambiguous ones ask before writing.

## Slide 4 — The product (screenshots)

Three annotated screenshots:

1. Dashboard: sales, expenses, profit basis, outstanding udhaar, chart.
2. Voice assistant: transcript, interpreted items and payment, “Saved automatically” result, spoken reply.
3. Customer ledger: credit, repayment, computed balance.

Caption: “Every number comes from the database. Nothing is hardcoded.”

## Slide 5 — Live demo

**90 seconds, real data**

- Speak a multi-item sale in Marathi → saved automatically → dashboard updates.
- Give Ramesh ₹500 udhaar → outstanding balance recalculates.
- Add stock → low-stock alert disappears.
- Ask “आजची विक्री किती?” → spoken answer.

Fallback if voice is unavailable: type the same sentence; explain the browser dependency.

## Slide 6 — What is actually built

- React + TypeScript + Tailwind frontend, mobile-first, Marathi/Hindi/English.
- FastAPI + Pydantic + SQLite backend, real transactions and stock consistency.
- Deterministic multilingual command parser with validation, automatic saving and duplicate protection.
- Sales with line items and payment splits, udhaar ledger, inventory movements, expenses,
  daily/weekly/monthly reports, and a unified filtered history.
- Docker Compose with a persistent volume; no API keys; runs offline on a shop laptop.

## Slide 7 — Trust and correctness

- Ambiguous commands write nothing; clear commands save in one transaction.
- Stock cannot go negative; cancellation restores it in the same transaction.
- Balances are derived from the ledger, never edited by hand.
- Profit is labelled exact / estimated / unavailable — revenue is never presented as profit.
- Demo data is fictional and clearly labelled.

This slide answers the judge question: “Is this a toy or real software?”

## Slide 8 — Why this can scale

- Start: one shop, one language set, one laptop.
- Next: WhatsApp-style voice notes, GST invoices, UPI reconciliation, supplier reordering.
- Then: aggregated, anonymised demand signals for small retailers and FMCG distributors.
- Distribution path: kirana associations, POS hardware resellers, regional language networks.

Be explicit that the current build is single-shop and has no auth yet.

## Slide 9 — Roadmap

| Now | Next | Later |
| --- | --- | --- |
| Voice sales, udhaar, stock, expenses, reports, Docker | Optional LLM parser, CSV/PDF export, backup, low-stock reorder reminders | Multi-shop accounts, regional expansion, supplier marketplace, credit scoring with consent |

## Slide 10 — Ask / close

- What we need: pilot shops in Maharashtra for a 2-week trial.
- What we will measure: entries per day, time per entry, reduction in missed udhaar.
- Closing line: “DukaanMitra does not ask a shopkeeper to learn software. It learns how they
  already work.”

Include GitHub link, demo video link, and a QR code to the repository.

## Speaking flow (2 minutes)

- 0:00–0:20 Problem vignette.
- 0:20–0:35 Insight: voice + validation with no confirmation friction.
- 0:35–1:20 Demo (live or video).
- 1:20–1:40 What is built and why it is trustworthy.
- 1:40–2:00 Roadmap and ask.

## Judge Q&A prep

- **“Is the AI real?”** It is a deterministic rule-based parser, deliberately, for reliability
  and offline use. It asks for clarification and never invents a transaction. The parser is
  isolated so an LLM can be added later.
- **“What if there is no internet?”** Everything except the browser’s speech recognition works
  offline; typing is a full fallback.
- **“Why SQLite?”** A single shop, zero setup, one file to back up. PostgreSQL is the path for
  multi-counter stores.
- **“Where is the moat?”** Language-first UX, trust-by-validation, and a ledger model designed
  for how kirana credit actually works.
- **“Security?”** No secrets, local data, validated inputs, enforced business rules. Add auth
  before exposing it publicly.

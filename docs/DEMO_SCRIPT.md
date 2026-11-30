# DukaanMitra — 3-minute demo script

Goal: show a real, working product that solves a real shopkeeper problem — in under three
minutes, with no dead ends and no fake numbers.

## Before you record

1. Start the app: `docker compose up --build` → http://localhost:8080
   (or the local dev servers: API on `:8000`, UI on `:5173`).
2. Open the app in **Chrome or Edge** (needed for voice recognition).
3. **Test the microphone once** before recording, and allow permission. Also test
   text-to-speech volume.
4. Decide your data state:
   - **Best for a clean story:** Settings → Reset all data, then load demo data. The dashboard
     will have one week of fictional history.
   - **Best for showing “new shop” empty state:** reset all data and record your own sale live.
5. Set the interface to **मराठी** for the first half, then switch to English/Hindi on camera.
6. Close other tabs, hide notifications, use 1080p, and record only the browser window.

## Recording plan

| Time | On screen | Say / do |
| --- | --- | --- |
| 0:00–0:15 | Dashboard | “This is DukaanMitra. A kirana shop’s entire business — sales, udhaar, stock, expenses — managed by speaking.” |
| 0:15–0:35 | Dashboard, point at the four cards | “Every number here is from the database: today’s sales, expenses, profit with its basis, and total outstanding udhaar — not a mockup.” |
| 0:35–1:05 | Voice assistant | Switch to Marathi. Tap the mic. Say: **“आज २५०० रुपयांची विक्री झाली.”** Show the interpreted amount and the **“आपोआप जतन झाले”** badge. Let the spoken reply play. |
| 1:05–1:30 | Voice assistant | Say: **“रमेशने ५०० रुपये उधार घेतले.”** Point out that it saved automatically and show “outstanding balance is now …”. |
| 1:30–1:50 | Voice assistant | Say: **“रमेशने ३०० रुपये उधारीचे दिले.”** Show the saved badge. Then ask **“आजची विक्री किती?”** — it answers without writing anything. |
| 1:50–2:10 | Sales | Open **New sale**, add Rice and Sugar, show the stock line and automatic total, save. Open Inventory and show the reduced stock. |
| 2:10–2:25 | Expenses + Reports | Add an expense of ₹200 (Electricity). Open Reports → show the plain-language summary, tap **Listen**. Switch language to Hindi/English and show the same summary translated. |
| 2:25–2:40 | Inventory + Customers | Show the low-stock card, add 5 kg to Tea stock, then open a customer and show the ledger (credit, repayment, computed balance). |
| 2:40–3:00 | Settings + dashboard | Point at “Demo data” clearly labelled, mention one-command Docker start and that data persists in a volume. Close with: “No typing, no accounting jargon, no API keys — just the shopkeeper’s own language.” |

## Exact phrases (copy for the voice segment)

Marathi:

- `आज २५०० रुपयांची विक्री झाली`
- `रमेशने ५०० रुपये उधार घेतले`
- `रमेशने ३०० रुपये उधारीचे दिले`
- `साखरेचे ५ किलो स्टॉकमध्ये जोडा`
- `आजची विक्री किती?`
- `रमेशची उधारी किती बाकी आहे?`

Hindi:

- `आज 2500 रुपये की बिक्री हुई`
- `रमेश ने 500 रुपये उधार लिए`
- `रमेश ने 300 रुपये उधार चुकाया`

English:

- `Record a sale of 2500 rupees`
- `Ramesh took 500 rupees on credit`
- `Ramesh paid 300 rupees towards his credit`
- `Add 5 kg sugar to stock`
- `How much sales today?`

## Recording tips

- Show the “Saved automatically” moment and the interpreted items — that is the trust moment now.
- If speech recognition mishears you, **type the same sentence** in the fallback box and say
  “voice is an accelerator; typing always works.” Do not re-record a loop; honesty reads better.
- Show the demo-data label at least once so judges know the records are fictional.
- If Docker is not running on the recording machine, use the local dev servers and say
  “one command with Docker, or `uvicorn` + `vite` locally.”
- End on the dashboard, not on a settings screen.

## Backup plan (no microphone available)

Use the **Voice assistant → Or type it** box with the same sentences, and show the assistant’s
reply. Everything except the microphone capture is identical.

## After recording

- Keep the video under 3:00.
- Add captions for the Marathi/Hindi lines.
- Upload unlisted/private, then paste the link into the submission form and README.

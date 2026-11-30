# DukaanMitra — walkthrough video narration

Voice-over text for the recorded feature tour. Each section is recorded against a live screen,
so the numbers spoken here are the numbers on screen at that moment.

## 1. Intro and dashboard

Welcome to DukaanMitra, a voice-first business assistant built for India's kirana stores. The
shopkeeper speaks in Marathi, Hindi or English, and the app records the sale, the customer
credit, the stock and the expenses. This is the dashboard. Every number here is read from the
database: today's sales of 348 rupees from four bills, no expenses yet today, an estimated gross
profit of 156 rupees, total outstanding udhaar of 2,048 rupees from four customers, and
inventory worth 4,747 rupees. Below it are the seven-day sales and expense chart, the low-stock
alerts, and the most recent transactions. Nothing on this screen is a mockup.

## 2. Voice assistant — a sale in Marathi

This is the core of the product, the voice assistant. The shopkeeper speaks Marathi: Ramesh took
one kilo of rice and paid sixty two rupees cash. The server parses the sentence, matches the
product and the customer, calculates the total itself, and saves the sale immediately. On screen
you can see what it understood: one kilo of rice, customer Ramesh, sixty two rupees paid in cash.
The Marathi reply says the sale was saved automatically. There is no form to fill and no
confirmation button for a clear command.

## 3. Voice assistant — a question and a repayment

Questions are answered from the same data. How much udhaar is pending? The assistant answers:
2,048 rupees outstanding from four customers, and writes nothing, because a question is not a
transaction. Then the shopkeeper says: Ramesh paid one hundred rupees towards his udhaar. That
repayment is saved, and his balance drops from 300 to 200 rupees. Every command is logged in
recent commands with its transcript, its intent and whether it was saved, answered or needed
clarification.

## 4. Sales and customer ledgers

Everything the voice assistant can do is also available as a screen. Sales builds one bill with
several products: choose a customer, add items, and the total updates automatically. You can take
full payment, part payment, or place the remainder on udhaar, and the stock is reduced in the
same database transaction. Customers holds the udhaar ledger. Credit given and repayments are
listed, and the balance is always calculated from those entries, never typed in by hand.

## 5. Inventory and expenses

Inventory tracks each product with its purchase price, selling price, unit and stock. Adding
stock records a costed stock movement, so the profit that reports show later is real, and items
below their threshold are flagged automatically. Expenses records rent, electricity, packaging,
transport and other shop costs by category and date, and those amounts feed straight into the
profit calculation.

## 6. Reports and history

Reports turn the ledger into a daily, weekly or monthly summary: revenue, cash and digital money
collected, credit given, cost of goods sold, gross profit, expenses and an estimated net result.
Each line is labelled honestly, and the plain-language summary is written in Marathi, Hindi or
English and can be read aloud. History puts every transaction in one searchable list, including
sales, udhaar, repayments, stock purchases and expenses, with filters for date, customer,
product, type and payment status.

## 7. Settings and closing

Settings holds the shop name, the interface language, the demo data controls and a guarded full
reset. The application uses no API keys and no paid services: the database is a single SQLite
file, and Docker starts the whole stack with one command. DukaanMitra does not ask a shopkeeper
to learn accounting software. It learns how they already work. Thank you for watching.

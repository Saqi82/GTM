<div align="center">

# GTM — Goods Transport Management

**Smart Adda, Tezz Bilty, Saaf Hisab**

An offline bilty and accounts app for traditional goods-transport *adda* offices, built with Python and Flet.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Flet](https://img.shields.io/badge/Flet-1.1.4-02569B)
![SQLite](https://img.shields.io/badge/SQLite-offline-003B57?logo=sqlite&logoColor=white)
![Material Design 3](https://img.shields.io/badge/Material%20Design-3-1B6B3A)
![Platform](https://img.shields.io/badge/Platform-Android%20%7C%20Desktop%20%7C%20Web-informational)

</div>

---

## About

In a traditional adda, every truck booking is written by hand in a register: bilty (consignment note) number, date, vehicle, goods, route, weight, broker, freight (*kiraya*), advance and commission. Totals are worked out by hand, old entries are hard to find, and a lost register means lost records.

**GTM replaces that register with a fast, offline mobile app.** It records every bilty, calculates what the vehicle owner and the party are owed, tracks payments, and shows how much commission the adda has earned. The interface is available in **Urdu (right-to-left) and English** and follows **Material Design 3** with a light theme and card layout.

It is designed for a *munshi* or owner handling roughly 3–5 bilties a day on a single Android phone, so it needs no internet, no server and no printer.

## Screenshots

<table>
  <tr>
    <td align="center"><img src="docs/screenshots/01-pin-setup.jpg" width="190"><br><sub>PIN lock</sub></td>
    <td align="center"><img src="docs/screenshots/02-new-bilty-urdu.jpg" width="190"><br><sub>New bilty (Urdu)</sub></td>
    <td align="center"><img src="docs/screenshots/03-new-bilty-english.jpg" width="190"><br><sub>New bilty (English)</sub></td>
    <td align="center"><img src="docs/screenshots/04-save-confirmation.jpg" width="190"><br><sub>Confirm before saving</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/05-records-search-filter.jpg" width="190"><br><sub>Search and filter</sub></td>
    <td align="center"><img src="docs/screenshots/06-accounts-ledger.jpg" width="190"><br><sub>Accounts and ledger</sub></td>
    <td align="center"><img src="docs/screenshots/07-daily-report.jpg" width="190"><br><sub>Daily summary</sub></td>
    <td align="center"><img src="docs/screenshots/09-monthly-report.jpg" width="190"><br><sub>Monthly report</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/screenshots/10-monthly-breakdown.jpg" width="190"><br><sub>By broker / route / vehicle</sub></td>
    <td align="center"><img src="docs/screenshots/08-daily-report-urdu.jpg" width="190"><br><sub>Urdu report</sub></td>
    <td align="center"><img src="docs/screenshots/11-settings-backup.jpg" width="190"><br><sub>Backup and settings</sub></td>
    <td align="center"><img src="docs/screenshots/13-backup-reminder.jpg" width="190"><br><sub>Backup reminder</sub></td>
  </tr>
</table>

> The screenshots show a fresh install with no data yet.

## Features

- **Fast bilty entry** — one screen for bilty number, date, vehicle, goods, weight (tons), route, broker, freight, advance and commission. Amounts update live while typing.
- **Less typing** — automatic bilty numbers, suggestion chips for vehicles, goods and cities, and **Copy previous entry** to replace the ditto marks of the paper register.
- **Safe input** — duplicate bilty number warning (offers the next free number), strict number and date validation, and a confirmation step before saving.
- **Edit and delete with history** — every create, update and delete is stored in an audit log with old and new values. Deleted bilties are soft-deleted.
- **Search and filter** — by bilty number, vehicle, goods, city or broker (English and Urdu), with date, broker, status and vehicle filters. Results are paged.
- **Payments** — record money paid to the vehicle owner and money received from the party against each bilty, with a clear status (Clear / vehicle balance pending / party balance pending). Overpayment gives a warning instead of blocking.
- **Accounts and ledgers** — receivables (with ageing and red flags for old dues), broker ledger and vehicle payables.
- **Reports** — daily summary, monthly totals, annual commission chart, and breakdowns by broker, route and vehicle. Export to CSV.
- **Backup and restore** — consistent SQLite backups, share or save the file, validated restore with an automatic safety copy, and a reminder when no backup was taken for a few days.
- **PIN lock** — 4-digit PIN stored only as a salted PBKDF2 hash.
- **Offline first** — all data lives in a local SQLite file.
- **Urdu and English UI** with bundled Noto fonts for correct Urdu rendering on every device.

## How the money works

All amounts are stored as **whole rupees (integers)**, never floats. Balances and status are **calculated, never stored**, so they cannot drift out of sync.

| Quantity | Formula |
|---|---|
| Amount for the vehicle | `freight − commission` |
| Party balance | `freight − advance − received from party` |
| Vehicle balance | `(freight − commission) − paid to vehicle` |
| Cash held by the adda | `advance + received from party − paid to vehicle` |
| Adda earning | `sum of commission` |

The **advance stays with the adda** and the **commission is deducted from the freight**.

Example: freight 61,000, commission 3,000, advance 51,000 → the vehicle gets **58,000** and the party still owes **10,000**.

## Tech stack

| | |
|---|---|
| Language | Python 3.10+ (developed on 3.12) |
| UI | [Flet](https://flet.dev) 1.1.4, Material Design 3 |
| Database | SQLite via the standard `sqlite3` module |
| Tests | pytest, pytest-cov |
| Fonts | Noto Sans Arabic, Noto Nastaliq Urdu (SIL Open Font License) |

No third-party runtime dependency other than Flet.

## Project structure

```
GTM/
├── main.py                  # App entry point: theme, splash, PIN, navigation
├── db.py                    # SQLite connection, schema, versioned migrations
├── brand.py                 # App name, tagline, colors
├── strings_ur.py            # UI strings
├── services/                # Business logic (no UI code)
│   ├── calc.py              #   money formulas and validation
│   ├── bilti_service.py     #   create / edit / delete / search / payments / audit log
│   ├── report_service.py    #   reports, ledgers, ageing
│   ├── backup_service.py    #   backup and restore
│   ├── settings_service.py  #   PIN hashing, backup reminder
│   └── share_service.py     #   WhatsApp text, CSV export
├── ui/                      # Screens (call services only)
│   ├── theme.py  format.py  ctx.py
│   ├── entry_screen.py  list_screen.py  ledger_screen.py
│   └── report_screen.py  settings_screen.py
├── tests/                   # Automated tests
├── assets/                  # Fonts, icon, splash
├── docs/screenshots/        # Images used in this README
├── pyproject.toml           # Flet build configuration
└── requirements*.txt
```

**Design rule:** the UI contains no calculations. Screens collect input and call `services/`, which is why the logic can be tested without opening the app.

> If your folder names differ slightly from this tree, update this section to match.

## Getting started

### Prerequisites

- Python 3.10 or newer
- Git
- For Android testing: the **Flet** app from Google Play and a phone on the same Wi-Fi as your computer

### Install

```bash
git clone https://github.com/Saqi82/GTM.git
cd GTM

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements-dev.txt
```

### Run

```bash
# In your browser
flet run --web main.py

# On a desktop window
flet run main.py

# On an Android phone: scan the QR code with the Flet app
flet run --android main.py
```

When running with `flet run`, the app runs on your computer and the phone only shows the screen, so the data is saved on the computer. Backup, restore and WhatsApp sharing are meant to be verified on the built APK.

### First launch

1. Create a 4-digit PIN. **There is no PIN recovery**; if you forget it you can only restore from a backup.
2. Add your first bilty on the **New Bilty** tab.
3. Take a backup from **Settings** regularly.

## Testing

```bash
python -m pytest
python -m pytest --cov=services --cov=db --cov-report=term-missing
```

The test suite covers the formulas, validation, database and migrations, search (including Urdu text), payments, reports and ageing, backup and restore, PIN handling, and the screens themselves (using a stand-in page object to drive the real button handlers).

With 3,000 bilties, a page of 50 records loads in about 20 ms.

## Build the Android APK

The first build downloads Flutter and Android tooling and can take 15–40 minutes. You need about 10 GB of free disk space.

```bash
flet build apk --arch arm64-v8a --build-number 1 --build-version 1.0.0
```

The APK is created in `build/apk/`. Copy it to the phone and allow *Install unknown apps*.

**Signing:** builds are signed with a debug key unless you provide your own keystore. Updates only install over an existing app if they are signed with the **same key**, so create a release keystore, pass it with the `--android-signing-key-*` options of `flet build`, and keep the keystore and its passwords in a safe place. **Never commit the keystore to Git** (the provided `.gitignore` excludes `*.jks` and `*.keystore`).

## Data and backup

- The database is a single SQLite file in the app's private storage (or the project folder when developing).
- **Save Backup / Share Backup** create a consistent copy using SQLite's backup API.
- **Restore Backup** validates the file (integrity check, expected tables, schema version) and saves a safety copy of the current data first.
- **Export All Data to CSV** writes UTF-8 with a BOM so Excel shows Urdu correctly.

## Roadmap

- [ ] Printable bilty as image or PDF
- [ ] Separate driver and vehicle records
- [ ] Charts and richer reports
- [ ] Sync between devices
- [ ] Release APKs on GitHub Releases

## Contributing

Issues and pull requests are welcome. Please keep business logic in `services/`, add or update tests for every change, and run `python -m pytest` before opening a pull request.

## Author

**Saqi82** — [github.com/Saqi82](https://github.com/Saqi82)

Developed as a Programming Fundamentals (Python) project at UET Lahore, Faisalabad Campus.

---

<div align="center">
<sub>GTM — Smart Adda, Tezz Bilty, Saaf Hisab</sub>
</div>

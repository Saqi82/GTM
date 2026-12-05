# Entry-screen verification

Verified with the running Flet app and `pytest -q`:

- [x] Entry opens as a six-section card form with a separate note card and a pinned three-button bottom bar.
- [x] Bilti number is prefilled from `next_bilti_no()` and editable; the date picker updates the displayed date as `DD.MM.YY`.
- [x] Vehicle, goods, and both stops offer existing suggestions while still accepting free text.
- [x] Broker choices show the own adda first; `+ نیا بروکر` creates and selects a broker.
- [x] Kiraya, advance, commission, and weight use numeric keyboard/filter configuration; advance starts at zero.
- [x] The live summary updates “گاڑی کو ملے گا” and “پارٹی سے باقی”; values and warning turn red when commission or advance exceeds kiraya.
- [x] The note field accepts multiline text.
- [x] “پچھلی سے کاپی” copies vehicle, goods, stops, and broker without changing bilti number or date.
- [x] A duplicate number offers the next number and allows continuing with the duplicate after warning.
- [x] Saving shows a confirmation summary, persists the entry, and shows a snackbar; “محفوظ + نئی بلٹی” starts a fresh form.
- [x] The last used date and broker are remembered; an existing bilty id opens in edit mode.
- [x] Invalid service input displays a friendly Urdu message instead of crashing.

## Register and detail verification

Verified with focused Flet-control tests and `pytest -q`:

- [x] The records tab shows newest-first bilti cards and requests 50 records per page; previous/next controls page through results.
- [x] The Material SearchBar debounces text searches; its filter sheet supports date range, broker, status, and vehicle.
- [x] The extended “+ نئی بلٹی” FAB opens the entry form.
- [x] Selecting a card opens detail cards for bilti information, calculated amounts, payments, and audit history.
- [x] Driver payments and party receipts accept amount, date (`DD.MM.YY`), and note; overpayments are saved and explicitly warned about.
- [x] Edit opens the entry screen in edit mode; delete confirms and invokes the service soft delete.
- [x] “محفوظ + نئی بلٹی” keeps the entered date (including an older 2023 date), clears the remaining fields, and increments the bilti number for fast bulk entry.
- [x] Validation: `pytest -q` — 67 tests passed.

Android device-only follow-up:

- [ ] Confirm the system numeric keyboard and touch sizing on a physical Android device.

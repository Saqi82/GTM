# GTM — Goods Transport Management
Brand: launcher 'GTM'; full name 'GTM — Goods Transport Management';
tagline 'Smart Adda, Tezz Bilty, Saaf Hisab' (Roman Urdu, keep as written).
Define these once in brand.py.
Design: Material 3, LIGHT only, card layout (rounded Cards radius 16,
elevation 1-2), seed color #1B6B3A, 16px padding, 48px touch targets.
Status colors: green Clear, orange Gari baqi, red Party baqi.
Fonts: Noto Sans Arabic for body/numbers/tables; Noto Nastaliq Urdu only for
large headings. Whole UI RTL; keep 'GTM' and the tagline left-to-right.
Register columns: bilti number, date, vehicle, goods, stops (from->to),
weight in TONS, broker (own or other adda), kiraya, advance, commission.
Money = integer rupees, never float. commission is deducted from kiraya;
advance is held by the adda (not given to driver).
gari_milega = kiraya - commission
party_baqaya = kiraya - advance - sum(from_party)
gari_baqaya = (kiraya - commission) - sum(to_driver)
adda_cash = advance + sum(from_party) - sum(to_driver)
Never store baqaya/status; always compute.
Rules: offline only, SQLite, no business logic in UI, all Urdu strings in
strings_ur.py, dates shown DD.MM.YY, duplicate bilty number = warning not
block, Android is the target.

import pytest
import time
from conftest import mk
import db
from services import bilti_service as bs, report_service as rs


def test_next_no_and_duplicate(con):
    assert bs.next_bilti_no(con) == 1
    first_id = bs.create_bilti(con, mk(110))
    assert bs.next_bilti_no(con) == 111
    assert bs.is_duplicate(con, 110)
    assert not bs.is_duplicate(con, 111)
    assert not bs.is_duplicate(con, 110, exclude_id=first_id)
    bs.create_bilti(con, mk(110))
    assert bs.is_duplicate(con, 110)


def test_entry_defaults_brokers_and_summary(con, own):
    brokers = bs.list_brokers(con)
    assert brokers[0]["id"] == own and brokers[0]["is_own"] == 1
    other = bs.create_broker(con, "Ali Adda")
    assert [b["id"] for b in bs.list_brokers(con)] == [own, other]
    with pytest.raises(ValueError):
        bs.create_broker(con, " ")

    assert bs.get_entry_defaults(con) == {"date": None, "broker_id": None}
    bs.remember_entry_defaults(con, "2026-12-03", other)
    assert bs.get_entry_defaults(con) == {"date": "2026-12-03", "broker_id": other}
    assert bs.entry_summary(61000, 51000, 3000) == {
        "gari_milega": 58000, "party_baqaya": 10000
    }


def test_create_and_totals(con):
    i = bs.create_bilti(con, mk(1))
    b = bs.get_bilti(con, i)
    assert (b["gari_milega"], b["party_baqaya"], b["gari_baqaya"]) == (58000, 10000, 58000)
    assert b["adda_cash"] == 51000
    assert b["status"] == "Gari baqi"


def test_payments_clear_bilti(con):
    i = bs.create_bilti(con, mk(1))
    r1 = bs.add_payment(con, i, 58000, "to_driver", "2023-07-20")
    r2 = bs.add_payment(con, i, 10000, "from_party", "2023-07-21")
    assert not r1["overpaid"] and not r2["overpaid"]
    b = bs.get_bilti(con, i)
    assert b["status"] == "Clear"
    assert b["adda_cash"] == 51000 + 10000 - 58000


def test_overpayment_is_warning_not_block(con):
    i = bs.create_bilti(con, mk(1))
    r = bs.add_payment(con, i, 70000, "to_driver", "2023-07-20")
    assert r["overpaid"] is True
    assert bs.get_bilti(con, i)["gari_baqaya"] == -12000


def test_multiple_payments_no_double_counting(con):
    i = bs.create_bilti(con, mk(1, kiraya=100000, adv=0, com=10000))
    for _ in range(3):
        bs.add_payment(con, i, 10000, "to_driver", "2023-07-20")
    bs.add_payment(con, i, 5000, "from_party", "2023-07-20")
    b = bs.get_bilti(con, i)
    assert b["gari_baqaya"] == 90000 - 30000
    assert b["party_baqaya"] == 100000 - 5000
    assert len(bs.search(con)) == 1  # join did not duplicate rows


def test_bad_payment_inputs(con):
    i = bs.create_bilti(con, mk(1))
    with pytest.raises(ValueError):
        bs.add_payment(con, i, 0, "to_driver", "2023-07-20")
    with pytest.raises(ValueError):
        bs.add_payment(con, i, 10, "bogus", "2023-07-20")
    with pytest.raises(ValueError):
        bs.add_payment(con, 999, 10, "to_driver", "2023-07-20")


def test_invalid_bilti_rejected(con):
    with pytest.raises(ValueError):
        bs.create_bilti(con, mk(1, com=70000))
    with pytest.raises(ValueError):
        bs.create_bilti(con, mk(1, adv=70000))
    with pytest.raises(ValueError):
        bs.create_bilti(con, mk(1, w=-1))
    with pytest.raises(ValueError):
        bs.create_bilti(con, mk(None))
    with pytest.raises(ValueError):
        bs.create_bilti(con, dict(mk(1), vehicle_no=""))
    with pytest.raises(ValueError):
        bs.create_bilti(con, dict(mk(1), date="2023-02-30"))
    with pytest.raises(ValueError):
        bs.create_bilti(con, dict(mk(1), kiraya=1_000_000_001))
    with pytest.raises(ValueError):
        bs.create_bilti(con, dict(mk(1), weight_ton=10_001))


def test_update_writes_audit(con):
    i = bs.create_bilti(con, mk(1))
    bs.update_bilti(con, i, mk(1, kiraya=65000))
    log = bs.get_audit(con, "bilti", i)
    assert [l["action"] for l in log] == ["create", "update"]
    assert '"kiraya": 61000' in log[1]["old_value"]
    assert '"kiraya": 65000' in log[1]["new_value"]


def test_soft_delete_hides_and_frees_number(con):
    i = bs.create_bilti(con, mk(5))
    bs.delete_bilti(con, i)
    assert bs.search(con) == []
    assert not bs.is_duplicate(con, 5)
    bs.create_bilti(con, mk(5))  # number reusable
    assert bs.get_audit(con, "bilti", i)[-1]["action"] == "delete"


def test_copy_previous(con, own):
    assert bs.copy_previous(con) == {}
    bs.create_bilti(con, mk(1, date="2023-07-18", veh="OLD 1"))
    bs.create_bilti(con, mk(2, date="2023-07-19", veh="THC 175", broker=own))
    c = bs.copy_previous(con)
    assert c["vehicle_no"] == "THC 175" and c["broker_id"] == own
    assert "bilti_no" not in c and "date" not in c


def test_search_fields(con, own):
    bs.create_bilti(con, mk(110, veh="TLS 490", goods="Cotton", broker=own))
    bs.create_bilti(con, mk(111, veh="THC 175", goods="Rice", fr="Lahore", to="Quetta"))
    assert len(bs.search(con, text="110")) == 1
    assert len(bs.search(con, text="THC")) == 1
    assert len(bs.search(con, text="rice")) == 1       # case-insensitive ASCII
    assert len(bs.search(con, text="Quetta")) == 1
    assert len(bs.search(con, text="Apna")) == 1        # broker name
    assert bs.search(con, text="nothing") == []


def test_search_unicode(con):
    bs.create_bilti(con, dict(mk(1), goods="کپاس", to_stop="کراچی"))
    assert len(bs.search(con, text="کپاس")) == 1
    assert len(bs.search(con, text="کراچی")) == 1


def test_search_filters_and_paging(con):
    for n in range(1, 8):
        bs.create_bilti(con, mk(n, date=f"2023-07-{10 + n}", veh="A" if n % 2 else "B"))
    assert len(bs.search(con, date_from="2023-07-12", date_to="2023-07-14")) == 3
    assert len(bs.search(con, vehicle="A")) == 4
    page1 = bs.search(con, limit=3)
    page2 = bs.search(con, limit=3, offset=3)
    assert [b["bilti_no"] for b in page1] == [7, 6, 5]
    assert [b["bilti_no"] for b in page2] == [4, 3, 2]
    assert bs.search(con, status="Clear") == []
    assert len(bs.search(con, status="Gari baqi")) == 7


def test_suggestions_by_frequency(con):
    bs.create_bilti(con, mk(1, veh="A"))
    bs.create_bilti(con, mk(2, veh="B"))
    bs.create_bilti(con, mk(3, veh="B"))
    assert bs.suggestions(con, "vehicle_no") == ["B", "A"]
    with pytest.raises(ValueError):
        bs.suggestions(con, "kiraya; DROP TABLE bilti")


def test_money_stays_integer(con):
    i = bs.create_bilti(con, mk(1))
    b = bs.get_bilti(con, i)
    for k in ("kiraya", "advance", "commission", "gari_milega", "party_baqaya"):
        assert isinstance(b[k], int)


# ---------- reports (hand calculated) ----------
@pytest.fixture
def demo(con, own):
    other = con.execute("INSERT INTO broker(name) VALUES('Ali Adda')").lastrowid
    con.commit()
    bs.create_bilti(con, mk(1, date="2023-07-18", veh="TLS 490", kiraya=61000, adv=51000, com=3000, broker=own))
    bs.create_bilti(con, mk(2, date="2023-07-18", veh="THC 175", kiraya=50000, adv=0, com=2000, broker=other, w=27.5))
    bs.create_bilti(con, mk(3, date="2023-08-02", veh="TLS 490", kiraya=70000, adv=70000, com=4000, broker=own,
                            fr="Lahore", to="Karachi"))
    return own, other


def test_daily(con, demo):
    d = rs.daily(con, "2023-07-18")
    assert d == {"count": 2, "kiraya": 111000, "advance": 51000, "commission": 5000, "weight_ton": 52.5}


def test_monthly(con, demo):
    own, _ = demo
    m = rs.monthly(con, "2023-07")
    assert m["count"] == 2 and m["commission"] == 5000
    assert m["by_broker"]["Apna Adda"] == {"count": 1, "commission": 3000}
    assert m["by_broker"]["Ali Adda"] == {"count": 1, "commission": 2000}
    assert m["by_route"]["Faisalabad -> Karachi"] == 2
    assert rs.monthly_commission_series(con, 2023)[7] == 4000
    assert sum(rs.monthly_commission_series(con, 2023)) == 9000


def test_gari_ledger_and_dena_list(con, demo):
    ids = {b["bilti_no"]: b["id"] for b in bs.search(con)}
    bs.add_payment(con, ids[1], 20000, "to_driver", "2023-07-25")
    led = rs.gari_ledger(con, "TLS 490")
    # bilti1: 58000-20000=38000 ; bilti3: 66000 -> 104000
    assert led["lines"][0]["balance"] == 38000
    assert led["balance"] == 104000
    dena = rs.gari_dena_list(con)
    assert dena[0] == {"vehicle": "TLS 490", "baqaya": 104000}
    assert dena[1] == {"vehicle": "THC 175", "baqaya": 48000}


def test_party_lena_aging(con, demo):
    lst = rs.party_lena_list(con, today="2023-08-20")
    # bilti1 baqaya 10000 (33 days), bilti2 baqaya 50000 (33 days), bilti3 clear
    assert {x["bilti_no"] for x in lst} == {1, 2}
    assert all(x["bucket"] == "30+" and x["red_flag"] for x in lst)
    lst2 = rs.party_lena_list(con, today="2023-07-20")
    assert all(x["bucket"] == "0-7" and not x["red_flag"] for x in lst2)


def test_broker_ledger(con, demo):
    own, other = demo
    assert rs.broker_ledger(con, own) == {"trips": 2, "kiraya": 131000, "commission": 7000, "party_baqaya": 10000}
    assert rs.broker_ledger(con, other)["party_baqaya"] == 50000


def test_3000_record_search_and_report_performance(con, own):
    rows = [
        (
            n,
            f"2026-{(n % 12) + 1:02d}-{(n % 28) + 1:02d}",
            f"TLS {n:04d}",
            "Cotton",
            "Faisalabad",
            "Karachi",
            25.0,
            own,
            61000,
            51000,
            3000,
            "",
            0,
        )
        for n in range(1, 3001)
    ]
    con.executemany(
        "INSERT INTO bilti("
        "bilti_no,date,vehicle_no,goods,from_stop,to_stop,weight_ton,broker_id,"
        "kiraya,advance,commission,note,deleted"
        ") VALUES(" + ",".join("?" for _ in range(13)) + ")",
        rows,
    )
    con.commit()

    started = time.perf_counter()
    assert len(bs.search(con, text="TLS", limit=50)) == 50
    search_ms = (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    monthly = rs.monthly(con, "2026-12")
    report_ms = (time.perf_counter() - started) * 1000

    assert monthly["count"] >= 0
    assert search_ms < 300, search_ms
    assert report_ms < 300, report_ms
    print(f"3000 benchmark: search={search_ms:.1f}ms report={report_ms:.1f}ms")

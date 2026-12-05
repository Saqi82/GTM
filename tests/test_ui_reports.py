import csv
import io

from conftest import mk
from services import bilti_service
from ui.ledger_screen import build_ledger_screen
from ui.report_screen import build_report_csv, build_report_screen


class FakePage:
    def __init__(self):
        self.dialogs = []
        self.overlay = []

    def update(self, *_):
        pass

    def show_dialog(self, dialog):
        self.dialogs.append(dialog)

    def pop_dialog(self):
        return self.dialogs.pop() if self.dialogs else None


def test_demo_report_csv_totals(con, own):
    other = bilti_service.create_broker(con, "Ali Adda")
    bilti_service.create_bilti(
        con,
        mk(1, date="2023-07-18", veh="TLS 490", kiraya=61000, adv=51000, com=3000, broker=own),
    )
    bilti_service.create_bilti(
        con,
        mk(2, date="2023-07-18", veh="THC 175", kiraya=50000, adv=0, com=2000, broker=other, w=27.5),
    )
    bilti_service.create_bilti(
        con,
        mk(3, date="2023-08-02", veh="TLS 490", kiraya=70000, adv=70000, com=4000, broker=own,
           fr="Lahore", to="Karachi"),
    )

    from services import report_service

    totals = report_service.monthly(con, "2023-07")
    csv_text = build_report_csv("2023-07", totals)
    rows = list(csv.reader(io.StringIO(csv_text)))

    assert ["count", "2"] in rows
    assert ["kiraya", "111000"] in rows
    assert ["advance", "51000"] in rows
    assert ["commission", "5000"] in rows


def test_ledger_and_report_screens_construct(con):
    ledger = build_ledger_screen(FakePage(), con)
    report = build_report_screen(FakePage(), con)
    assert ledger is not None
    assert report is not None

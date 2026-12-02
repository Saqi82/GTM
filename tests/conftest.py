import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import pytest
import db


@pytest.fixture
def con():
    c = db.connect(":memory:")
    yield c
    c.close()


@pytest.fixture
def own(con):
    return db.ensure_own_broker(con)


def mk(no, date="2023-07-18", veh="TLS 490", kiraya=61000, adv=51000, com=3000,
       broker=None, goods="Cotton", fr="Faisalabad", to="Karachi", w=25.0):
    return dict(bilti_no=no, date=date, vehicle_no=veh, goods=goods, from_stop=fr,
                to_stop=to, weight_ton=w, broker_id=broker, kiraya=kiraya,
                advance=adv, commission=com)

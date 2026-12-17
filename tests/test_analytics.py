import os, tempfile, pytest
from database import init_db, seed_db, get_db
from analytics import build_report, fifo_allocations

@pytest.fixture
def database(tmp_path, monkeypatch):
    path = str(tmp_path / "test.db")
    monkeypatch.setenv("EXPIM_DB", path)
    import database
    database.DB_PATH = path
    init_db(); seed_db()
    yield path

def test_fifo_uses_oldest_purchase_lot(database):
    db=get_db()
    rows=fifo_allocations(db)
    db.close()
    a=[x for x in rows if x["product"]=="Товар А"]
    assert a[0]["cogs"] == 1800  # 1*800 + 1*1000
    assert a[1]["cogs"] == 1000

def test_dashboard_totals(database):
    report=build_report()
    assert report["revenue"] == 6900
    assert report["cogs"] == 4000
    assert report["expenses_total"] == 1290
    assert report["profit"] == 1610

def test_inventory_value_after_sales(database):
    report=build_report()
    a=next(x for x in report["inventory"] if x["product"]=="Товар А")
    b=next(x for x in report["inventory"] if x["product"]=="Товар Б")
    assert (a["quantity"],a["value"]) == (1,1000)
    assert (b["quantity"],b["value"]) == (3,1800)

"""
tests/test_reorder.py
=====================
Five test cases covering the core reorder business logic against a
temporary SQLite database file provisioned fresh for each test function.

Test cases:
  a) A sale that drops stock below reorder_level -> exactly 1 PO created
  b) A second sale on the same product -> no duplicate PO
  c) Receiving the PO restores stock to expected level
  d) audit_log is populated (INSERT on product, stock, purchase_order)
  e) A sale larger than available stock is rejected with ValueError
"""

import sqlite3

import pytest

from app.db import get_connection
from app.services.inventory import receive_po, record_sale
from init_db import init_database


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    """Create a fresh temporary SQLite file with schema, triggers, views, and minimal seed."""
    db_file = tmp_path / "test_inventory.db"
    monkeypatch.setenv("INVENTORY_DB_PATH", str(db_file))
    init_database(db_path=db_file, seed=False, fresh=True)

    db_conn = get_connection(db_file)
    try:
        db_conn.execute(
            "-- Seed test category\nINSERT INTO category(name) VALUES (?);",
            ("Test Category",),
        )
        db_conn.execute(
            """
            -- Seed test product with reorder_level = 20 and fallback reorder_quantity = 50
            INSERT INTO product(sku, name, category_id, unit_price, reorder_level, reorder_quantity)
            VALUES (?, ?, ?, ?, ?, ?);
            """,
            ("TEST-001", "Test Widget", 1, 9.99, 20, 50),
        )
        db_conn.execute(
            """
            -- Seed test supplier
            INSERT INTO supplier(name, contact_email, lead_time_days, reliability_score)
            VALUES (?, ?, ?, ?);
            """,
            ("Test Supplier", "test@supplier.com", 5, 8.0),
        )
        db_conn.execute(
            """
            -- Link test product to test supplier
            INSERT INTO product_supplier(product_id, supplier_id, unit_cost, is_preferred)
            VALUES (?, ?, ?, ?);
            """,
            (1, 1, 5.00, 1),
        )
        db_conn.execute(
            """
            -- Start test product with 30 units in stock
            INSERT INTO stock(product_id, quantity_on_hand)
            VALUES (?, ?);
            """,
            (1, 30),
        )
        db_conn.commit()
        yield db_conn
    finally:
        db_conn.close()


def _stock(conn, product_id: int = 1) -> int:
    return conn.execute(
        "-- Read current stock on hand\nSELECT quantity_on_hand FROM stock WHERE product_id = ?;",
        (product_id,),
    ).fetchone()["quantity_on_hand"]


def _open_po_count(conn, product_id: int = 1) -> int:
    return conn.execute(
        """
        -- Count open POs (PENDING or SENT) containing this product
        SELECT COUNT(*) AS n
        FROM po_item pi
        INNER JOIN purchase_order po ON po.po_id = pi.po_id
        WHERE pi.product_id = ?
          AND po.status IN ('PENDING', 'SENT');
        """,
        (product_id,),
    ).fetchone()["n"]


def test_a_sale_creates_exactly_one_po(conn):
    """Sell 15 units (30 -> 15 <= reorder_level 20) and assert 1 PENDING PO is created."""
    result = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()

    assert result["qty_remaining"] == 15
    assert result["po_created"] is not None, "A PO should have been auto-created"
    assert _open_po_count(conn) == 1

    po_id = result["po_created"]
    item = conn.execute(
        "-- Read ordered quantity from po_item\nSELECT quantity FROM po_item WHERE po_id = ?;",
        (po_id,),
    ).fetchone()
    assert item is not None
    assert item["quantity"] >= 1


def test_b_no_duplicate_po_on_second_sale(conn):
    """Second sale while an open PO exists must not create a duplicate PO."""
    r1 = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()
    assert r1["po_created"] is not None

    r2 = record_sale(product_id=1, qty=5, conn=conn)
    conn.commit()

    assert r2["po_created"] is None, "No second PO should be created"
    assert _open_po_count(conn) == 1, "Still only 1 open PO"


def test_c_receiving_po_restores_stock(conn):
    """Receiving a PO sets status=RECEIVED, logs DELIVERY, and increases stock."""
    r = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()
    po_id = r["po_created"]
    assert po_id is not None

    stock_before = _stock(conn)
    ordered_qty = conn.execute(
        "-- Fetch ordered quantity for PO\nSELECT quantity FROM po_item WHERE po_id = ?;",
        (po_id,),
    ).fetchone()["quantity"]
    assert ordered_qty >= 1

    receive_po(po_id, conn)
    conn.commit()

    assert _stock(conn) == stock_before + ordered_qty

    po = conn.execute(
        "-- Check updated PO status and received timestamp\n"
        "SELECT status, received_at FROM purchase_order WHERE po_id = ?;",
        (po_id,),
    ).fetchone()
    assert po["status"] == "RECEIVED"
    assert po["received_at"] is not None

    delivery = conn.execute(
        "-- Confirm DELIVERY transaction was logged\n"
        "SELECT * FROM stock_transaction WHERE product_id = 1 AND txn_type = 'DELIVERY';"
    ).fetchone()
    assert delivery is not None
    assert delivery["quantity"] == ordered_qty


def test_d_audit_log_populated(conn):
    """Verify triggers populate audit_log on product, stock, and purchase_order changes."""
    product_audit = conn.execute(
        "-- Check product INSERT audit row\n"
        "SELECT * FROM audit_log WHERE table_name = 'product' AND action = 'INSERT';"
    ).fetchone()
    assert product_audit is not None

    stock_insert_audit = conn.execute(
        "-- Check stock INSERT audit row\n"
        "SELECT * FROM audit_log WHERE table_name = 'stock' AND action = 'INSERT';"
    ).fetchone()
    assert stock_insert_audit is not None

    r = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()

    stock_update_audit = conn.execute(
        "-- Check stock UPDATE audit row\n"
        "SELECT * FROM audit_log WHERE table_name = 'stock' AND action = 'UPDATE';"
    ).fetchone()
    assert stock_update_audit is not None
    assert "quantity_on_hand=30" in stock_update_audit["old_value"]
    assert "quantity_on_hand=15" in stock_update_audit["new_value"]

    if r["po_created"] is not None:
        po_audit = conn.execute(
            "-- Check purchase_order INSERT audit row\n"
            "SELECT * FROM audit_log WHERE table_name = 'purchase_order' AND action = 'INSERT';"
        ).fetchone()
        assert po_audit is not None


def test_e_sale_exceeding_stock_is_rejected(conn):
    """Oversell raises ValueError, keeps stock unchanged, and creates no PO."""
    stock_before = _stock(conn)
    assert stock_before == 30

    with pytest.raises(ValueError, match="INSUFFICIENT_STOCK"):
        record_sale(product_id=1, qty=999, conn=conn)

    assert _stock(conn) == 30, "Stock must not change after a rejected sale"
    assert _open_po_count(conn) == 0

    # Also verify the SQLite trigger guard rejects negative stock directly at DB level.
    with pytest.raises(sqlite3.IntegrityError, match="Stock cannot go negative"):
        conn.execute(
            "-- Attempt invalid negative stock update to verify trigger guard\n"
            "UPDATE stock SET quantity_on_hand = -1 WHERE product_id = 1;"
        )

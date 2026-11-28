"""
tests/test_reorder.py
=====================
Five test cases covering the core reorder business logic.

Tests run against a live MySQL test database (inventory_reoder_db_test)
provisioned fresh for each test function via conftest.py.

Test cases
----------
a) A sale that drops stock below reorder_level → exactly 1 PO created
b) A second sale on the same product → no duplicate PO
c) Receiving the PO restores stock to expected level
d) audit_log is populated (INSERT on product, stock, purchase_order)
e) A sale larger than available stock is rejected with ValueError
"""

import pytest

from app.services.inventory import (
    record_sale,
    receive_po,
    SupplierStrategy,
)


# ── Helpers ───────────────────────────────────────────────────────────────────

def _stock(conn, product_id: int = 1) -> int:
    return conn.execute(
        "SELECT quantity_on_hand FROM stock WHERE product_id = %s",
        (product_id,)
    ).fetchone()["quantity_on_hand"]


def _open_po_count(conn, product_id: int = 1) -> int:
    return conn.execute(
        """
        SELECT COUNT(*) AS n
        FROM   po_item  pi
        JOIN   purchase_order po ON po.po_id = pi.po_id
        WHERE  pi.product_id = %s
          AND  po.status IN ('PENDING','SENT')
        """,
        (product_id,),
    ).fetchone()["n"]


# ═══════════════════════════════════════════════════════════════════════════════
# Test a) — sale drops below reorder_level → exactly 1 PO created
# ═══════════════════════════════════════════════════════════════════════════════
def test_a_sale_creates_exactly_one_po(conn):
    """
    Sell 15 units: stock 30 → 15.
    15 <= reorder_level (20) → one PO should be created.
    """
    result = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()

    assert result["qty_remaining"] == 15
    assert result["po_created"] is not None, "A PO should have been auto-created"

    assert _open_po_count(conn) == 1

    po_id = result["po_created"]
    item = conn.execute(
        "SELECT quantity FROM po_item WHERE po_id = %s", (po_id,)
    ).fetchone()
    assert item is not None
    assert item["quantity"] >= 1


# ═══════════════════════════════════════════════════════════════════════════════
# Test b) — second sale does NOT create a duplicate PO
# ═══════════════════════════════════════════════════════════════════════════════
def test_b_no_duplicate_po_on_second_sale(conn):
    """
    First sale: 15 units → PO created.
    Second sale: 5 more units → still only 1 open PO (duplicate guard).
    """
    r1 = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()
    assert r1["po_created"] is not None

    r2 = record_sale(product_id=1, qty=5, conn=conn)
    conn.commit()

    assert r2["po_created"] is None, "No second PO should be created"
    assert _open_po_count(conn) == 1, "Still only 1 open PO"


# ═══════════════════════════════════════════════════════════════════════════════
# Test c) — receiving the PO restores stock
# ═══════════════════════════════════════════════════════════════════════════════
def test_c_receiving_po_restores_stock(conn):
    """
    Sell 15 → PO created for some quantity Q.
    Receive PO → stock should increase by Q.
    """
    r = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()
    po_id = r["po_created"]
    assert po_id is not None

    stock_before = _stock(conn)

    ordered_qty = conn.execute(
        "SELECT quantity FROM po_item WHERE po_id = %s", (po_id,)
    ).fetchone()["quantity"]
    assert ordered_qty >= 1

    result = receive_po(po_id, conn)
    conn.commit()

    assert _stock(conn) == stock_before + ordered_qty

    po = conn.execute(
        "SELECT status, received_at FROM purchase_order WHERE po_id = %s",
        (po_id,)
    ).fetchone()
    assert po["status"] == "RECEIVED"
    assert po["received_at"] is not None

    delivery = conn.execute(
        "SELECT * FROM stock_transaction WHERE product_id = 1 AND txn_type = 'DELIVERY'"
    ).fetchone()
    assert delivery is not None
    assert delivery["quantity"] == ordered_qty


# ═══════════════════════════════════════════════════════════════════════════════
# Test d) — audit_log is populated
# ═══════════════════════════════════════════════════════════════════════════════
def test_d_audit_log_populated(conn):
    """
    After seeding:
    - audit_log has INSERT rows for product and stock (from triggers).
    After a sale:
    - audit_log has an UPDATE row for stock.
    - If a PO was created, audit_log has an INSERT row for purchase_order.
    """
    product_audit = conn.execute(
        "SELECT * FROM audit_log WHERE table_name = 'product' AND action = 'INSERT'"
    ).fetchone()
    assert product_audit is not None, "Product INSERT should be in audit_log"

    stock_insert_audit = conn.execute(
        "SELECT * FROM audit_log WHERE table_name = 'stock' AND action = 'INSERT'"
    ).fetchone()
    assert stock_insert_audit is not None, "Stock INSERT should be in audit_log"

    r = record_sale(product_id=1, qty=15, conn=conn)
    conn.commit()

    stock_update_audit = conn.execute(
        "SELECT * FROM audit_log WHERE table_name = 'stock' AND action = 'UPDATE'"
    ).fetchone()
    assert stock_update_audit is not None, "Stock UPDATE should be in audit_log"
    assert "quantity_on_hand=30" in stock_update_audit["old_value"]
    assert "quantity_on_hand=15" in stock_update_audit["new_value"]

    if r["po_created"] is not None:
        po_audit = conn.execute(
            "SELECT * FROM audit_log "
            "WHERE table_name = 'purchase_order' AND action = 'INSERT'"
        ).fetchone()
        assert po_audit is not None, "PO INSERT should be in audit_log"


# ═══════════════════════════════════════════════════════════════════════════════
# Test e) — oversized sale is rejected
# ═══════════════════════════════════════════════════════════════════════════════
def test_e_sale_exceeding_stock_is_rejected(conn):
    """
    Attempting to sell more units than on hand (30) must raise ValueError.
    Stock must remain unchanged at 30.
    """
    stock_before = _stock(conn)
    assert stock_before == 30

    with pytest.raises(ValueError, match="INSUFFICIENT_STOCK"):
        record_sale(product_id=1, qty=999, conn=conn)

    # No commit happened — Python-level guard fires before any DB write
    stock_after = _stock(conn)
    assert stock_after == 30, "Stock must not change after a rejected sale"
    assert _open_po_count(conn) == 0

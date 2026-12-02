"""Tests for the SQLite-backed Automated Inventory Reorder System."""

import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.db import get_connection
from app.main import app
from init_db import init_database


@pytest.fixture()
def client(tmp_path, monkeypatch):
    """Create a fresh temporary SQLite database with seed data for each test."""
    db_file = tmp_path / "test_inventory.db"
    monkeypatch.setenv("INVENTORY_DB_PATH", str(db_file))
    init_database(db_path=db_file, seed=True, fresh=True)
    with TestClient(app) as test_client:
        yield test_client


def test_one_po_per_sale(client):
    """1. A sale dropping stock to or below reorder_level creates exactly one PENDING PO."""
    # Product 1 (Whole Milk 1L): stock=20, reorder_level=15, prior 30d sales=90.
    # Selling 6 drops stock to 14 (<= 15) and sets 30d sales to 96 (avg 3.2/day).
    # CHEAPEST supplier is Metro Wholesale (cost 1.45, lead_time_days 5):
    # order_qty = ceil(3.2 * 5) + ceil(3.2 * 7) - 14 = 16 + 23 - 14 = 25.
    response = client.post("/sales", json={"product_id": 1, "qty": 6})
    assert response.status_code == 201

    data = response.json()
    assert data["remaining_stock"] == 14
    assert data["reorder_triggered"] is True
    assert data["duplicate_po_skipped"] is False
    assert data["purchase_order"]["status"] == "PENDING"
    assert data["purchase_order"]["ordered_qty"] == 25
    assert data["purchase_order"]["supplier_name"] == "Metro Wholesale Supply"
    assert "SIMULATED EMAIL" in data["simulated_email"]

    conn = get_connection()
    try:
        open_pos = conn.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM purchase_order po
            INNER JOIN po_item pi ON pi.po_id = po.po_id
            WHERE pi.product_id = 1 AND po.status IN ('PENDING', 'SENT');
            """
        ).fetchone()
        assert open_pos["cnt"] == 1
    finally:
        conn.close()


def test_no_duplicate_open_po(client):
    """2. A second sale while an open PO exists deducts stock without creating a duplicate PO."""
    first = client.post("/sales", json={"product_id": 1, "qty": 6})
    assert first.status_code == 201
    assert first.json()["reorder_triggered"] is True
    first_po_id = first.json()["purchase_order"]["po_id"]

    second = client.post("/sales", json={"product_id": 1, "qty": 2})
    assert second.status_code == 201

    second_data = second.json()
    assert second_data["remaining_stock"] == 12
    assert second_data["reorder_triggered"] is False
    assert second_data["duplicate_po_skipped"] is True
    assert second_data["purchase_order"] is None

    conn = get_connection()
    try:
        open_pos = conn.execute(
            """
            SELECT po.po_id
            FROM purchase_order po
            INNER JOIN po_item pi ON pi.po_id = po.po_id
            WHERE pi.product_id = 1 AND po.status IN ('PENDING', 'SENT');
            """
        ).fetchall()
        assert len(open_pos) == 1
        assert open_pos[0]["po_id"] == first_po_id
    finally:
        conn.close()


def test_receive_po_restores_stock(client):
    """3. Receiving an open purchase order sets status RECEIVED and adds stock back."""
    sale_resp = client.post("/sales", json={"product_id": 1, "qty": 6})
    assert sale_resp.status_code == 201
    po_id = sale_resp.json()["purchase_order"]["po_id"]
    ordered_qty = sale_resp.json()["purchase_order"]["ordered_qty"]

    recv_resp = client.post(f"/api/purchase-orders/{po_id}/receive")
    assert recv_resp.status_code == 200
    recv_data = recv_resp.json()
    assert recv_data["status"] == "RECEIVED"

    product_resp = client.get("/api/products/1")
    assert product_resp.status_code == 200
    assert product_resp.json()["quantity_on_hand"] == 14 + ordered_qty

    conn = get_connection()
    try:
        restock_row = conn.execute(
            """
            SELECT quantity, tx_type
            FROM stock_transaction
            WHERE product_id = 1 AND tx_type = 'RESTOCK'
            ORDER BY tx_id DESC
            LIMIT 1;
            """
        ).fetchone()
        assert restock_row is not None
        assert restock_row["quantity"] == ordered_qty
    finally:
        conn.close()


def test_audit_log_populated(client):
    """4. Triggers populate audit_log on product, stock, and PO changes, and block negative stock."""
    create_resp = client.post(
        "/api/products",
        json={
            "sku": "TEST-100",
            "name": "Test Yogurt",
            "category_id": 1,
            "unit_price": 2.25,
            "reorder_level": 5,
            "reorder_quantity": 20,
            "initial_stock": 10,
        },
    )
    assert create_resp.status_code == 201

    sale_resp = client.post("/sales", json={"product_id": 1, "qty": 6})
    assert sale_resp.status_code == 201

    logs_resp = client.get("/api/audit-log?limit=50")
    assert logs_resp.status_code == 200
    logs = logs_resp.json()

    logged_pairs = {(entry["table_name"], entry["action"]) for entry in logs}
    assert ("product", "INSERT") in logged_pairs
    assert ("stock", "UPDATE") in logged_pairs
    assert ("purchase_order", "INSERT") in logged_pairs

    # Verify the SQLite BEFORE UPDATE trigger prevents negative stock directly at DB level.
    conn = get_connection()
    try:
        with pytest.raises(sqlite3.IntegrityError, match="Stock cannot go negative"):
            conn.execute("UPDATE stock SET quantity_on_hand = -5 WHERE product_id = 1;")
    finally:
        conn.close()


def test_oversell_rejected(client):
    """5. Selling more units than on hand fails with HTTP 400 and keeps stock unchanged."""
    response = client.post("/sales", json={"product_id": 1, "qty": 999})
    assert response.status_code == 400
    assert "Insufficient stock" in response.json()["detail"]

    product_resp = client.get("/api/products/1")
    assert product_resp.status_code == 200
    assert product_resp.json()["quantity_on_hand"] == 20

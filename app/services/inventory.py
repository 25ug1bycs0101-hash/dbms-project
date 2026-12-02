"""
app/services/inventory.py
=========================
Business logic for the Automated Inventory Reorder System (SQLite).

Key functions:
  - record_sale(product_id, qty, conn, strategy)
  - check_and_reorder(product_id, conn, strategy)
  - receive_po(po_id, conn)
  - update_po_status(po_id, new_status, conn)
"""

from datetime import datetime, timedelta, timezone
from enum import Enum
import logging
import math
import sqlite3
from typing import Optional

logger = logging.getLogger(__name__)


class SupplierStrategy(str, Enum):
    CHEAPEST = "CHEAPEST"
    FASTEST = "FASTEST"
    MOST_RELIABLE = "MOST_RELIABLE"


VALID_TRANSITIONS: dict[str, list[str]] = {
    "PENDING": ["SENT", "CANCELLED"],
    "SENT": ["RECEIVED", "CANCELLED"],
    "RECEIVED": [],
    "CANCELLED": [],
}

# Explicit static SQL query per supplier strategy (no string formatting in SQL).
SUPPLIER_STRATEGY_QUERIES = {
    SupplierStrategy.CHEAPEST: """
        -- Choose the cheapest supplier for a product (lowest unit_cost)
        SELECT
            ps.supplier_id,
            ps.unit_cost,
            su.name AS supplier_name,
            su.lead_time_days,
            su.reliability_score,
            su.contact_email
        FROM product_supplier ps
        INNER JOIN supplier su ON su.supplier_id = ps.supplier_id
        WHERE ps.product_id = ?
        ORDER BY ps.unit_cost ASC, su.lead_time_days ASC
        LIMIT 1;
    """,
    SupplierStrategy.FASTEST: """
        -- Choose the fastest supplier for a product (shortest lead_time_days)
        SELECT
            ps.supplier_id,
            ps.unit_cost,
            su.name AS supplier_name,
            su.lead_time_days,
            su.reliability_score,
            su.contact_email
        FROM product_supplier ps
        INNER JOIN supplier su ON su.supplier_id = ps.supplier_id
        WHERE ps.product_id = ?
        ORDER BY su.lead_time_days ASC, ps.unit_cost ASC
        LIMIT 1;
    """,
    SupplierStrategy.MOST_RELIABLE: """
        -- Choose the most reliable supplier for a product (highest reliability_score)
        SELECT
            ps.supplier_id,
            ps.unit_cost,
            su.name AS supplier_name,
            su.lead_time_days,
            su.reliability_score,
            su.contact_email
        FROM product_supplier ps
        INNER JOIN supplier su ON su.supplier_id = ps.supplier_id
        WHERE ps.product_id = ?
        ORDER BY su.reliability_score DESC, ps.unit_cost ASC
        LIMIT 1;
    """,
}


def _get_stock(product_id: int, conn: sqlite3.Connection) -> int:
    """Return current stock on hand for a product."""
    row = conn.execute(
        """
        -- Read current stock on hand for a product
        SELECT s.quantity_on_hand
        FROM stock s
        WHERE s.product_id = ?;
        """,
        (product_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"No stock row for product_id={product_id}")
    return row["quantity_on_hand"]


def _get_product(product_id: int, conn: sqlite3.Connection) -> dict:
    """Return active product row as a dict, or raise ValueError if missing."""
    row = conn.execute(
        """
        -- Load an active product by product_id
        SELECT
            p.product_id,
            p.sku,
            p.name,
            p.category_id,
            p.unit_price,
            p.reorder_level,
            p.reorder_quantity,
            p.is_active
        FROM product p
        WHERE p.product_id = ?
          AND p.is_active = 1;
        """,
        (product_id,),
    ).fetchone()
    if row is None:
        raise ValueError(f"Product {product_id} not found or inactive")
    return dict(row)


def _select_supplier(
    product_id: int,
    strategy: SupplierStrategy,
    conn: sqlite3.Connection,
) -> Optional[dict]:
    """Select the best supplier for a product according to the given strategy."""
    query = SUPPLIER_STRATEGY_QUERIES[strategy]
    row = conn.execute(query, (product_id,)).fetchone()
    return dict(row) if row is not None else None


def _calc_order_qty(
    product_id: int,
    product: dict,
    supplier_row: dict,
    qty_on_hand: int,
    conn: sqlite3.Connection,
) -> int:
    """Calculate reorder quantity in Python using math.ceil and 30-day sales history.

    Formula:
      order_qty = ceil(avg_daily_30d * lead_time_days) + ceil(avg_daily_30d * 7) - quantity_on_hand
    Fallback with no sales history: product.reorder_quantity. Minimum 1.
    """
    lead_time_days: int = supplier_row["lead_time_days"]

    row = conn.execute(
        """
        -- Sum total units sold for this product in the last 30 days
        SELECT COALESCE(SUM(ABS(t.quantity)), 0) AS total_sold
        FROM stock_transaction t
        WHERE t.product_id = ?
          AND t.txn_type = 'SALE'
          AND t.created_at >= datetime('now', '-30 days');
        """,
        (product_id,),
    ).fetchone()

    total_sold_30d = float(row["total_sold"]) if row else 0.0
    avg_daily_30d = total_sold_30d / 30.0

    if avg_daily_30d > 0:
        # Expected demand while waiting for delivery + 7-day safety buffer - current stock
        lead_time_demand = math.ceil(avg_daily_30d * lead_time_days)
        safety_buffer = math.ceil(avg_daily_30d * 7)
        order_qty = lead_time_demand + safety_buffer - qty_on_hand
    else:
        # Fallback when the product has no sales history in the last 30 days
        order_qty = product["reorder_quantity"]

    return max(1, order_qty)


def _open_po_exists(product_id: int, conn: sqlite3.Connection) -> bool:
    """Return True if a PENDING or SENT purchase order already exists for this product."""
    row = conn.execute(
        """
        -- Check whether an open purchase order (PENDING or SENT) already exists for a product
        SELECT po.po_id
        FROM po_item pi
        INNER JOIN purchase_order po ON po.po_id = pi.po_id
        WHERE pi.product_id = ?
          AND po.status IN ('PENDING', 'SENT')
        LIMIT 1;
        """,
        (product_id,),
    ).fetchone()
    return row is not None


def record_sale(
    product_id: int,
    qty: int,
    conn: sqlite3.Connection,
    strategy: SupplierStrategy = SupplierStrategy.CHEAPEST,
) -> dict:
    """Record a sale and run automated reorder check inside the same transaction."""
    if qty <= 0:
        raise ValueError("Sale quantity must be positive")

    product = _get_product(product_id, conn)

    # Atomic conditional update prevents stock from going negative under concurrent sales.
    update = conn.execute(
        """
        -- Deduct sold units only if sufficient stock is currently on hand
        UPDATE stock
        SET quantity_on_hand = quantity_on_hand - ?,
            last_updated = datetime('now')
        WHERE product_id = ?
          AND quantity_on_hand >= ?;
        """,
        (qty, product_id, qty),
    )
    if update.rowcount == 0:
        conn.rollback()
        raise ValueError("INSUFFICIENT_STOCK")

    conn.execute(
        """
        -- Record outgoing sale in stock_transaction history
        INSERT INTO stock_transaction (product_id, txn_type, quantity)
        VALUES (?, 'SALE', ?);
        """,
        (product_id, -qty),
    )

    new_qty = _get_stock(product_id, conn)

    po_id = None
    if new_qty <= product["reorder_level"]:
        po_id = check_and_reorder(product_id, conn, strategy)

    return {
        "product_id": product_id,
        "sku": product["sku"],
        "qty_sold": qty,
        "qty_remaining": new_qty,
        "po_created": po_id,
    }


def check_and_reorder(
    product_id: int,
    conn: sqlite3.Connection,
    strategy: SupplierStrategy = SupplierStrategy.CHEAPEST,
) -> Optional[int]:
    """Check duplicate PO guard, pick supplier, calculate qty, and raise a PENDING PO."""
    if _open_po_exists(product_id, conn):
        logger.info("Reorder skipped — open PO already exists for product %d", product_id)
        return None

    product = _get_product(product_id, conn)
    qty_on_hand = _get_stock(product_id, conn)
    supplier_row = _select_supplier(product_id, strategy, conn)

    if supplier_row is None:
        logger.warning("No supplier configured for product %d — cannot reorder", product_id)
        return None

    order_qty = _calc_order_qty(product_id, product, supplier_row, qty_on_hand, conn)
    unit_cost = supplier_row["unit_cost"]
    lead_days = supplier_row["lead_time_days"]
    expected = (datetime.now(timezone.utc) + timedelta(days=lead_days)).strftime("%Y-%m-%d")

    cur = conn.execute(
        """
        -- Create a new PENDING purchase order for the selected supplier
        INSERT INTO purchase_order (supplier_id, status, expected_date, is_auto_generated)
        VALUES (?, 'PENDING', ?, 1);
        """,
        (supplier_row["supplier_id"], expected),
    )
    po_id = cur.lastrowid

    conn.execute(
        """
        -- Add the product line item to the new purchase order
        INSERT INTO po_item (po_id, product_id, quantity, unit_cost)
        VALUES (?, ?, ?, ?);
        """,
        (po_id, product_id, order_qty, unit_cost),
    )

    logger.info(
        "[EMAIL] PO #%d sent to %s (%s) — %d x %s @ $%.2f ea. Expected delivery: %s",
        po_id,
        supplier_row["supplier_name"],
        supplier_row["contact_email"] or "no email",
        order_qty,
        product["name"],
        unit_cost,
        expected,
    )

    return po_id


def receive_po(po_id: int, conn: sqlite3.Connection) -> dict:
    """Receive an open purchase order, restore stock on hand, and log DELIVERY transactions."""
    po = conn.execute(
        """
        -- Load purchase order before marking it RECEIVED
        SELECT po_id, supplier_id, status
        FROM purchase_order
        WHERE po_id = ?;
        """,
        (po_id,),
    ).fetchone()

    if po is None:
        raise ValueError(f"PO {po_id} not found")
    if po["status"] not in ("PENDING", "SENT"):
        raise ValueError(
            f"Cannot receive PO {po_id}: status is '{po['status']}' "
            f"(must be PENDING or SENT)"
        )

    items = conn.execute(
        """
        -- Fetch line items belonging to this purchase order
        SELECT po_item_id, product_id, quantity, unit_cost
        FROM po_item
        WHERE po_id = ?;
        """,
        (po_id,),
    ).fetchall()

    received_lines = []
    for item in items:
        pid = item["product_id"]
        qty = item["quantity"]

        conn.execute(
            """
            -- Log incoming delivery in stock_transaction history
            INSERT INTO stock_transaction (product_id, txn_type, quantity, reference_id)
            VALUES (?, 'DELIVERY', ?, ?);
            """,
            (pid, qty, po_id),
        )

        conn.execute(
            """
            -- Add received units back into stock on hand
            UPDATE stock
            SET quantity_on_hand = quantity_on_hand + ?,
                last_updated = datetime('now')
            WHERE product_id = ?;
            """,
            (qty, pid),
        )

        received_lines.append({"product_id": pid, "quantity": qty})

    conn.execute(
        """
        -- Mark purchase order status as RECEIVED
        UPDATE purchase_order
        SET status = 'RECEIVED',
            received_at = datetime('now')
        WHERE po_id = ?;
        """,
        (po_id,),
    )

    return {"po_id": po_id, "lines_received": received_lines}


def update_po_status(
    po_id: int,
    new_status: str,
    conn: sqlite3.Connection,
) -> dict:
    """Validate and apply a purchase order lifecycle status change."""
    po = conn.execute(
        """
        -- Read current purchase order status
        SELECT po_id, status
        FROM purchase_order
        WHERE po_id = ?;
        """,
        (po_id,),
    ).fetchone()

    if po is None:
        raise ValueError(f"PO {po_id} not found")

    current = po["status"]
    allowed = VALID_TRANSITIONS.get(current, [])

    if new_status not in allowed:
        raise ValueError(
            f"Invalid transition: {current} -> {new_status}. "
            f"Allowed: {allowed or 'none (terminal state)'}"
        )

    if new_status == "RECEIVED":
        return receive_po(po_id, conn)

    conn.execute(
        """
        -- Update purchase order status to SENT or CANCELLED
        UPDATE purchase_order
        SET status = ?
        WHERE po_id = ?;
        """,
        (new_status, po_id),
    )
    return {"po_id": po_id, "status": new_status}

-- =============================================================
-- DBMS Viva Cheat Sheet: Core Queries in Automated Inventory Reorder System
-- Every query uses basic SQL only (no CTEs, no window functions, no nested subqueries).
-- =============================================================

-- 1. List all active products along with their category name and current stock on hand.
SELECT
    p.product_id,
    p.sku,
    p.name,
    c.name AS category,
    p.unit_price,
    p.reorder_level,
    p.reorder_quantity,
    s.quantity_on_hand,
    s.last_updated
FROM product p
LEFT JOIN category c ON c.category_id = p.category_id
LEFT JOIN stock s    ON s.product_id = p.product_id
WHERE p.is_active = 1
ORDER BY p.name ASC;

-- 2. Find products whose stock is at or below the reorder level.
SELECT
    p.product_id,
    p.sku,
    p.name AS product_name,
    s.quantity_on_hand,
    p.reorder_level,
    (p.reorder_level - s.quantity_on_hand) AS deficit
FROM product p
INNER JOIN stock s ON s.product_id = p.product_id
WHERE p.is_active = 1
  AND s.quantity_on_hand <= p.reorder_level
ORDER BY deficit DESC;

-- 3. Atomically deduct sold units only when sufficient stock exists on hand.
UPDATE stock
SET quantity_on_hand = quantity_on_hand - ?,
    last_updated = datetime('now')
WHERE product_id = ?
  AND quantity_on_hand >= ?;

-- 4. Record an outgoing sale transaction in stock_transaction history.
INSERT INTO stock_transaction (product_id, txn_type, quantity)
VALUES (?, 'SALE', ?);

-- 5. Check whether an open purchase order (PENDING or SENT) already exists for a product.
SELECT po.po_id
FROM po_item pi
INNER JOIN purchase_order po ON po.po_id = pi.po_id
WHERE pi.product_id = ?
  AND po.status IN ('PENDING', 'SENT')
LIMIT 1;

-- 6. Select the CHEAPEST supplier for a product based on lowest unit cost.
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
ORDER BY ps.unit_cost ASC
LIMIT 1;

-- 7. Select the FASTEST supplier for a product based on shortest lead time.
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
ORDER BY su.lead_time_days ASC
LIMIT 1;

-- 8. Select the MOST_RELIABLE supplier for a product based on highest reliability score.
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
ORDER BY su.reliability_score DESC
LIMIT 1;

-- 9. Sum total units sold for a product in the last 30 days for average daily demand.
SELECT COALESCE(SUM(ABS(t.quantity)), 0) AS total_sold
FROM stock_transaction t
WHERE t.product_id = ?
  AND t.txn_type = 'SALE'
  AND t.created_at >= datetime('now', '-30 days');

-- 10. Insert a new PENDING purchase order and its line item.
INSERT INTO purchase_order (supplier_id, status, expected_date, is_auto_generated)
VALUES (?, 'PENDING', ?, 1);

INSERT INTO po_item (po_id, product_id, quantity, unit_cost)
VALUES (?, ?, ?, ?);

-- 11. Receive a purchase order by adding stock back, logging DELIVERY, and setting RECEIVED.
INSERT INTO stock_transaction (product_id, txn_type, quantity, reference_id)
VALUES (?, 'DELIVERY', ?, ?);

UPDATE stock
SET quantity_on_hand = quantity_on_hand + ?,
    last_updated = datetime('now')
WHERE product_id = ?;

UPDATE purchase_order
SET status = 'RECEIVED',
    received_at = datetime('now')
WHERE po_id = ?;

-- 12. Rank products by total units sold in the last 30 days (fast/slow movers report).
SELECT
    p.product_id,
    p.sku,
    p.name AS product_name,
    COALESCE(SUM(ABS(t.quantity)), 0) AS units_sold_30d,
    ROUND(COALESCE(SUM(ABS(t.quantity)), 0) / 30.0, 2) AS avg_daily_sales
FROM product p
LEFT JOIN stock_transaction t
       ON t.product_id = p.product_id
      AND t.txn_type = 'SALE'
      AND t.created_at >= datetime('now', '-30 days')
WHERE p.is_active = 1
GROUP BY p.product_id, p.sku, p.name
ORDER BY units_sold_30d DESC;

-- 13. Summarize total purchase orders and received orders per supplier.
SELECT
    su.supplier_id,
    su.name AS supplier_name,
    COUNT(po.po_id) AS total_orders,
    COALESCE(SUM(CASE WHEN po.status = 'RECEIVED' THEN 1 ELSE 0 END), 0) AS received_orders
FROM supplier su
LEFT JOIN purchase_order po ON po.supplier_id = su.supplier_id
GROUP BY su.supplier_id, su.name
ORDER BY received_orders DESC;

-- 14. Summarize purchase order count and total spend per calendar month.
SELECT
    strftime('%Y-%m', po.created_at) AS month,
    COUNT(DISTINCT po.po_id) AS po_count,
    ROUND(COALESCE(SUM(pi.quantity * pi.unit_cost), 0), 2) AS total_value
FROM purchase_order po
INNER JOIN po_item pi ON pi.po_id = po.po_id
WHERE po.status != 'CANCELLED'
GROUP BY strftime('%Y-%m', po.created_at)
ORDER BY month DESC;

-- 15. Inspect the most recent database trigger audit log entries.
SELECT
    al.log_id,
    al.table_name,
    al.record_id,
    al.action,
    al.old_value,
    al.new_value,
    al.changed_at
FROM audit_log al
ORDER BY al.log_id DESC
LIMIT 50;

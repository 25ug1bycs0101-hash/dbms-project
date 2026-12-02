-- =============================================================================
-- Automated Inventory Reorder System - SQLite Reporting Views
-- =============================================================================

-- View 1: Low stock products that are at or below their reorder level
CREATE VIEW IF NOT EXISTS v_low_stock AS
SELECT
    p.product_id,
    p.sku,
    p.name AS product_name,
    c.name AS category_name,
    s.quantity_on_hand,
    p.reorder_level,
    p.reorder_quantity,
    (p.reorder_level - s.quantity_on_hand) AS units_below_threshold
FROM product p
INNER JOIN category c ON c.category_id = p.category_id
INNER JOIN stock s    ON s.product_id = p.product_id
WHERE p.is_active = 1
  AND s.quantity_on_hand <= p.reorder_level
ORDER BY units_below_threshold DESC, p.name ASC;

-- View 2: Fast and slow moving products based on last 30 days of sales
CREATE VIEW IF NOT EXISTS v_product_movement AS
SELECT
    p.product_id,
    p.sku,
    p.name AS product_name,
    c.name AS category_name,
    s.quantity_on_hand,
    COALESCE(SUM(st.quantity), 0) AS total_sold_30d,
    COUNT(st.tx_id) AS sale_count_30d,
    ROUND(COALESCE(SUM(st.quantity), 0) / 30.0, 2) AS avg_daily_30d,
    CASE
        WHEN COALESCE(SUM(st.quantity), 0) >= 30 THEN 'FAST'
        WHEN COALESCE(SUM(st.quantity), 0) >= 10 THEN 'MODERATE'
        ELSE 'SLOW'
    END AS movement_speed
FROM product p
INNER JOIN category c ON c.category_id = p.category_id
INNER JOIN stock s    ON s.product_id = p.product_id
LEFT JOIN stock_transaction st
    ON st.product_id = p.product_id
   AND st.tx_type = 'SALE'
   AND st.created_at >= datetime('now', '-30 days')
WHERE p.is_active = 1
GROUP BY p.product_id, p.sku, p.name, c.name, s.quantity_on_hand
ORDER BY total_sold_30d DESC, p.name ASC;

-- View 3: Supplier performance summary across all purchase orders
CREATE VIEW IF NOT EXISTS v_supplier_performance AS
SELECT
    sup.supplier_id,
    sup.name AS supplier_name,
    sup.contact_email,
    sup.reliability_score,
    COUNT(po.po_id) AS total_orders,
    COALESCE(SUM(CASE WHEN po.status = 'RECEIVED' THEN 1 ELSE 0 END), 0) AS received_orders,
    COALESCE(SUM(CASE WHEN po.status IN ('PENDING', 'SENT') THEN 1 ELSE 0 END), 0) AS open_orders,
    COALESCE(SUM(CASE WHEN po.status = 'CANCELLED' THEN 1 ELSE 0 END), 0) AS cancelled_orders,
    ROUND(COALESCE(SUM(po.total_cost), 0), 2) AS total_spend,
    ROUND(COALESCE(AVG(po.total_cost), 0), 2) AS avg_order_value
FROM supplier sup
LEFT JOIN purchase_order po ON po.supplier_id = sup.supplier_id
GROUP BY sup.supplier_id, sup.name, sup.contact_email, sup.reliability_score
ORDER BY total_orders DESC, sup.reliability_score DESC;

-- View 4: Monthly summary of sales units, sales revenue, and restock units
CREATE VIEW IF NOT EXISTS v_monthly_summary AS
SELECT
    strftime('%Y-%m', st.created_at) AS month,
    COALESCE(SUM(CASE WHEN st.tx_type = 'SALE' THEN st.quantity ELSE 0 END), 0) AS total_sales_qty,
    ROUND(COALESCE(SUM(CASE WHEN st.tx_type = 'SALE' THEN st.quantity * p.unit_price ELSE 0 END), 0), 2) AS total_sales_revenue,
    COALESCE(SUM(CASE WHEN st.tx_type = 'RESTOCK' THEN st.quantity ELSE 0 END), 0) AS total_restock_qty,
    COUNT(st.tx_id) AS total_transactions
FROM stock_transaction st
INNER JOIN product p ON p.product_id = st.product_id
GROUP BY strftime('%Y-%m', st.created_at)
ORDER BY month DESC;

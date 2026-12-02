"""
app/routes/products.py
GET  /products — list all active products + current stock
POST /products — create a new product
GET  /stock    — list stock levels for all products
"""

import sqlite3
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.db import get_db

router = APIRouter(tags=["Products & Stock"])


class ProductCreate(BaseModel):
    sku: str
    name: str
    category_id: Optional[int] = None
    unit_price: float = Field(1.0, gt=0)
    reorder_level: int = Field(20, ge=0)
    reorder_quantity: int = Field(50, gt=0)


@router.get("/products")
def list_products():
    """List all active products along with category name and current stock."""
    with get_db() as conn:
        rows = conn.execute(
            """
            -- List all active products with category name and stock level
            SELECT
                p.product_id,
                p.sku,
                p.name,
                c.name AS category,
                p.unit_price,
                p.reorder_level,
                p.reorder_quantity,
                p.is_active,
                s.quantity_on_hand,
                s.last_updated
            FROM product p
            LEFT JOIN category c ON c.category_id = p.category_id
            LEFT JOIN stock s    ON s.product_id = p.product_id
            WHERE p.is_active = 1
            ORDER BY p.name ASC;
            """
        ).fetchall()
    return [dict(r) for r in rows]


@router.post("/products", status_code=201)
def create_product(body: ProductCreate):
    """Create a new product and initialize its stock row to 0."""
    with get_db() as conn:
        try:
            cur = conn.execute(
                """
                -- Insert a new product into the catalogue
                INSERT INTO product (sku, name, category_id, unit_price, reorder_level, reorder_quantity)
                VALUES (?, ?, ?, ?, ?, ?);
                """,
                (
                    body.sku.strip(),
                    body.name.strip(),
                    body.category_id,
                    body.unit_price,
                    body.reorder_level,
                    body.reorder_quantity,
                ),
            )
            product_id = cur.lastrowid

            conn.execute(
                """
                -- Initialize stock on hand to 0 for the newly created product
                INSERT INTO stock (product_id, quantity_on_hand)
                VALUES (?, 0);
                """,
                (product_id,),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"product_id": product_id, "sku": body.sku}


@router.get("/stock")
def list_stock():
    """List stock levels for all active products, putting low-stock items first."""
    with get_db() as conn:
        rows = conn.execute(
            """
            -- List stock levels for active products ordered by reorder priority
            SELECT
                p.product_id,
                p.sku,
                p.name,
                s.quantity_on_hand,
                p.reorder_level,
                CASE WHEN s.quantity_on_hand <= p.reorder_level THEN 1 ELSE 0 END AS needs_reorder,
                s.last_updated
            FROM product p
            INNER JOIN stock s ON s.product_id = p.product_id
            WHERE p.is_active = 1
            ORDER BY needs_reorder DESC, p.name ASC;
            """
        ).fetchall()
    return [dict(r) for r in rows]

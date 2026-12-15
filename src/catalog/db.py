"""Database access for the marketplace catalog."""

import os
from pathlib import Path

import psycopg

DEFAULT_URL = "postgresql://fashion:fashion@localhost:5432/fashion"
SCHEMA_FILE = Path(__file__).with_name("schema.sql")

PRODUCT_COLUMNS = (
    "id", "name", "brand_id", "gender", "item_type", "article_type",
    "color", "usage", "season", "price_egp", "in_stock", "image_path",
)


def connect(url=None):
    """Open a connection. Uses url, else DATABASE_URL, else the docker compose database."""
    url = url or os.environ.get("DATABASE_URL") or DEFAULT_URL
    return psycopg.connect(url)


def init_schema(conn):
    """Create the tables if they don't exist. Safe to run many times."""
    with conn.cursor() as cur:
        cur.execute(SCHEMA_FILE.read_text(encoding="utf-8"))
    conn.commit()


def upsert_products(conn, products):
    """Insert products, or update them if the id already exists.

    products is a list of product dicts. Brands that don't exist yet are created.
    Returns the number of products processed.
    """
    products = list(products)
    if not products:
        return 0

    with conn.cursor() as cur:
        # 1. Create the brands we haven't seen.
        names = sorted({p["brand"] for p in products})
        cur.executemany(
            "INSERT INTO brands (name) VALUES (%s) ON CONFLICT (name) DO NOTHING",
            [(n,) for n in names],
        )

        # 2. Find the id of each brand.
        cur.execute("SELECT name, id FROM brands WHERE name = ANY(%s)", (names,))
        brand_ids = dict(cur.fetchall())

        # 3. Insert each product, or update it if it already exists.
        rows = [
            (
                p["id"], p["name"], brand_ids[p["brand"]], p["gender"],
                p["item_type"], p["article_type"], p["color"], p.get("usage"),
                p.get("season"), p["price_egp"], p.get("in_stock", True),
                p.get("image_path"),
            )
            for p in products
        ]
        cur.executemany(
            """
            INSERT INTO products (id, name, brand_id, gender, item_type, article_type,
                                  color, usage, season, price_egp, in_stock, image_path)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO UPDATE SET
                name = EXCLUDED.name,
                brand_id = EXCLUDED.brand_id,
                gender = EXCLUDED.gender,
                item_type = EXCLUDED.item_type,
                article_type = EXCLUDED.article_type,
                color = EXCLUDED.color,
                usage = EXCLUDED.usage,
                season = EXCLUDED.season,
                price_egp = EXCLUDED.price_egp,
                in_stock = EXCLUDED.in_stock,
                image_path = EXCLUDED.image_path
            """,
            rows,
        )
    conn.commit()
    return len(rows)
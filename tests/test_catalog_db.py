"""Database tests. They run only when TEST_DATABASE_URL is set."""

import os
import unittest

from catalog import db

TEST_URL = os.environ.get("TEST_DATABASE_URL")


def make_products():
    return [
        {"id": i, "name": f"Test Item {i}", "brand": "Demo Brand", "gender": "Men",
         "item_type": "tops", "article_type": "Shirts", "color": "Blue",
         "usage": None, "season": None, "price_egp": 500 + i,
         "in_stock": True, "image_path": None}
        for i in (1, 2, 3)
    ]


@unittest.skipUnless(TEST_URL, "TEST_DATABASE_URL is not set")
class CatalogDbTests(unittest.TestCase):
    def setUp(self):
        # Safety: refuse to run against the real database.
        if not TEST_URL.rstrip("/").endswith("fashion_test"):
            self.fail("TEST_DATABASE_URL must point to the fashion_test database")
        self.conn = db.connect(TEST_URL)
        with self.conn.cursor() as cur:
            cur.execute("DROP TABLE IF EXISTS products, brands CASCADE")
        self.conn.commit()

    def tearDown(self):
        self.conn.close()

    def count(self, table):
        return self.conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]

    def test_init_schema_twice(self):
        db.init_schema(self.conn)
        db.init_schema(self.conn)  # must not fail
        self.assertEqual(self.count("products"), 0)

    def test_upsert_same_products_twice_keeps_three_rows(self):
        db.init_schema(self.conn)
        db.upsert_products(self.conn, make_products())
        db.upsert_products(self.conn, make_products())
        self.assertEqual(self.count("products"), 3)
        self.assertEqual(self.count("brands"), 1)


if __name__ == "__main__":
    unittest.main()
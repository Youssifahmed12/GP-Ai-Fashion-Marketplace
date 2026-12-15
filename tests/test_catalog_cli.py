"""Tests for the catalog command line. No database needed: db is replaced by fakes."""
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

from catalog import cli

FIXTURE = Path(__file__).parent / "fixtures" / "kaggle"


def fake_upsert(conn, products):
    """Stands in for db.upsert_products: just counts."""
    return len(products)


class LoadProductsTest(unittest.TestCase):
    def test_saves_in_batches_of_500(self):
        products = [{"id": i} for i in range(1203)]
        with mock.patch("catalog.cli.db.upsert_products", side_effect=fake_upsert) as upsert, \
                redirect_stdout(StringIO()):
            total = cli.load_products(conn=None, products=iter(products))
        self.assertEqual(total, 1203)
        sizes = [len(call.args[1]) for call in upsert.call_args_list]
        self.assertEqual(sizes, [500, 500, 203])

    def test_nothing_to_load(self):
        with mock.patch("catalog.cli.db.upsert_products") as upsert, redirect_stdout(StringIO()):
            self.assertEqual(cli.load_products(None, []), 0)
        upsert.assert_not_called()


class LoadCommandTest(unittest.TestCase):
    def run_load(self, *extra):
        args = cli.build_parser().parse_args(["load", "--kaggle", str(FIXTURE), *extra])
        with mock.patch("catalog.cli.db.connect") as connect, \
                mock.patch("catalog.cli.db.upsert_products", side_effect=fake_upsert) as upsert, \
                redirect_stdout(StringIO()) as out:
            args.func(args)
        saved = [p for call in upsert.call_args_list for p in call.args[1]]
        return saved, out.getvalue(), connect

    def test_loads_every_fixture_product(self):
        saved, out, connect = self.run_load()
        self.assertEqual(sorted(p["id"] for p in saved), [101, 102, 103, 104, 107])
        self.assertIn("Done: 5 products", out)
        connect.assert_called_once()

    def test_limit(self):
        saved, out, _ = self.run_load("--limit", "2")
        self.assertEqual(len(saved), 2)
        self.assertIn("Done: 2 products", out)

    def test_kaggle_folder_is_required(self):
        with redirect_stdout(StringIO()), mock.patch("sys.stderr", StringIO()):
            with self.assertRaises(SystemExit):
                cli.build_parser().parse_args(["load"])


if __name__ == "__main__":
    unittest.main()

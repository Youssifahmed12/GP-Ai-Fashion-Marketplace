"""Command line for the catalog: python -m catalog.cli <command>."""

import argparse
from itertools import islice

from catalog import db, kaggle

BATCH_SIZE = 500


def cmd_init_db(args):
    """Create the tables"""
    with db.connect() as conn:
        db.init_schema(conn)
    print("Database ready: tables brands and products exist.")


def load_products(conn, products, batch_size=BATCH_SIZE):
    """Save products to the database in batches. Returns how many were saved.

    Saving 500 at a time is much faster than one by one, and progress is
    printed after each batch so a long load shows it is still working.
    """
    total = 0
    products = iter(products)
    while True:
        batch = list(islice(products, batch_size))   # the next 500 (or fewer)
        if not batch:
            break
        total += db.upsert_products(conn, batch)
        print(f"Loaded {total} products...", flush=True)
    return total


def cmd_load(args):
    """Load the Kaggle products into the database."""
    products = kaggle.read_styles(args.kaggle)
    if args.limit:
        products = islice(products, args.limit)       # only the first N
    with db.connect() as conn:
        total = load_products(conn, products)
    print(f"Done: {total} products in the catalog.")


def build_parser():
    parser = argparse.ArgumentParser(prog="catalog", description="Marketplace catalog tools")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-db", help="create the tables if they don't exist")
    p_init.set_defaults(func=cmd_init_db)

    p_load = sub.add_parser("load", help="load products into the database")
    p_load.add_argument("--kaggle", required=True, metavar="FOLDER",
                        help="the Kaggle folder that contains styles.csv and images/")
    p_load.add_argument("--limit", type=int, metavar="N",
                        help="load only the first N products (for a quick try)")
    p_load.set_defaults(func=cmd_load)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()

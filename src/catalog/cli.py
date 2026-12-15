"""Command line for the catalog: python -m catalog.cli <command>."""

import argparse

from catalog import db


def cmd_init_db(args):
    """Create the tables"""
    with db.connect() as conn:
        db.init_schema(conn)
    print("Database ready: tables brands and products exist.")


def build_parser():
    parser = argparse.ArgumentParser(prog="catalog", description="Marketplace catalog tools")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-db", help="create the tables if they don't exist")
    p_init.set_defaults(func=cmd_init_db)

    # Sandy adds the "load" command here, in the same style.
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
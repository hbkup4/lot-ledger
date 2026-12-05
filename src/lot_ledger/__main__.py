"""Print FIFO open lots, closed lots, and realized gain. No order is sent."""

import argparse
import sys

from lot_ledger.ledger import load_csv, post, report


def main(argv=None):
    parser = argparse.ArgumentParser(description="FIFO stock lot ledger. Does not send an order.")
    parser.add_argument("fills", help="CSV with date, symbol, side, quantity, price, and optional commission")
    args = parser.parse_args(argv)
    try:
        result = post(load_csv(args.fills))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(report(result), end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

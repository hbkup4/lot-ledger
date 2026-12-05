import subprocess
import sys
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from lot_ledger import load_csv, post, report
from lot_ledger.ledger import Fill


ROOT = Path(__file__).parents[1]
SAMPLE = ROOT / "examples" / "fills.csv"


class LedgerTests(unittest.TestCase):
    def test_sample_file_matches_fifo_with_commission(self):
        result = post(load_csv(SAMPLE))
        self.assertEqual(len(result.open_lots), 2)
        spy_old, spy_new = result.open_lots
        self.assertEqual(spy_old.symbol, "SPY")
        self.assertEqual(spy_old.quantity, Decimal(6))
        self.assertEqual(spy_old.cost, Decimal(3006))
        self.assertEqual(spy_new.quantity, Decimal(5))
        self.assertEqual(spy_new.cost, Decimal(2550))
        self.assertEqual(result.realized("SPY"), Decimal(72))
        self.assertEqual(result.realized("QQQ"), Decimal(40))
        self.assertEqual(result.realized(), Decimal(112))
        text = report(result)
        self.assertIn("January 15, 2026", text)
        self.assertIn("March 2, 2026", text)
        self.assertIn("72.00", text)
        self.assertIn("112.00", text)

    def test_sell_crosses_two_lots(self):
        day = datetime(2026, 5, 1)
        later = datetime(2026, 6, 1)
        fills = [
            Fill(day, "IWM", "buy", Decimal(10), Decimal(100), Decimal(0)),
            Fill(day, "IWM", "buy", Decimal(10), Decimal(110), Decimal(0)),
            Fill(later, "IWM", "sell", Decimal(15), Decimal(120), Decimal(0)),
        ]
        result = post(fills)
        self.assertEqual(len(result.closed), 2)
        self.assertEqual(result.closed[0].quantity, Decimal(10))
        self.assertEqual(result.closed[0].cost, Decimal(1000))
        self.assertEqual(result.closed[1].quantity, Decimal(5))
        self.assertEqual(result.closed[1].cost, Decimal(550))
        self.assertEqual(result.realized(), Decimal(250))
        self.assertEqual(result.open_lots[0].quantity, Decimal(5))
        self.assertEqual(result.open_lots[0].cost, Decimal(550))

    def test_same_day_order_follows_the_file(self):
        day = datetime(2026, 7, 1)
        fills = [
            Fill(day, "DIA", "sell", Decimal(1), Decimal(400), Decimal(0)),
            Fill(day, "DIA", "buy", Decimal(1), Decimal(390), Decimal(0)),
        ]
        with self.assertRaises(ValueError):
            post(fills)

    def test_oversell_names_the_symbol(self):
        day = datetime(2026, 8, 1)
        fills = [Fill(day, "SPY", "buy", Decimal(1), Decimal(500), Decimal(0))]
        fills.append(Fill(datetime(2026, 8, 2), "SPY", "sell", Decimal(2), Decimal(510), Decimal(0)))
        with self.assertRaisesRegex(ValueError, "SPY"):
            post(fills)

    def test_bad_side_names_the_line(self):
        path = ROOT / "examples" / "bad-side.csv"
        path.write_text("date,symbol,side,quantity,price\n2026-01-15,SPY,short,1,500\n", encoding="utf-8")
        try:
            with self.assertRaisesRegex(ValueError, "line 2"):
                load_csv(path)
        finally:
            path.unlink()

    def test_cli_prints_the_sample_total(self):
        completed = subprocess.run(
            [sys.executable, "-m", "lot_ledger", str(SAMPLE)],
            cwd=ROOT,
            env={**dict(**{k: v for k, v in __import__("os").environ.items()}), "PYTHONPATH": str(ROOT / "src")},
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertTrue(completed.stdout.rstrip().endswith("112.00"))


if __name__ == "__main__":
    unittest.main()

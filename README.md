# lot-ledger

Turns a fills file into open lots, closed lots, and realized gain. Sells match the oldest open shares first. A buy commission is added to that lot's cost. A sell commission is taken out of the proceeds. When a sell covers only part of a lot, cost and proceeds move with the shares.

This program does not connect to a broker and does not send an order. It does not apply wash-sale rules, short sales, splits, or dividends.

## Fills file

The header is `date,symbol,side,quantity,price`. `commission` is optional. Dates in the file are year-month-day. `side` is `buy` or `sell`. Rows on the same day are read from top to bottom, so a sell does not see a buy written later that day.

`examples/fills.csv` is a made-up book:

| Fill | What it is |
| --- | --- |
| January 15, 2026 | Buy 10 SPY at $500, commission $10 |
| January 20, 2026 | Buy 2 QQQ at $450 |
| February 2, 2026 | Buy 5 SPY at $510 |
| March 2, 2026 | Sell 4 SPY at $520, commission $4 |
| April 1, 2026 | Sell 2 QQQ at $470 |

The March sale takes 4 of the January SPY shares. Cost removed is $2,004. Proceeds are $2,076. Realized gain on that lot is $72. The April QQQ sale realizes $40. The book total is $112. Six SPY shares from January and all five February shares stay open.

## Run

Python 3.11 or newer.

```
PYTHONPATH=src python -m lot_ledger examples/fills.csv
```

## Tests

```
PYTHONPATH=src python -m unittest discover -s tests
```

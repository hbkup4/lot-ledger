"""Match sells to the oldest open lots and report realized gain."""

import csv
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from pathlib import Path


def us_date(day):
    return f"{day.strftime('%B')} {day.day}, {day.year}"


def _decimal(name, raw, line_no):
    try:
        number = Decimal(raw)
    except Exception as exc:
        raise ValueError(f"line {line_no}: {name} must be a number") from exc
    if number < 0:
        raise ValueError(f"line {line_no}: {name} must be zero or positive")
    return number


@dataclass(frozen=True)
class Fill:
    when: datetime
    symbol: str
    side: str
    quantity: Decimal
    price: Decimal
    commission: Decimal


@dataclass
class OpenLot:
    symbol: str
    opened: datetime
    quantity: Decimal
    cost: Decimal


@dataclass(frozen=True)
class ClosedLot:
    symbol: str
    opened: datetime
    closed: datetime
    quantity: Decimal
    cost: Decimal
    proceeds: Decimal

    @property
    def pnl(self):
        return self.proceeds - self.cost


@dataclass(frozen=True)
class LedgerResult:
    open_lots: list
    closed: list

    def realized(self, symbol=None):
        lots = self.closed if symbol is None else [lot for lot in self.closed if lot.symbol == symbol]
        return sum((lot.pnl for lot in lots), Decimal(0))


def load_csv(path):
    fills = []
    with Path(path).open(newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("fills file needs a header row")
        fields = [name.strip().lower() for name in reader.fieldnames]
        reader.fieldnames = fields
        required = {"date", "symbol", "side", "quantity", "price"}
        missing = required - set(fields)
        if missing:
            raise ValueError("fills file is missing " + ", ".join(sorted(missing)))
        for line_no, row in enumerate(reader, start=2):
            if row is None or not any((value or "").strip() for value in row.values()):
                continue
            try:
                when = datetime.strptime(row["date"].strip(), "%Y-%m-%d")
            except ValueError as exc:
                raise ValueError(f"line {line_no}: date must be YYYY-MM-DD") from exc
            symbol = row["symbol"].strip().upper()
            if not symbol:
                raise ValueError(f"line {line_no}: symbol is empty")
            side = row["side"].strip().lower()
            if side not in {"buy", "sell"}:
                raise ValueError(f"line {line_no}: side must be buy or sell")
            quantity = _decimal("quantity", row["quantity"].strip(), line_no)
            if quantity == 0:
                raise ValueError(f"line {line_no}: quantity must be greater than 0")
            price = _decimal("price", row["price"].strip(), line_no)
            commission_raw = (row.get("commission") or "").strip()
            commission = _decimal("commission", commission_raw or "0", line_no)
            fills.append(Fill(when, symbol, side, quantity, price, commission))
    return fills


def post(fills):
    ordered = [fill for _, fill in sorted(enumerate(fills), key=lambda item: (item[1].when, item[0]))]
    open_lots = []
    closed = []
    for fill in ordered:
        if fill.side == "buy":
            open_lots.append(
                OpenLot(
                    symbol=fill.symbol,
                    opened=fill.when,
                    quantity=fill.quantity,
                    cost=fill.quantity * fill.price + fill.commission,
                )
            )
            continue
        available = sum(
            (lot.quantity for lot in open_lots if lot.symbol == fill.symbol),
            Decimal(0),
        )
        if fill.quantity > available:
            raise ValueError(
                f"sell of {fill.quantity} {fill.symbol} on {us_date(fill.when)} "
                f"exceeds the open quantity {available}"
            )
        need = fill.quantity
        proceeds_total = fill.quantity * fill.price - fill.commission
        pieces = []
        for lot in open_lots:
            if need == 0:
                break
            if lot.symbol != fill.symbol or lot.quantity == 0:
                continue
            take = min(lot.quantity, need)
            cost = lot.cost * take / lot.quantity
            lot.quantity -= take
            lot.cost -= cost
            need -= take
            pieces.append((lot.opened, take, cost))
        allocated = Decimal(0)
        for index, (opened, take, cost) in enumerate(pieces):
            if index == len(pieces) - 1:
                proceeds = proceeds_total - allocated
            else:
                proceeds = proceeds_total * take / fill.quantity
                allocated += proceeds
            closed.append(
                ClosedLot(
                    symbol=fill.symbol,
                    opened=opened,
                    closed=fill.when,
                    quantity=take,
                    cost=cost,
                    proceeds=proceeds,
                )
            )
        open_lots = [lot for lot in open_lots if lot.quantity != 0]
    return LedgerResult(open_lots=open_lots, closed=closed)


def _qty(number):
    integral = number.to_integral_value()
    if number == integral:
        return f"{int(integral)}"
    return format(number.normalize(), "f")


def _money(number):
    return f"{number.quantize(Decimal('0.01')):,.2f}"


def report(result):
    lines = ["Open lots", f"{'opened':<20} {'symbol':<8} {'qty':>8} {'cost':>12}"]
    if not result.open_lots:
        lines.append("(none)")
    for lot in result.open_lots:
        lines.append(f"{us_date(lot.opened):<20} {lot.symbol:<8} {_qty(lot.quantity):>8} {_money(lot.cost):>12}")
    lines.append("")
    lines.append("Closed lots")
    lines.append(
        f"{'opened':<20} {'closed':<20} {'symbol':<8} {'qty':>8} {'cost':>12} {'proceeds':>12} {'pnl':>12}"
    )
    if not result.closed:
        lines.append("(none)")
    for lot in result.closed:
        lines.append(
            f"{us_date(lot.opened):<20} {us_date(lot.closed):<20} {lot.symbol:<8} "
            f"{_qty(lot.quantity):>8} {_money(lot.cost):>12} {_money(lot.proceeds):>12} {_money(lot.pnl):>12}"
        )
    lines.append("")
    lines.append("Realized P&L")
    symbols = sorted({lot.symbol for lot in result.closed})
    if not symbols:
        lines.append("(none)")
    for symbol in symbols:
        lines.append(f"{symbol:<8} {_money(result.realized(symbol)):>12}")
    lines.append(f"{'total':<8} {_money(result.realized()):>12}")
    return "\n".join(lines) + "\n"

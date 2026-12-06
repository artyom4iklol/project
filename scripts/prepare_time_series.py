"""Apply source-frequency series to existing chart specifications."""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def data_rows(relative):
    with (ROOT / relative).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def apply_time_series(specs):
    by_number = {int(s["slug"][:2]): s for s in specs.values()}
    changed = set()

    def patch(n, period, rows, note, step, subtitle, **extra):
        spec = by_number[n]
        spec["columns"][0] = period
        spec.update(rows=rows, note=note, tickEvery=step, subtitle=subtitle, **extra)
        changed.add(spec["slug"])

    futures = data_rows("data/derived/exchange_fx_futures.csv")
    for n, measure, title in ((25, "U", "Средний дневной номинал за квартал"),
                              (26, "A", "Номинал на конец квартала")):
        rows = sorted([r["quarter"], float(r["usd_bn"])] for r in futures
                      if r["bis_measure"] == measure and r["bis_currency"] == "TO1")
        patch(n, "Квартал", rows, "I квартал 2008 г. – II квартал 2026 г.", 12,
              title + ", млрд долл. США")

    reserves = data_rows("data/raw/china_safe_monthly_reserves.csv")
    amounts = (
        (32, lambda r: float(r["fx_usd_100m"]) / 10000, "трлн долл. США", 2.8, 3.6),
        (33, lambda r: float(r["gold_10000_troy_oz"]) / 100, "млн тройских унций", 55, 80),
        (34, lambda r: float(r["gold_usd_100m"]) / 10, "млрд долл. США", 0, None),
        (35, lambda r: 100 * float(r["gold_usd_100m"]) / float(r["total_usd_100m"]), "%", 0, None),
    )
    for n, amount, unit, lower, upper in amounts:
        patch(n, "Месяц", [[r["month"], round(amount(r), 7)] for r in reserves],
              "Знаменатель: совокупные официальные резервные активы." if n == 35 else "", 12,
              f"На конец месяца, январь 2018 г. – октябрь 2026 г. · {unit}",
              source="SAFE, Official Reserve Assets.", yMin=lower, yMax=upper)

    banks = data_rows("data/raw/china_safe_banking_usd_quarterly.csv")
    amounts, shares = [], []
    for r in banks:
        assets, liabilities = float(r["usd_assets_bn"]), float(r["usd_liabilities_bn"])
        amounts.append([r["quarter"], assets, liabilities])
        shares.append([r["quarter"], round(100 * assets / float(r["total_assets_usd_bn"]), 7),
                       round(100 * liabilities / float(r["total_liabilities_usd_bn"]), 7)])
    patch(42, "Квартал", shares, "Доли рассчитаны отдельно от общих внешних активов и обязательств.", 8,
          "На конец квартала, 2015–2026 гг., %")
    patch(54, "Квартал", amounts, "Номиналы инструментов, выраженных в долларах США.", 8,
          "На конец квартала, 2015–2026 гг., млрд долл. США")
    return changed

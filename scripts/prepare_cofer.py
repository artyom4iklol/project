"""Build the world reserve series from the IMF's full quarterly COFER export."""
import csv
import gzip
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = "МВФ, COFER, выпуск от 30 сентября 2026 г."
NAMED = ("USD", "EUR", "JPY", "GBP", "CHF", "AUD", "CAD", "CNY")
CURRENCIES = (*NAMED, "OTHC")
FIRST_QUARTER = {"AUD": "2012-Q4", "CAD": "2012-Q4", "CNY": "2016-Q4"}


def load_world():
    path = ROOT / "data/raw/imf_cofer_2026q2.csv.gz"
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as f:
        series = {row["SERIES_CODE"]: row for row in csv.DictReader(f)}
    total = series["G001.TFXRA.CI_T.NV_USD.Q"]
    if total["SCALE"] != "Millions":
        raise ValueError("Unexpected COFER scale")

    periods = [f"{y}-Q{q}" for y in range(2000, 2027) for q in range(1, 5)
               if f"{y}-Q{q}" <= "2026-Q2"]
    rows = {}
    for period in periods:
        amounts, shares = {}, {}
        total_usd_m = float(total[period])
        for currency in CURRENCIES:
            key = f"G001.AFXRA.CI_{currency}"
            nominal = series[f"{key}.NV_USD.Q"]
            share = series[f"{key}.SHRO_PT.Q"]
            if nominal["SCALE"] != "Millions" or share["UNIT"] != "Percent":
                raise ValueError(f"Unexpected COFER units: {key}")
            if period < FIRST_QUARTER.get(currency, periods[0]):
                if nominal[period] or share[period]:
                    raise ValueError(f"Unexpected early observation: {currency}, {period}")
                amounts[currency] = shares[currency] = None
                continue
            amount, percent = float(nominal[period]), float(share[period])
            if not math.isclose(percent, 100 * amount / total_usd_m, abs_tol=0.00002):
                raise ValueError(f"Inconsistent share: {currency}, {period}")
            amounts[currency] = round(amount / 1000, 8)
            shares[currency] = round(percent, 8)
        if not math.isclose(sum(x for x in shares.values() if x is not None), 100, abs_tol=0.00003):
            raise ValueError(f"COFER shares do not sum to 100: {period}")
        rows[period] = (round(total_usd_m / 1000, 8), amounts, shares)
    return rows


def apply_cofer(specs, write_rows):
    world = load_world()
    derived = ROOT / "data/derived"
    write_rows(
        derived / "cofer_world_quarterly.csv",
        ["quarter", "total_usd_bn", *[c + "_usd_bn" for c in CURRENCIES],
         *[c + "_pct" for c in CURRENCIES]],
        ([period, total, *amounts.values(), *shares.values()]
         for period, (total, amounts, shares) in world.items()),
    )
    changed = set()
    by_number = {int(spec["slug"][:2]): spec for spec in specs.values()}

    def patch(number, **fields):
        spec = by_number[number]
        spec.update(source=SOURCE, **fields)
        changed.add(spec["slug"])

    major = ("USD", "EUR", "JPY", "GBP")
    alternatives = ("JPY", "GBP", "CNY", "CAD", "AUD", "CHF", "OTHC")
    long_subtitle = "На конец квартала, 2000–2026 гг."
    patch(1, columns=["Квартал", "USD"], subtitle=long_subtitle + ", %",
          rows=[[t, s["USD"]] for t, (_, _, s) in world.items()],
          yMin=50, yMax=75, tickEvery=16,
          note="Пересчитанный ряд МВФ. Последнее наблюдение: II квартал 2026 г.")
    patch(2, columns=["Квартал", *major, "Прочие валюты"], kind="stacked-area",
          subtitle=long_subtitle + ", % валютных резервов", tickEvery=16,
          rows=[[t, *[s[c] for c in major], round(100 - sum(s[c] for c in major), 8)]
                for t, (_, _, s) in world.items()],
          note="Прочие валюты включают все позиции за пределами USD, EUR, JPY и GBP.")
    patch(3, columns=["Квартал", *alternatives[:-1], "Другие валюты"],
          title="Резервные валюты с долями ниже 10%",
          subtitle="На конец квартала, 2016–2026 гг., %",
          tickEvery=8, yMax=8,
          palette=["#82568E", "#385F87", "#AD384D", "#177D71", "#875D31", "#596A71", "#C17719"],
          rows=[[t, *[s[c] for c in alternatives]] for t, (_, _, s) in world.items() if t >= "2016-Q4"],
          note="С IV квартала 2016 г. МВФ выделяет CNY. «Другие валюты» — остаток в классификации МВФ.")
    patch(4, columns=["Квартал", "Все валюты", "USD", "EUR"],
          title="Как менялся объём мировых валютных резервов",
          subtitle=long_subtitle + ", трлн долл. США", tickEvery=16,
          palette=["#6D7788", "#184E83", "#007D78"],
          rows=[[t, round(total / 1000, 8), round(a["USD"] / 1000, 8), round(a["EUR"] / 1000, 8)]
                for t, (total, a, _) in world.items()])
    patch(7, rows=[[c, world["2026-Q1"][2][c], world["2026-Q2"][2][c]] for c in ("USD", "EUR", "JPY", "CNY")],
          note="Показаны изменения по четырём выбранным валютам.", decimals=2,
          palette=["#8297AB", "#184E83"])

    hhi = []
    for t, (_, _, shares) in world.items():
        if t < "2012-Q4":
            continue
        known = [shares[c] for c in NAMED[:-1]]
        lower = sum(s ** 2 for s in known)
        upper = lower + (100 - sum(known)) ** 2
        hhi.append([t, round(lower, 6), round(upper, 6)])
    write_rows(derived / "cofer_grouped_hhi.csv",
               ["quarter", "lower_bound_fixed_groups", "upper_bound_fixed_groups"], hhi)
    patch(55, kind="range-line", columns=["Квартал", "Нижняя граница", "Верхняя граница"], rows=hhi,
          subtitle="Границы индекса на конец квартала, 2012–2026 гг., пункты HHI",
          tickEvery=8, palette=["#184E83", "#507D9C"],
          note="Семь валют выделены на всём интервале. В остаток входят юань и прочие валюты.")
    return changed

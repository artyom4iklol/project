"""Build reusable tables and 12 viiiz2 chart specifications for the China case."""
import argparse
import csv
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DERIVED = ROOT / "data" / "derived"
FIGURES = ROOT / "figures"
INSTRUMENTS = {
    "A": "Все инструменты",
    "B": "Спот",
    "E": "Форварды",
    "H": "Валютные свопы",
    "I": "Кросс-валютные свопы",
    "R": "Опционы",
    "Z": "Прочие",
}
AREAS = {"5J": ("world", "C"), "CN": ("mainland_china", "B"), "HK": ("hong_kong", "B")}
CURRENCIES = {
    ("TO1", "TO1"): "all",
    ("USD", "TO1"): "usd",
    ("CNY", "TO1"): "cny",
    ("USD", "CNY"): "usdcny",
}
INSTRUMENT_FILTERS = {
    "DER_RISK": "B",
    "DER_SECTOR_CPY": "A",
    "DER_CPC": "5J",
    "DER_ISSUE_MAT": "A",
    "DER_RATING": "A",
    "DER_EX_METHOD": "3",
}


def read_rows(filename):
    with (RAW / filename).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_rows(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def pct(numerator, denominator):
    return round(100 * numerator / denominator, 8) if numerator is not None and denominator else None


def bis_turnover():
    amounts = {}
    with ZipFile(RAW / "WS_DER_OTC_TOV_csv_col.zip") as archive:
        with archive.open(archive.namelist()[0]) as compressed:
            rows = csv.DictReader(io.TextIOWrapper(compressed, encoding="utf-8-sig", newline=""))
            currency_columns = [
                column for column in rows.fieldnames if column.startswith("DER_CURR") and ":" not in column
            ]
            if len(currency_columns) != 2:
                raise ValueError(f"Unexpected BIS currency columns: {currency_columns}")
            for row in rows:
                area = AREAS.get(row["DER_REP_CTY"])
                instrument = row["DER_INSTR"]
                currency = CURRENCIES.get(tuple(row[column] for column in currency_columns))
                if not (area and currency and instrument in INSTRUMENTS and row["DER_BASIS"] == area[1]):
                    continue
                if any(row[column] != value for column, value in INSTRUMENT_FILTERS.items()):
                    continue
                series = amounts.setdefault((area[0], instrument), {})
                for year in range(1995, 2026, 3):
                    raw = row.get(str(year))
                    if raw in (None, "") or not math.isfinite(float(raw)):
                        continue
                    observation = series.setdefault(year, {})
                    if currency in observation:
                        raise ValueError(f"Duplicate BIS observation: {area[0]} {instrument} {year} {currency}")
                    observation[currency] = round(float(raw) / 1000, 8)
    return amounts


def make_chart(slug, title, subtitle, source, columns, rows, *,
               kind="line", note="", y_min=None, y_max=None, palette=()):
    return {
        "slug": slug, "title": title, "subtitle": subtitle, "source": source,
        "note": note, "kind": kind, "columns": columns, "rows": rows,
        "yMin": y_min, "yMax": y_max, "palette": list(palette),
    }


def build():
    reserves = {}
    for row in read_rows("china_safe_monthly_reserves.csv"):
        fx = round(float(row["fx_usd_100m"]) / 10, 3)
        gold = round(float(row["gold_usd_100m"]) / 10, 3)
        ounces = float(row["gold_10000_troy_oz"]) / 100
        total = round(float(row["total_usd_100m"]) / 10, 3)
        reserves[row["month"]] = (fx, total, gold, ounces, round(ounces * 31.1034768, 8),
                                  pct(gold, total), round(1000 * gold / ounces, 8))
    write_rows(DERIVED / "china_reserves.csv",
               ["month", "fx_usd_bn", "total_official_usd_bn", "gold_usd_bn", "gold_m_troy_oz",
                "gold_tonnes", "gold_share_pct", "implied_gold_usd_per_oz"],
               ([date, *values] for date, values in reserves.items()))

    before, after = reserves["2025-12"], reserves["2026-10"]
    quantity_effect = (after[3] - before[3]) * before[6] / 1000
    price_effect = after[3] * (after[6] - before[6]) / 1000
    change = after[2] - before[2]
    if not math.isclose(quantity_effect + price_effect, change, abs_tol=1e-8):
        raise ValueError("Gold decomposition does not reconcile")
    write_rows(DERIVED / "china_gold_decomposition.csv",
               ["from_month", "to_month", "quantity_effect_usd_bn", "price_effect_usd_bn", "change_usd_bn"],
               [["2025-12", "2026-10", round(quantity_effect, 8), round(price_effect, 8), round(change, 8)]])

    turnover = bis_turnover()
    observations = []
    for (area, instrument), years in turnover.items():
        for year, values in years.items():
            all_fx, usd, cny, pair = (values.get(currency) for currency in CURRENCIES.values())
            if pair is not None and (cny is not None and pair > cny + 1e-8):
                raise ValueError(f"USD/CNY exceeds CNY turnover: {area} {year} {instrument}")
            observations.append([area, year, instrument, INSTRUMENTS[instrument], all_fx, usd, cny, pair,
                                 pct(usd, all_fx), pct(cny, all_fx), pct(pair, cny)])
    write_rows(DERIVED / "china_bis_otc.csv",
               ["reporting_area", "survey_year", "bis_instrument", "instrument",
                "all_fx_usd_bn_day", "usd_usd_bn_day", "cny_usd_bn_day", "usd_cny_usd_bn_day",
                "usd_share_of_all_fx_pct", "cny_share_of_all_fx_pct", "usd_cny_share_of_cny_pct"],
               sorted(observations, key=lambda row: (row[0], row[1], row[2])))

    def measure(area, instrument, year, currency):
        return turnover.get((area, instrument), {}).get(year, {}).get(currency)

    fx_years = read_rows("china_safe_annual_fx_reserves.csv")
    sample = [(date[:4] if date.endswith("-12") else "окт. 2026", values)
              for date, values in reserves.items() if date.endswith("-12") or date == "2026-10"]
    futures = read_rows("china_hkex_usdcnh_futures.csv")
    banks = {(row["year"], row["side"]): row for row in read_rows("china_safe_external_banking.csv")}
    usd_releases = read_rows("china_safe_usd_disclosures.csv")
    safe = "Источник: SAFE, Official Reserve Assets"
    bis = "Источник: BIS, Triennial Survey, архив от 15.06.2026"
    hkex = "Источник: HKEX, Annual Market Statistics"
    dates = "На конец года и октябрь 2026 г."
    period = "Среднедневной оборот в апреле"
    sample_instruments = ("B", "E", "H", "I", "R")

    specs = [
        make_chart("32_china_fx_reserves", "Валютные резервы Китая",
                   f"{dates}, трлн долл. США", "Источник: SAFE, годовой отчёт за 2025 г., табл. S11, и Official Reserve Assets",
                   ["Дата", "Валютные резервы"],
                   [[r["year"], round(float(r["fx_usd_100m"]) / 10000, 4)] for r in fx_years
                    if int(r["year"]) >= 2008] + [["окт. 2026", round(after[0] / 1000, 4)]],
                   y_min=0, y_max=4),
        make_chart("33_china_gold_volume", "Физический объём золотого резерва Китая",
                   f"{dates}, млн тройских унций", safe, ["Дата", "Монетарное золото"],
                   [[date, values[3]] for date, values in sample],
                   y_min=50, y_max=80, palette=["#C0822C"]),
        make_chart("34_china_gold_value", "Стоимость золотого резерва Китая",
                   f"{dates}, млрд долл. США", safe, ["Дата", "Стоимость золота"],
                   [[date, round(values[2], 3)] for date, values in sample],
                   y_min=0, y_max=350, palette=["#C0822C"]),
        make_chart("35_china_gold_reserve_share", "Доля золота в официальных резервах Китая",
                   f"{dates}, %", safe, ["Дата", "Доля золота"],
                   [[date, round(values[5], 3)] for date, values in sample],
                   note="Знаменатель включает валютные резервы, золото, СДР, позицию в МВФ и прочие активы.",
                   y_min=0, y_max=10, palette=["#C0822C"]),
        make_chart("36_china_gold_price_quantity", "Изменение стоимости золота Китая",
                   "Декабрь 2025 г. — октябрь 2026 г., млрд долл. США", safe, ["Компонент", "Вклад"],
                   [["Изменение объёма", round(quantity_effect, 2)], ["Изменение цены", round(price_effect, 2)],
                    ["Итоговое изменение", round(change, 2)]],
                   kind="bar", note="Прирост объёма оценён по начальной цене. Эффект цены рассчитан при конечном объёме.",
                   y_min=-40, y_max=25, palette=["#C0822C"]),
        make_chart("37_china_usd_in_cny_turnover", "Доля пары USD/CNY в обороте юаня",
                   f"{period}, % оборота CNY", bis, ["Год", "В мире", "Материковый Китай", "Гонконг"],
                   [[str(year), *[pct(measure(area, "A", year, "usdcny"), measure(area, "A", year, "cny"))
                     for area, _basis in AREAS.values()]] for year in range(2010, 2026, 3)],
                   note="Мировой показатель — net-net, региональные данные дилеров — net-gross.",
                   y_min=75, y_max=100),
        make_chart("38_china_otc_instrument_volume", "Оборот валютного рынка материкового Китая",
                   f"{period} по инструментам, млрд долл. США", bis, ["Инструмент", "2022", "2025"],
                   [[INSTRUMENTS[c], measure("mainland_china", c, 2022, "all"),
                     measure("mainland_china", c, 2025, "all")] for c in sample_instruments],
                   kind="bar", note="Данные учитывают сделки местных дилеров. Применяется база net-gross.",
                   y_min=0, y_max=160, palette=["#8AA8C8", "#124B91"]),
        make_chart("39_china_otc_usd_share", "Доля сделок с долларом по инструментам",
                   "Материковый Китай, среднедневной оборот в апреле, %", bis, ["Инструмент", "2022", "2025"],
                   [[INSTRUMENTS[c], *[pct(measure("mainland_china", c, y, "usd"),
                     measure("mainland_china", c, y, "all")) for y in (2022, 2025)]] for c in sample_instruments],
                   kind="bar", note="Показатель учитывает участие доллара на любой стороне сделки.",
                   y_min=0, y_max=110, palette=["#8AA8C8", "#124B91"]),
        make_chart("40_china_hkex_usdcnh_volume", "Оборот фьючерсов USD/CNH на HKEX",
                   "За календарный год, млн контрактов", hkex, ["Год", "Оборот"],
                   [[r["year"], int(r["volume_contracts"]) / 1_000_000] for r in futures],
                   kind="bar", note="Стандартный фьючерс на офшорный юань (CNH).",
                   y_min=0, y_max=30),
        make_chart("41_china_hkex_usdcnh_open_interest", "Открытые позиции по фьючерсам USD/CNH",
                   "HKEX, на конец года, тыс. контрактов", hkex, ["Год", "Открытые позиции"],
                   [[r["year"], int(r["period_end_open_interest_contracts"]) / 1000] for r in futures],
                   kind="bar", note="Стандартный фьючерс на офшорный юань (CNH).",
                   y_min=0, y_max=40, palette=["#007E78"]),
        make_chart("42_china_external_banks_usd", "Доллар во внешних позициях банков Китая",
                   "На конец года, % внешних активов и обязательств", "Источник: SAFE, внешние позиции банков",
                   ["Год", "Активы", "Обязательства"],
                   [[year, *[pct(float(banks[year, side]["usd_bn"]), float(banks[year, side]["total_usd_bn"]))
                     for side in ("assets", "liabilities")]] for year in ("2024", "2025")],
                   kind="bar", note="Для каждой стороны баланса используется свой итоговый объём.",
                   y_min=0, y_max=60),
        make_chart("43_china_reserve_usd_disclosures", "Доллар в валютных резервах Китая",
                   "Отдельные раскрытия SAFE, % валютных резервов", "Источник: SAFE, годовые отчёты за 2018 и 2022 гг.",
                   ["Год", "Доля доллара"], [[r["year"], float(r["usd_percent"])] for r in usd_releases],
                   kind="bar", note="Показаны три опубликованных среза. Регулярного ряда валютной структуры нет.",
                   y_min=0, y_max=100),
    ]

    for spec in specs:
        write_rows(FIGURES / "input" / (spec["slug"] + ".csv"), spec["columns"], spec["rows"])
    return specs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--china-only", action="store_true",
                        help="Write a standalone chart catalog for rendering only the China figures")
    args = parser.parse_args()
    specs = build()
    catalog = FIGURES / "charts.json"
    if not args.china_only and catalog.exists():
        slugs = {spec["slug"] for spec in specs}
        specs = [s for s in json.loads(catalog.read_text(encoding="utf-8")) if s["slug"] not in slugs] + specs
    catalog.write_text(json.dumps(specs, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

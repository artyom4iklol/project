"""Build comparable gold-reserve tables and publication figures."""
import argparse
import csv
import gzip
import json
import math
from pathlib import Path

from prepare_time_series import apply_time_series

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DERIVED = ROOT / "data" / "derived"
FIGURES = ROOT / "figures"
BRICS = dict(zip(("Brazil", "China", "India", "Russian Federation", "South Africa"),
                 ("Бразилия", "Китай", "Индия", "Россия", "ЮАР")))
G7 = ("Canada", "France", "Germany", "Italy", "Japan", "United Kingdom", "United States of America")
OZ_PER_TONNE = 1e6 / 31.1034768
WGC = "WGC, Gold Reserves by Country. Квартальные срезы от 6 декабря 2026 г."
COFER = "МВФ, COFER, выпуск от 30 сентября 2026 г."
ECB = "ЕЦБ, The international role of the euro (2026), табл. A1."
BCB = "Banco Central do Brasil, International Reserves Management Report (2026), табл. 2.1."
SAFE = "SAFE, внешние активы и обязательства банковского сектора Китая."
NAVY, TEAL, RED, GOLD, SLATE = "#184E83", "#007D78", "#993644", "#B77513", "#676C78"
COLORS = [TEAL, NAVY, GOLD, RED, SLATE]


def read_rows(name):
    with (RAW / name).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_rows(path, columns, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(columns)
        writer.writerows(rows)


def numeric(text):
    return None if text in ("", "AWAITED") else float(text.replace(",", ""))


def rnd(value):
    return None if value is None else round(value, 6)


def load_wgc():
    full = {}
    with gzip.open(RAW / "wgc_quarterly_snapshots.tsv.gz", "rt", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            q, y = row["period"].split()
            time = y + "-" + q
            data = full.setdefault(time, {})
            country = row["country"]
            if country in data:
                raise ValueError(f"Duplicate observation: {time}, {country}")
            tonnes, value, total, non_gold, share = (
                numeric(row[key]) for key in
                ("gold_tonnes", "gold_usd_m", "total_usd_m", "fx_ex_gold_usd_m", "gold_pct")
            )
            if None not in (total, non_gold, value):
                if not math.isclose(total, non_gold + value, abs_tol=0.021):
                    raise ValueError(f"Reserve identity failed: {time}, {country}")
            pct = 100 * value / total if value is not None and total else None
            if pct is not None and share is not None and abs(share - pct) > 0.024:
                raise ValueError(f"Gold share mismatch: {time}, {country}, {share}, {pct}")
            data[country] = (tonnes, value, total, non_gold, pct)
    assert len(full) == 107 and all(len(d) == 123 for d in full.values())
    return full


def chart(slug, title, subtitle, columns, rows, note, source=WGC, *,
          colors=(NAVY,), kind="line", ymin=0, ymax=None, ticks=None):
    return dict(slug=slug, title=title, subtitle=subtitle, columns=columns,
                rows=rows, source=source, note=note, kind=kind,
                yMin=ymin, yMax=ymax, palette=list(colors), tickEvery=ticks)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, default=FIGURES / "charts.json")
    args = p.parse_args()
    full = load_wgc()
    periods = sorted(full)
    members = (*BRICS, *G7)
    group_periods = [t for t in periods if all(full[t][c][0] is not None for c in members)]
    assert group_periods == periods[:-1] and group_periods[-1] == "2026-Q2"
    universe = sorted(set.intersection(*(
        {c for c, v in full[t].items() if v[0] is not None} for t in group_periods
    )))
    assert len(universe) == 86 and set(members) <= set(universe)

    def index(t, c, metric):
        v, base = full[t][c][metric], full["2013-Q4"][c][metric]
        return rnd(100 * v / base) if v is not None and base else None

    def stock(t, countries):
        return sum(full[t][c][0] for c in countries)

    write_rows(DERIVED / "wgc_balanced_country_universe.csv", ["country"], [(c,) for c in universe])
    write_rows(DERIVED / "wgc_quarterly_brics5_g7.csv",
               ["quarter", "country", "group", "gold_tonnes", "gold_usd_m", "total_usd_m",
                "non_gold_usd_m", "gold_share_pct", "tonnes_index_2013q4", "share_index_2013q4"],
               ([t, c, "BRICS-5" if c in BRICS else "G7", *map(rnd, full[t][c]),
                 index(t, c, 0), index(t, c, 4)] for t in periods for c in members))
    price = {t: full[t][G7[-1]][1] * 1e6 / (full[t][G7[-1]][0] * OZ_PER_TONNE) for t in periods}
    change = {}
    for t0, t1 in zip(periods, periods[1:]):
        q0, q1 = stock(t0, BRICS), stock(t1, BRICS)
        if any(full[t][c][1] is None for t in (t0, t1) for c in BRICS):
            # WGC can report tonnage while withholding all monetary fields.
            measured = None
        else:
            measured = sum(full[t1][c][1] - full[t0][c][1] for c in BRICS) / 1000
        quantity = (q1 - q0) * price[t0] * OZ_PER_TONNE / 1e9
        valuation = q1 * (price[t1] - price[t0]) * OZ_PER_TONNE / 1e9
        if measured is not None and abs(measured - quantity - valuation) > 0.005:
            raise ValueError(f"Gold decomposition differs from WGC by more than $5m: {t1}")
        change[t1] = (q1 - q0, quantity, valuation, measured)
    write_rows(DERIVED / "brics5_gold_quarterly_decomposition.csv",
               ["quarter", "wgc_implied_usd_per_oz", "delta_tonnes", "quantity_effect_usd_bn",
                "price_effect_usd_bn", "delta_published_gold_usd_bn"],
               ([t, rnd(price[t]), *map(rnd, x)] for t, x in change.items()))

    def group_share(t, group):
        return 100 * stock(t, group) / stock(t, universe)

    write_rows(DERIVED / "gold_fixed_groups_quarterly.csv",
               ["quarter", "brics5_tonnes", "g7_tonnes", "universe_86_tonnes",
                "brics5_share_86_pct", "g7_share_86_pct"],
               ([t, rnd(stock(t, BRICS)), rnd(stock(t, G7)), rnd(stock(t, universe)),
                 rnd(group_share(t, BRICS)), rnd(group_share(t, G7))] for t in group_periods))
    fx = {r["period"]: r for r in read_rows("ecb_fx_reserves.csv") if r["measure"] == "share_current_pct"}
    fx_stats = []
    for y in range(2012, 2026):
        r = fx["2025 Q4" if y == 2025 else str(y)]
        known = [float(r[c]) for c in ("USD", "EUR", "JPY", "GBP", "CHF", "AUD", "CAD")]
        lower = sum(s ** 2 for s in known)
        fx_stats.append([str(y), rnd(lower), rnd(lower + (100 - sum(known)) ** 2)])
    write_rows(DERIVED / "cofer_grouped_hhi.csv",
               ["year", "lower_bound_fixed_groups", "upper_bound_fixed_groups"], fx_stats)

    cofer = read_rows("imf_cofer_usd_quarterly.csv")
    brazil = read_rows("brazil_bcb_reserve_allocation.csv")
    banks = read_rows("china_safe_banking_usd_annual.csv")
    bank_pct = [[r["year"], rnd(100 * float(r["usd_assets_bn"]) / float(r["total_assets_usd_bn"])),
                 rnd(100 * float(r["usd_liabilities_bn"]) / float(r["total_liabilities_usd_bn"]))] for r in banks]
    base = {s["slug"]: s for s in json.loads(args.base.read_text(encoding="utf-8"))}
    base["01_usd_reserve_share"] = chart(
        "01_usd_reserve_share", "Доля доллара в мировых валютных резервах",
        "2008–2026 гг., на конец квартала, %", ["Квартал", "USD"],
        [[r["quarter"], float(r["usd_share_percent_calculated"])] for r in cofer],
        "Пересчитанный ряд COFER. Последняя точка: II квартал 2026 г.",
        COFER, ymin=50, ymax=70, ticks=8)
    base["02_reserve_currencies"].update(
        title="Валютная структура мировых резервов",
        subtitle="2012–2025 гг., конец года, % валютных резервов", source=ECB,
        note="Прочие: CNY, AUD, CAD, CHF и остаточная группа.",
        columns=["Год", "USD", "EUR", "JPY", "GBP", "Прочие валюты"],
        palette=[NAVY, TEAL, "#906995", "#628098", "#CCD9E5"])
    base["42_china_external_banks_usd"] = chart(
        "42_china_external_banks_usd", "Доля доллара во внешних позициях банков Китая",
        "2015–2025 гг., конец года, %", ["Год", "Активы", "Обязательства"], bank_pct,
        "Знаменатели: совокупные внешние активы и совокупные внешние обязательства.",
        SAFE, colors=(NAVY, TEAL), ymax=80)
    indexed = "Конец IV квартала 2013 г. = 100"
    idx = periods[periods.index("2013-Q4"):]
    long_date = "2000–2026 гг., на конец квартала"
    columns = ["Квартал", *BRICS.values()]
    def country_rows(times, metric, to_index=False):
        return [[t, *[index(t, c, metric) if to_index else rnd(full[t][c][metric]) for c in BRICS]]
                for t in times]
    local_names = {**BRICS, **dict(zip(G7, (
        "Канада", "Франция", "Германия", "Италия", "Япония", "Великобритания", "США"
    )))}
    latest = group_periods[-1]
    changes_by_country = sorted(
        ((name, full[latest][name][0] - full["2013-Q4"][name][0]) for name in members),
        key=lambda pair: -pair[1],
    )
    additions = [
        chart("44_brics_gold_share", "Доля золота в резервах БРИКС-5",
              long_date + ", %", columns, country_rows(periods, 4),
              "Пропуски показаны разрывами линий.", colors=COLORS, ticks=16),
        chart("45_brics_gold_tonnes", "Физические запасы золота в странах БРИКС-5",
              long_date + ", тонн", columns, country_rows(periods, 0),
              "Национальные запасы по единой статистической базе.", colors=COLORS, ymax=2600, ticks=16),
        chart("46_brics_gold_tonnes_index", "Физические запасы золота в БРИКС-5",
              indexed, columns, country_rows(idx, 0, True),
              "Индекс рассчитан отдельно для каждой страны.", colors=COLORS, ticks=8),
        chart("47_brics_gold_share_index", "Доля золота в резервах БРИКС-5",
              indexed, columns, country_rows(idx, 4, True),
              "Индекс чувствителен к низкой начальной доле. Пропуски сохранены.", colors=COLORS, ticks=8),
        chart("48_brics_gold_stock_change", "Изменение золотого запаса БРИКС-5",
              "2000–2026 гг., к предыдущему кварталу, тонн", ["Квартал", "Увеличение", "Сокращение"],
              [[t, rnd(max(x[0], 0)), rnd(min(x[0], 0))] for t, x in change.items()],
              "Разность опубликованных остатков. Возможны пересмотры и обновления отчётности.",
              colors=(GOLD, RED), kind="stacked-bar", ymin=None, ticks=16),
        chart("49_brics_gold_valuation", "Вклад цены и количества в стоимость золота БРИКС-5",
              "2014–2026 гг., к предыдущему кварталу, млрд долл. США", ["Квартал", "Количество", "Цена"],
              [[t, rnd(x[1]), rnd(x[2])] for t, x in change.items() if t > "2013-Q4"],
              "В IV квартале 2025 г. цена добавила 101,4 млрд, физический объём 3,3 млрд долл. США.",
              colors=(NAVY, GOLD), kind="bar", ymin=None, ticks=8),
        chart("50_brics_gold_share_panel", "Доля БРИКС-5 в запасах золота 86 стран",
              long_date + ", %", ["Квартал", "БРИКС-5"],
              [[t, rnd(group_share(t, BRICS))] for t in group_periods],
              "Постоянная панель стран WGC. Последняя общая дата: II квартал 2026 г.", ticks=16),
        chart("51_brics_g7_gold_tonnes", "Золотые резервы БРИКС-5 и G7",
              long_date + ", тыс. тонн", ["Квартал", "БРИКС-5", "G7"],
              [[t, rnd(stock(t, BRICS) / 1000), rnd(stock(t, G7) / 1000)] for t in group_periods],
              "С 2000 г. запас БРИКС-5 вырос с 1,42 до 5,81 тыс. т. У G7 запас снизился с 18,47 до 17,53 тыс. т.",
              colors=(NAVY, TEAL), ymax=20, ticks=16),
        chart("52_brazil_usd_reserves", "Доля доллара в резервах Бразилии",
              "2016–2025 гг., конец года, %", ["Год", "USD"],
              [[r["year"], float(r["USD"])] for r in brazil],
              "Кассовая база ЦБ Бразилии. Портфель включает золото.", BCB, ymin=65, ymax=95),
        chart("53_brazil_reserve_diversification", "Евро, юань и золото в резервах Бразилии",
              "2016–2025 гг., конец года, %", ["Год", "EUR", "CNY", "Золото"],
              [[r["year"], float(r["EUR"]), float(r["CNY"]), float(r["Gold"])] for r in brazil],
              "Кассовая база ЦБ Бразилии. Показаны выбранные позиции.", BCB, colors=(TEAL, RED, GOLD), ymax=10),
        chart("54_china_external_banks_levels", "Долларовые внешние позиции банков Китая",
              "2015–2025 гг., конец года, млрд долл. США", ["Год", "Активы", "Обязательства"],
              [[r["year"], float(r["usd_assets_bn"]), float(r["usd_liabilities_bn"])] for r in banks],
              "По валюте номинирования внешних инструментов.", SAFE, colors=(NAVY, TEAL)),
        chart("55_cofer_hhi", "Концентрация мировых валютных резервов",
              "2012–2025 гг., конец года, пункты HHI", ["Год", "Нижняя граница", "Верхняя граница"],
              fx_stats, "Семь фиксированных валют. Остаток включает юань и прочие валюты.",
              ECB, colors=(NAVY, TEAL), ymin=3300, ymax=4700),
        chart("56_gold_stock_change_by_country", "Где больше всего изменились запасы золота",
              "БРИКС-5 и G7, IV квартал 2013 г. – II квартал 2026 г., тонн",
              ["Страна", "Увеличение", "Сокращение"],
              [[local_names[c], rnd(d) if d >= 0 else None, rnd(d) if d < 0 else None]
               for c, d in changes_by_country],
              "Наибольший прирост в Китае и России. Показана разность запасов на общие даты.",
              colors=(GOLD, RED), kind="horizontal-stacked-bar", ymin=-250, ymax=1500),
    ]
    axis_steps = {8: 2, 9: 2, 10: 2, 25: 2, 26: 2, 32: 2}
    horizontal = {20, 38, 39}
    for spec in base.values():
        number = int(spec["slug"][:2])
        if number in axis_steps:
            spec["tickEvery"] = axis_steps[number]
        if number in horizontal:
            spec["kind"] = "horizontal-bar"
            spec["yMax"] = {20: 110, 38: 160, 39: 110}[number]
    base["23_cny_usd_otc_pair"]["palette"] = [NAVY, RED]
    base["02_reserve_currencies"]["note"] = "Прочие: CNY, AUD, CAD, CHF и остаточная группа. Доли округлены."
    for spec in additions:
        number = int(spec["slug"][:2])
        if 44 <= number <= 51 or number == 56:
            spec["theme"] = "gold"
        if number in (44, 45, 46, 47):
            spec["legendPosition"] = "left"
        if number in (48, 56):
            spec["decimals"] = 0
        if number in (51, 56):
            spec["valueStep"] = 5 if number == 51 else 250
        if number == 56:
            spec["showValues"] = True
    base.update({s["slug"]: s for s in additions})
    updated_series = apply_time_series(base)
    all_specs = sorted(base.values(), key=lambda s: s["slug"])
    assert len(all_specs) == 56
    keep = {s["slug"] for s in additions} | {"01_usd_reserve_share", "02_reserve_currencies", "42_china_external_banks_usd"}
    for spec in all_specs:
        if spec["slug"] in keep or spec["slug"] in updated_series:
            write_rows(FIGURES / "input" / (spec["slug"] + ".csv"), spec["columns"], spec["rows"])
    (FIGURES / "charts.json").write_text(json.dumps(all_specs, ensure_ascii=False, indent=2) + "\n")
    for t in ("2000-Q1", "2013-Q4", "2022-Q4", "2024-Q4", "2025-Q4", "2026-Q2", "2026-Q3"):
        print(t, "BRICS", rnd(stock(t, BRICS)), "G7", rnd(stock(t, G7)) if t in group_periods else None,
              "share", rnd(group_share(t, BRICS)) if t in group_periods else None,
              "chg", change.get(t), "price", rnd(price[t]))
    print("Shares", [(c, rnd(full["2026-Q3"][c][4])) for c in BRICS])
    print("HHI", fx_stats[0], fx_stats[-1], "bank", bank_pct[0], bank_pct[-1])


if __name__ == "__main__":
    main()

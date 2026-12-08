"""Extract the reporting-bank and issuer slices from the BIS wide CSV archives."""
import argparse
import csv
import io
import re
from collections import defaultdict
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
MIN_PERIOD = "2005-Q1"
LBS_URL = "https://data.bis.org/static/bulk/WS_LBS_D_PUB_csv_col.zip"
IDS_URL = "https://data.bis.org/static/bulk/WS_DEBT_SEC2_PUB_csv_col.zip"


def series(archive, select):
    data = {}
    with ZipFile(archive) as z:
        member, = [name for name in z.namelist() if name.endswith(".csv")]
        with z.open(member) as byte_stream:
            reader = csv.reader(io.TextIOWrapper(byte_stream, encoding="utf-8-sig", newline=""))
            header = next(reader)
            periods = [(i, t) for i, t in enumerate(header)
                       if re.fullmatch(r"\d{4}-Q[1-4]", t) and t >= MIN_PERIOD]
            for row in reader:
                key = select(row)
                if key is None:
                    continue
                assert key not in data, key
                data[key] = {t: float(row[i]) for i, t in periods if row[i] not in ("", "NaN")}
    return data


def select_lbs(r):
    if (r[0] == "Q" and r[2] == "S" and r[4] in ("C", "L")
            and r[6] in ("A", "G", "D", "I")
            and r[8] in ("USD", "TO1", "EUR", "GBP", "JPY", "CNY")
            and r[10:18:2] == ["A", "5J", "A", "5A"]
            and r[18] in ("A", "B", "N", "F", "C", "G", "H", "P", "U", "X", "K")
            and r[20] in ("CN", "5J") and r[22] == "N"):
        return r[20], r[4], r[6], r[18], r[8]


def select_ids(r):
    if (r[0] == "Q" and r[2] in ("3P", "US", "CN") and r[4] == "3P"
            and r[6] in ("1", "2", "B", "J", "E", "G", "I", "K")
            and r[8:16:2] == ["1", "C", "A", "A"]
            and r[16] in ("USD", "TO1", "EUR", "EU1", "CNY", "GBP", "JPY")
            and r[18:28:2] == ["A"] * 5 and r[28] == "I"):
        return r[2], r[6], r[16]


def write(name, header, rows):
    path = ROOT / "banking-and-debt" / name
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(header)
        writer.writerows(rows)


def bank_tables(lbs):
    rows = []
    dollar_rows = []
    sectors = {"A": "all_sectors", "B": "banks", "N": "non_banks",
               "F": "non_bank_financial_institutions", "C": "non_financial_corporations",
               "G": "general_government", "H": "households_and_npish", "P": "non_financial_sectors",
               "U": "unallocated_by_sector", "X": "residual_by_sector", "K": "unallocated_non_financial"}
    instruments = {"A": "all_instruments", "G": "loans_and_deposits", "D": "debt_securities",
                   "I": "derivatives_and_other"}
    assert all(("5J", "C", "A", code, "USD") in lbs for code in ("A", "B", "F", "C"))
    for (area, side, inst, sector, curr), vals in sorted(lbs.items()):
        total = lbs.get((area, side, inst, sector, "TO1"), {})
        usd_total = lbs.get((area, side, inst, "A", "USD"), {})
        position = {"C": "claims", "L": "liabilities"}[side]
        area_name = {"5J": "world", "CN": "china"}[area]
        for period, amount in sorted(vals.items()):
            benchmark = total.get(period)
            share = round(100 * amount / benchmark, 7) if benchmark else None
            portion = round(100 * amount / usd_total[period], 7) if curr == "USD" and usd_total.get(period) else None
            row = [period, area_name, position, instruments[inst], sectors[sector],
                   "ALL" if curr == "TO1" else curr, round(amount / 1000, 7),
                   round(benchmark / 1000, 7) if benchmark is not None else None, share,
                   portion, ":".join(("Q", "S", side, inst, curr, "A", "5J", "A", "5A", sector, area, "N"))]
            rows.append(row)
            if curr == "USD" and side == "C" and inst == "A" and sector in ("A", "B", "F", "C"):
                dollar_rows.append(row[:10])
    header = ["quarter", "counterparty_residence", "position", "instrument", "counterparty_sector",
              "denomination", "amount_usd_bn", "all_currency_usd_bn", "share_of_same_sector_instrument_pct",
              "share_of_total_usd_position_pct", "bis_series_key"]
    write("bis_lbs_quarterly.csv", header, rows)
    write("bis_usd_claims_by_counterparty.csv", header[:10], dollar_rows)


def debt_table(ids):
    rows = []
    assert all((a, s, "TO1") in ids for a in ("3P", "US", "CN") for s in ("1", "2", "J"))
    portfolios = dict(ids)
    for (area, sector, currency), world in ids.items():
        if area == "3P" and (us := ids.get(("US", sector, currency))) is not None:
            portfolios["ex_US", sector, currency] = {t: world[t] - us[t] for t in world.keys() & us.keys()}
    for (area, sector, currency), finance in list(portfolios.items()):
        if sector == "B" and (nonfinance := portfolios.get((area, "J", currency))) is not None:
            portfolios[area, "corporate", currency] = {
                t: finance[t] + nonfinance[t] for t in finance.keys() & nonfinance.keys()
            }
    sectors = {"1": "all_issuers", "2": "general_government", "B": "financial_corporations",
               "J": "non_financial_corporations", "E": "private_banks",
               "G": "private_other_financial_institutions", "I": "public_banks",
               "K": "public_other_financial_institutions",
               "corporate": "financial_and_non_financial_corporations"}
    for (area, sector, currency), vals in sorted(portfolios.items()):
        total = portfolios.get((area, sector, "TO1"), {})
        region = {"3P": "BIS_3P", "US": "united_states", "CN": "china", "ex_US": "BIS_3P_minus_US"}[area]
        components = ("B", "J") if sector == "corporate" else (sector,)
        issuer_codes = ("3P", "US") if area == "ex_US" else (area,)
        source_keys = " minus ".join(
            "(" + " + ".join(f"Q:{code}:3P:{s}:1:C:A:A:{currency}:A:A:A:A:A:I"
                             for s in components) + ")"
            for code in issuer_codes
        )
        formula = "3P minus US" if area == "ex_US" else "reported"
        if sector == "corporate":
            formula += "; financial + non-financial corporations"
        for period, amount in sorted(vals.items()):
            benchmark = total.get(period)
            rows.append([period, region, sectors[sector], "ALL" if currency == "TO1" else currency,
                         round(amount / 1000, 6), round(benchmark / 1000, 6) if benchmark is not None else None,
                         round(100 * amount / benchmark, 7) if benchmark else None,
                         formula, source_keys])
    write("bis_ids_quarterly.csv", ["quarter", "issuer_residence", "issuer_sector", "denomination",
                                  "outstanding_usd_bn", "all_currency_usd_bn", "share_pct",
                                  "calculation", "bis_series_keys"], rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lbs", type=Path, help=LBS_URL)
    parser.add_argument("ids", type=Path, help=IDS_URL)
    args = parser.parse_args()
    bank_tables(series(args.lbs, select_lbs))
    debt_table(series(args.ids, select_ids))

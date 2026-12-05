"""Validate a single-vintage quarterly panel and add native viiiz2 specs."""
import csv
import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COUNTRIES = {"BR": "Бразилия", "RU": "Россия", "IN": "Индия", "CN": "Китай", "ZA": "ЮАР"}
PALETTE = ["#477E70", "#9B382E", "#597C8F", "#D09826", "#80708D"]

def optional_number(s):
    if s is None or s.strip() == "":
        return None
    v = float(s)
    if not math.isfinite(v):
        raise ValueError("Non-finite observation")
    return v

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: prepare_brics_panel.py NORMALIZED.csv")
    panel, vintages = {}, set()
    with Path(sys.argv[1]).open(encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            c, p = r["country"], r["period"]
            if c not in COUNTRIES:
                continue
            if not re.fullmatch(r"\d{4}-Q[1-4]", p):
                raise ValueError(f"Invalid quarter: {p}")
            key = (c, p)
            if key in panel:
                raise ValueError(f"Duplicate observation: {key}")
            t, s = optional_number(r["gold_tonnes"]), optional_number(r["gold_share_pct"])
            if (t is not None and t < 0) or (s is not None and not 0 <= s <= 100):
                raise ValueError(f"Invalid amount or share: {key}")
            if not r["source_vintage"].strip():
                raise ValueError("Missing source vintage")
            vintages.add(r["source_vintage"].strip())
            panel[key] = (t, s)
    if len(vintages) != 1:
        raise ValueError("Exactly one common release is required")
    if set(c for c, p in panel) != set(COUNTRIES):
        raise ValueError("Not all five countries are present")
    observed = sorted({p for c, p in panel})
    common = [p for p in observed if all(panel.get((c,p),(None,None))[1] is not None and panel.get((c,p),(None,None))[0] is not None for c in COUNTRIES)]
    if not common:
        raise ValueError("No complete common quarter")
    first, last = observed[0], common[-1]
    periods = [f"{y}-Q{q}" for y in range(int(first[:4]), int(last[:4])+1) for q in range(1,5) if first <= f"{y}-Q{q}" <= last]
    base = {c: panel.get((c,"2013-Q1"),(None,None))[1] for c in COUNTRIES}
    def date(p):
        return f"{p[:4]}-{int(p[-1])*3:02d}-01"
    src = "IMF IFS / WGC, единый выпуск: " + next(iter(vintages))
    def make(slug,title,subtitle,index):
        def val(c,p):
            t,s=panel.get((c,p),(None,None))
            if index==0: return s
            if index==1: return None if s is None or not base[c] else 100*s/base[c]
            return t
        return dict(slug=slug,title=title,subtitle=subtitle,source=src,kind="line",
                    note="Пропуски не восстановлены. Последний полный квартал: "+last,
                    columns=["Дата",*COUNTRIES.values()],rows=[[date(p),*[val(c,p) for c in COUNTRIES]] for p in periods],
                    dateAxis=True,xStep=4,palette=PALETTE,yMin=0,yMax=None)
    new=[make("brics_panel_share","Доля золота в резервах стран БРИКС","Квартальные данные, %",0),make("brics_panel_tonnes","Физический объём золотых резервов стран БРИКС","Квартальные данные, тонны",2)]
    if all(v is not None and v>0 for v in base.values()):
        new.insert(1,make("brics_panel_index","Доля золота в резервах стран БРИКС","2013Q1 = 100",1))
    catalog=ROOT/"viiiz_charts.json"
    existing=json.loads(catalog.read_text(encoding="utf-8"))
    catalog.write_text(json.dumps([s for s in existing if not s["slug"].startswith("brics_panel_")]+new,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"{len(periods)} quarters; last common {last}; {len(new)} charts")

if __name__=="__main__":
    main()

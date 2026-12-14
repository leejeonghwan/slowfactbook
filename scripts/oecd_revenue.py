#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OECD 세입통계(Revenue Statistics) — 국민부담률과 조세부담률(c0271 c0272 c0336).

  python3 scripts/oecd_revenue.py            # 미리보기
  python3 scripts/oecd_revenue.py --apply

원천.
  OECD Revenue Statistics 를 SDMX 로 받는다.
  dataflow  OECD.CTP.TPS,DSD_REV_COMP_OECD@DF_RSOECD
  키        .TAX_REV.S13._T+T_2000._T.PT_B1GQ.A
            _T 가 총조세, T_2000 이 사회보장기여금이다. PT_B1GQ 가 GDP 대비 %.
            S13 은 일반정부. 중앙정부(S1311)만 보면 숫자가 달라진다.

두 지표의 차이.
  국민부담률 = 총조세(사회보장기여금 포함) / GDP
  조세부담률 = 국민부담률 - 사회보장기여금 / GDP
  한국에서 둘의 차이가 7%포인트를 넘는다. 섞어 쓰면 안 된다.

왜 겹치는 구간을 그대로 두지 않는가.
  이 통계는 해마다 과거 수치가 개정된다. 2026년판에서 노르웨이와 일본은
  2019~2023년이 1.4%포인트 안팎 내려갔다. 겹치는 구간을 억지로 맞추는 대신
  최신판으로 통째로 다시 세우고, 개정이 있다는 것을 비고에 적는다.
"""
import argparse, csv, datetime, io, json, os, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

FLOW = "OECD.CTP.TPS,DSD_REV_COMP_OECD@DF_RSOECD"
KEY = ".TAX_REV.S13._T+T_2000._T.PT_B1GQ.A"
BASE = "https://sdmx.oecd.org/public/rest/data"
URL = "https://data-explorer.oecd.org/"
BLUE, RED = "#2a5ca8", "#c0322f"

# c0336 이 견주는 나라. 기존 차트의 계열 이름(영문)을 그대로 쓴다.
SIX = ["Korea", "France", "Germany", "Japan", "Sweden", "United States"]
AVG = "OECD - Average"
AVG_CODE = "OECD_REP"


def fetch(tries=3):
    """{코드: {해: 값}} 둘과 {코드: 이름}. urllib 이 403 을 받는 자리라 curl 로 받는다."""
    u = f"{BASE}/{FLOW},/{KEY}?startPeriod=1965&endPeriod=2100"
    last = None
    for i in range(tries):
        try:
            r = subprocess.run(
                ["curl", "-sS", "--max-time", "150", "--max-filesize", "40000000",
                 "-H", "Accept: application/vnd.sdmx.data+csv; version=1.0.0; "
                       "labels=both", u],
                capture_output=True, text=True, timeout=170)
            rows = list(csv.DictReader(io.StringIO(r.stdout)))
            if len(rows) < 2000:
                raise RuntimeError(f"{len(rows)}행뿐이다 ({r.stdout[:80]})")
            tot, ssc, name = {}, {}, {}
            for x in rows:
                v = x.get("OBS_VALUE")
                if v in (None, ""):
                    continue
                code, _, nm = x["REF_AREA: Reference area"].partition(": ")
                name[code] = nm
                d = tot if x["STANDARD_REVENUE: Revenue category"].startswith("_T") else ssc
                d.setdefault(code, {})[x["TIME_PERIOD: Time period"]] = float(v)
            return tot, ssc, name
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"OECD 세입통계를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    tot, ssc, name = fetch()
    yrs = sorted({y for d in tot.values() for y in d})
    last = yrs[-1]
    print(f"OECD 세입통계 {yrs[0]} ~ {last} ({len(yrs)}해, 지역 {len(tot)}개)")

    # 검산 1. 조세부담률이 국민부담률보다 클 수 없다.
    bad = [(c, y) for c in ssc for y in ssc[c]
           if y in tot.get(c, {}) and ssc[c][y] > tot[c][y] + 0.01]
    if bad:
        raise SystemExit(f"사회보장기여금이 총조세보다 큽니다: {bad[:5]}")
    print(f"  사회보장기여금 ≤ 총조세 — 모두 통과")

    # 검산 2. OECD 평균이 회원국 범위 안에 있어야 한다.
    for y in (last, str(int(last) - 1)):
        vals = [tot[c][y] for c in tot if c not in ("OECD_REP", "FEDOECD", "UNIOECD")
                and y in tot[c]]
        a = tot[AVG_CODE].get(y)
        if a is not None and not (min(vals) <= a <= max(vals)):
            raise SystemExit(f"{y}년 OECD 평균 {a} 가 회원국 범위 밖입니다.")
    print(f"  OECD 평균이 회원국 범위 안 — 통과")

    kor_t = tot["KOR"]
    kor_s = ssc["KOR"]
    print(f"\n  한국 {last}년 국민부담률 {kor_t[last]:.2f}% / "
          f"조세부담률 {kor_t[last]-kor_s[last]:.2f}% / "
          f"OECD 평균 {tot[AVG_CODE][last]:.2f}%")

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = {i["id"]: i for i in
            json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))["items"]
            if i.get("id")}

    def cur(c):
        return {**full.get(c, {}), **(ov.get(c) or {})}

    SRC_TAIL = (f"OECD 세입통계(Revenue Statistics) {int(last)+1}년판. "
                f"{yrs[0]}~{last}. 단위: %.")
    NOTE_DEF = ("국민부담률은 세금에 사회보장기여금(국민연금, 건강보험 등)을 더해 "
                "GDP 로 나눈 값이고, 조세부담률은 사회보장기여금을 뺀 세금만 "
                "GDP 로 나눈 값입니다. 한국은 둘의 차이가 7%포인트를 넘습니다.")
    NOTE_REV = ("이 통계는 해마다 과거 수치가 함께 개정됩니다. 지난 판과 견주면 "
                "노르웨이와 일본의 2019~2023년이 1.4%포인트 안팎 내려갔습니다. "
                "예전에 인용한 숫자와 다를 수 있습니다.")
    NOTE_LATE = (f"{last}년은 잠정치이고, 보고가 늦은 나라는 비어 있습니다. "
                 "나라끼리 견줄 때는 모두 값이 있는 해를 쓰는 편이 낫습니다.")

    built = {}

    # ── c0271 국민부담률, 전 회원국 ──────────────────────────────────
    o71 = cur("c0271")
    names71 = list(o71["seriesNames"])
    code_of = {}
    miss = []
    for nm in names71:
        c = next((k for k, v in name.items() if v == nm), None)
        (code_of.setdefault(nm, c) if c else miss.append(nm))
    if miss:
        raise SystemExit(f"새 자료에서 찾지 못한 계열: {miss}")
    built["c0271"] = {
        "id": "c0271", "title": "국민부담률", "labels": yrs,
        "series": [[tot[code_of[nm]].get(y) for y in yrs] for nm in names71],
        "seriesNames": names71, "unit": "%", "vizType": "line",
        "source": "OECD 세입통계(Revenue Statistics), GDP 대비 총조세. " + SRC_TAIL,
        "sourceUrl": URL,
        "notes": [NOTE_DEF,
                  f"한국은 {last}년 {kor_t[last]:.1f}%로 OECD 평균 "
                  f"{tot[AVG_CODE][last]:.1f}%보다 낮습니다.",
                  "계열이 마흔 개가 넘습니다. 범례에서 나라를 골라 끄고 켜면서 "
                  "보는 편이 낫습니다.",
                  NOTE_LATE, NOTE_REV]}

    # ── c0272 한국의 두 지표 ────────────────────────────────────────
    y72 = [y for y in yrs if y >= "1990"]
    built["c0272"] = {
        "id": "c0272", "title": "조세부담률과 국민부담률", "labels": y72,
        "series": [[round(kor_t[y] - kor_s[y], 2) if y in kor_s and y in kor_t else None
                    for y in y72],
                   [round(kor_t[y], 2) if y in kor_t else None for y in y72]],
        "seriesNames": ["조세부담률.", "국민부담률."], "unit": "%", "vizType": "line",
        "seriesColors": [BLUE, RED],
        "source": "OECD 세입통계(Revenue Statistics), 한국. " + SRC_TAIL,
        "sourceUrl": URL,
        "notes": [NOTE_DEF,
                  f"{last}년 조세부담률 {kor_t[last]-kor_s[last]:.1f}%, 국민부담률 "
                  f"{kor_t[last]:.1f}%입니다. 두 선의 간격이 사회보장기여금입니다.",
                  "2022년부터 2024년까지 국민부담률이 29.8%에서 25.3%로 "
                  "4.5%포인트 내려갔습니다. 같은 기간 법인세가 GDP 대비 5.0%에서 "
                  "2.8%로 2.2%포인트, 개인소득세가 6.1%에서 5.1%로 1.0%포인트 "
                  "줄었습니다. 2025년에는 둘 다 다시 올랐습니다.",
                  "한국은행이나 나라살림연구소가 내는 조세부담률과 숫자가 다를 수 "
                  "있습니다. 기준과 집계 시점이 달라서입니다.",
                  NOTE_REV]}

    # ── c0336 나라 비교 ─────────────────────────────────────────────
    # 기존 차트는 제목이 '조세 부담률' 이었지만 담긴 값은 국민부담률이었다.
    # 한국 2022년이 29.8 로 적혀 있는데 그해 조세부담률은 22.1 이다.
    y36 = [y for y in yrs if y >= "2000"]
    code36 = {nm: next(k for k, v in name.items() if v == nm) for nm in SIX}
    built["c0336"] = {
        "id": "c0336", "title": "국민부담률, 나라 비교", "labels": y36,
        "series": [[tot[code36[nm]].get(y) for y in y36] for nm in SIX]
                  + [[tot[AVG_CODE].get(y) for y in y36]],
        "seriesNames": SIX + [AVG], "unit": "%", "vizType": "line",
        "source": "OECD 세입통계(Revenue Statistics), GDP 대비 총조세. " + SRC_TAIL,
        "sourceUrl": URL,
        "notes": [NOTE_DEF,
                  "제목을 '조세 부담률'에서 '국민부담률'로 고쳤습니다. 담긴 값이 "
                  "사회보장기여금을 포함한 국민부담률이었습니다. 한국의 2022년 값이 "
                  "29.8%로 적혀 있었는데, 그해 조세부담률은 22.1%입니다.",
                  f"한국은 {last}년 {kor_t[last]:.1f}%로 여섯 나라 가운데 가장 "
                  "낮습니다.",
                  NOTE_LATE, NOTE_REV]}

    for c in ["c0271", "c0272", "c0336"]:
        o, old = built[c], cur(c)
        oldL = [str(x) for x in old["labels"]]
        print(f"  {c} {o['title'][:20]:22} {o['labels'][0]}~{o['labels'][-1]} "
              f"({len(o['labels'])}칸, 전 {oldL[0]}~{oldL[-1]} {len(oldL)}칸)")

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    stamp = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    for c, o in built.items():
        ov[c] = {**(ov.get(c) or {}), **o, "updated": stamp}
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"-> data/overrides.json ({len(built)}장)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

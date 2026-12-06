#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""경제활동인구조사 8월 근로형태별 부가조사 원자료를 연령대별로 집계한다.

  python3 scripts/_eaps_build.py <원자료폴더> [출력경로]

  기본 출력은 data/eaps_wage.json 이다.

원자료 받는 법은 scripts/wage_age_real.py 머리글에 적어 뒀다. 이
스크립트는 가중값과 만연령, 최근3개월간평균급여, 종사상지위코드 네
열만 읽어 연령대별 가중평균을 내고 끝난다. 개별 응답은 저장하지
않는다. 집계가 끝나면 원자료는 지워도 된다.

임금근로자는 종사상지위코드 1(상용), 2(임시), 3(일용)이다. 고용주와
자영자, 무급가족종사자는 임금이 없으므로 뺀다.
"""
import csv
import datetime
import glob
import json
import os
import sys

KST = datetime.timezone(datetime.timedelta(hours=9))
AGES = [("20대", 20, 29), ("30대", 30, 39), ("40대", 40, 49),
        ("50대", 50, 59), ("60세 이상", 60, 200)]
COLS = ["가중값", "만연령", "최근3개월간평균급여",
        "현재일관련사항_종사상지위코드"]


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    here = os.path.dirname(os.path.abspath(__file__))
    out = (sys.argv[2] if len(sys.argv) > 2
           else os.path.join(os.path.dirname(here), "data", "eaps_wage.json"))
    files = sorted(glob.glob(os.path.join(src, "20*.csv")))
    if not files:
        print(f"  {src} 에 CSV 가 없다")
        return 1

    doc = {"note": "경제활동인구조사 8월 근로형태별 부가조사 공공용 "
                   "마이크로데이터를 가중값으로 집계한 연령대별 월평균임금. "
                   "개별 응답은 들어 있지 않다.",
           "built": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
           "unit": "만 원", "years": {}}

    for f in files:
        y = os.path.basename(f)[:4]
        r = csv.reader(open(f, encoding="cp949"))
        hdr = next(r)
        ix = {h: i for i, h in enumerate(hdr)}
        miss = [c for c in COLS if c not in ix]
        if miss:
            print(f"  {y}: 열이 없다 {miss}")
            return 1
        W, A, P, S = (ix[c] for c in COLS)
        tw = tv = 0.0
        ns = 0
        g = {k: [0.0, 0.0, 0] for k, _, _ in AGES}
        for x in r:
            if x[S].strip() not in ("1", "2", "3"):
                continue
            try:
                w, p, a = float(x[W]), float(x[P]), int(float(x[A]))
            except Exception:                        # noqa: BLE001
                continue
            tw += w
            tv += w * p
            ns += 1
            for k, lo, hi in AGES:
                if lo <= a <= hi:
                    d = g[k]
                    d[0] += w
                    d[1] += w * p
                    d[2] += 1
                    break
        doc["years"][y] = {
            "sample": ns, "weight": round(tw, 1), "all": round(tv / tw, 4),
            "age": {k: {"avg": round(v[1] / v[0], 4), "sample": v[2],
                        "weight": round(v[0], 1)}
                    for k, v in g.items() if v[0] > 0}}
        print(f"  {y}  표본 {ns:,}  전체 평균 {tv / tw:,.2f}만 원")

    json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

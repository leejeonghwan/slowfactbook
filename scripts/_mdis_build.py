#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MDIS 가계금융복지조사 원자료를 순자산 100분위로 집계한다.

  python3 scripts/_mdis_build.py <원자료폴더> [출력경로]

  기본 출력은 data/mdis_networth.json 이다.

원자료 받는 법은 scripts/networth_percentile.py 머리글에 적어 뒀다.
받은 CSV 를 한 폴더에 풀고 이 스크립트를 돌리면 된다. 파일명은
'<조사연도>_...csv' 꼴이면 되고 인코딩은 cp949 다.

이 스크립트는 저장소에 원자료를 남기지 않는다. 가중값과 순자산,
순자산10분위코드 세 열만 읽어 칸별 합계를 내고 끝난다. 집계가
끝나면 원자료는 지워도 된다. 국가통계자료 제공 및 이용에 관한
규정 제17조가 활용이 끝난 자료를 폐기하도록 정하고 있다.
"""
import csv
import datetime
import glob
import json
import os
import re
import sys

NB = 100
KST = datetime.timezone(datetime.timedelta(hours=9))


def load(f):
    r = csv.reader(open(f, encoding="cp949"))
    hdr = next(r)
    ix = {h: i for i, h in enumerate(hdr)}
    for need in ("가중값", "순자산", "순자산10분위코드"):
        if need not in ix:
            raise RuntimeError(f"{os.path.basename(f)} 에 '{need}' 열이 없다")
    W, N, D = ix["가중값"], ix["순자산"], ix["순자산10분위코드"]
    out = []
    for x in r:
        if not x or not x[W].strip():
            continue
        m = re.search(r"(\d+)", x[D])
        out.append((float(x[W]), float(x[N]), int(m.group(1)) if m else 0))
    return out


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    src = sys.argv[1]
    here = os.path.dirname(os.path.abspath(__file__))
    out = (sys.argv[2] if len(sys.argv) > 2
           else os.path.join(os.path.dirname(here), "data",
                             "mdis_networth.json"))
    files = sorted(glob.glob(os.path.join(src, "20*.csv")))
    if not files:
        print(f"  {src} 에 CSV 가 없다")
        return 1

    doc = {"note": "가계금융복지조사 공공용 마이크로데이터를 가중값으로 "
                   "100분위로 나눈 집계. 개별 가구 자료는 들어 있지 않다.",
           "built": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
           "bins": NB, "years": {}}

    for f in files:
        y = os.path.basename(f)[:4]
        rows = load(f)
        tw = sum(r[0] for r in rows)
        tv = sum(r[0] * r[1] for r in rows)
        s = sorted(rows, key=lambda r: r[1])
        val = [0.0] * (NB + 1)
        wt = [0.0] * (NB + 1)
        ns = [0] * (NB + 1)
        cum = 0.0
        for w, v, _ in s:
            lo, hi = cum, cum + w
            cum = hi
            d0 = max(1, int(lo / tw * NB) + 1)
            d1 = min(NB, int(hi / tw * NB) + 1)
            best, bov = d0, -1.0
            for d in range(d0, d1 + 1):
                b0, b1 = tw * (d - 1) / NB, tw * d / NB
                ov = min(hi, b1) - max(lo, b0)
                if ov > 0:
                    val[d] += ov * v
                    wt[d] += ov
                    if ov > bov:
                        bov, best = ov, d
            ns[best] += 1
        byc = {}
        for w, v, d in rows:
            byc[d] = byc.get(d, 0) + w * v
        doc["years"][y] = {
            "sample": len(rows), "weight_total": round(tw, 2),
            "value_total": round(tv, 2), "avg": round(tv / tw, 2),
            "code_top_decile_share": round(byc.get(10, 0) / tv * 100, 4),
            "val": [round(x, 2) for x in val[1:]],
            "wt": [round(x, 2) for x in wt[1:]],
            "ns": ns[1:],
        }
        print(f"  {y}  표본 {len(rows):,}  평균 {tv / tw:,.0f}만 원  "
              f"칸 표본 최소 {min(ns[1:])}")

    json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False)
    print(f"-> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

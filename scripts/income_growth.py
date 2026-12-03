#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가구 월평균 소득 증감률, 명목과 실질 — 가계동향조사 장기 시계열.

  python3 scripts/income_growth.py            # 미리보기
  python3 scripts/income_growth.py --apply

  신규  가구 실질 소득 증감률            막대, 부호 색
  신규  가구 소득 증감률, 명목과 실질     선 두 개

전년 같은 분기 대비 증감률이다. 수준(만 원)은 c2440 에 있다.

두 조사를 잇는 방법.
  옛 조사 KOSIS 101/DT_1L9E006 (2006~2019년, 전국 1인 이상, 명목)
  새 조사 KOSIS 101/DT_1L9U103 (2019년~, 명목), DT_1L9U122 (실질)
  2019년에 조사 방식이 바뀌어 수준은 8% 넘게 어긋난다(household_income.py
  참고). 그래서 수준을 잇지 않고 증감률을 각 조사 안에서만 계산한다.
  2019년까지는 옛 조사로, 2020년부터는 새 조사로 계산한다. 2019년 증감률
  (2019년 대 2018년)은 옛 조사에만 있다.

실질.
  새 조사 구간은 데이터처의 실질 표(DT_1L9U122)를 그대로 쓴다.
  옛 조사 구간은 실질 표가 없어 명목을 소비자물가지수(ECOS 901Y009 총지수)의
  분기 평균으로 나눠 계산한다. 같은 방법을 새 조사 구간에 적용해
  데이터처 실질 표와 맞는지 검산 2가 확인한다.

보도와 맞는지 검산 1이 확인한다.
  2026년 3분기 명목 +0.8%, 실질 -2.1%.
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

ORG = "101"
NEW, NEW_ITM = "DT_1L9U103", "T110"
REAL, REAL_ITM = "DT_1L9U122", "T110"
OLD, OLD_ITM = "DT_1L9E006", "T1"
URL = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1L9U103"
BLUE, RED = "#2a5ca8", "#c0322f"
S_REAL = "manual-income-growth-real"
S_BOTH = "manual-income-growth"
CAT = "젠더와 격차"
GATE = {"2026Q3": (0.8, -2.1)}


def envkey(k):
    v = os.environ.get(k)
    if v:
        return v
    p = os.path.join(ROOT, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            if line.startswith(k + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    return None


def kosis(key, tbl, itm, start, tries=3):
    p = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": tbl,
         "itmId": itm + "+", "objL1": "Q0+", "objL2": "A+",
         "format": "json", "jsonVD": "Y", "prdSe": "Q",
         "startPrdDe": start, "endPrdDe": "209904"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(p, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=120))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')}")
            v = {r["PRD_DE"]: float(r["DT"]) for r in d
                 if r.get("C1") == "Q0" and r.get("DT") not in (None, "", "-")}
            if len(v) < 20:
                raise RuntimeError(f"{len(v)}분기뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{tbl} 를 받지 못했다: {last}")


def ecos_cpi(key, s, e, tries=3):
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
         f"1/1000/901Y009/M/{s}/{e}/0")
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            rows = d["StatisticSearch"]["row"]
            return {r["TIME"]: float(r["DATA_VALUE"]) for r in rows
                    if r.get("DATA_VALUE") not in (None, "", "-")}
        except Exception as e2:                      # noqa: BLE001
            last = e2
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"901Y009 를 받지 못했다: {last}")


def qkey(prd):          # KOSIS 202603 -> 2026Q3
    return f"{prd[:4]}Q{int(prd[4:])}"


def lab(q):
    return f"{q[:4]}-Q{q[5]}"


def prevq(q):
    return f"{int(q[:4]) - 1}{q[4:]}"


def yoy(d):
    return {q: (d[q] / d[prevq(q)] - 1) * 100 for q in d if prevq(q) in d}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    kk, ek = envkey("KOSIS_API_KEY"), envkey("ECOS_API_KEY")
    if not kk or not ek:
        print("KOSIS_API_KEY 또는 ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    nowy = datetime.datetime.now(KST).year

    new = {qkey(k): v for k, v in kosis(kk, NEW, NEW_ITM, "201901").items()}
    time.sleep(0.4)
    real = {qkey(k): v for k, v in kosis(kk, REAL, REAL_ITM, "201901").items()}
    time.sleep(0.4)
    old = {qkey(k): v for k, v in kosis(kk, OLD, OLD_ITM, "200601").items()}
    mon = ecos_cpi(ek, "200501", f"{nowy}12")
    cpi = {}
    for y in range(2005, nowy + 1):
        for qn in range(1, 5):
            ms = [f"{y}{m:02d}" for m in range(3 * qn - 2, 3 * qn + 1)]
            if all(m in mon for m in ms):
                cpi[f"{y}Q{qn}"] = sum(mon[m] for m in ms) / 3
    print(f"    받음: 옛 조사 {min(old)}~{max(old)} {len(old)}분기, "
          f"새 조사 {min(new)}~{max(new)} {len(new)}분기, "
          f"물가 {min(cpi)}~{max(cpi)}")

    gn, gr, go = yoy(new), yoy(real), yoy(old)
    cg = yoy(cpi)
    go_real = {q: ((1 + go[q] / 100) / (1 + cg[q] / 100) - 1) * 100
               for q in go if q in cg}
    gn_calc = {q: ((1 + gn[q] / 100) / (1 + cg[q] / 100) - 1) * 100
               for q in gn if q in cg}

    # 검산 1. 보도와 맞는가
    for q, (n0, r0) in GATE.items():
        if q not in gn:
            continue
        if abs(gn[q] - n0) > 0.06 or abs(gr[q] - r0) > 0.06:
            print(f"  검산 실패: {q} 명목 {gn[q]:.2f} 실질 {gr[q]:.2f} "
                  f"/ 보도 {n0} {r0}")
            return 1
        print(f"    검산 보도: {lab(q)} 명목 {gn[q]:+.1f}%, "
              f"실질 {gr[q]:+.1f}% 일치")

    # 검산 2. 물가로 나눈 실질이 데이터처 실질 표와 맞는가
    diff = [abs(gn_calc[q] - gr[q]) for q in gr if q in gn_calc]
    mx = max(diff)
    print(f"    검산 실질: 새 조사 {len(diff)}분기에서 계산값과 데이터처 "
          f"실질 표 차이 최대 {mx:.2f}%포인트")
    if mx > 0.15:
        print("  검산 실패: 물가로 나눈 실질이 데이터처 표와 다르다")
        return 1

    # 이어 붙이기. 2019년까지 옛 조사, 2020년부터 새 조사.
    qs = sorted(set(q for q in go if q < "2020") |
                set(q for q in gn if q >= "2020"))
    nom = [round(go[q] if q < "2020" else gn[q], 1) for q in qs]
    rl = [round(go_real[q] if q < "2020" else gr[q], 1) for q in qs]
    miss = [q for q, v in zip(qs, rl) if v is None]
    if miss:
        print(f"  검산 실패: 빈 분기 {miss}")
        return 1
    labels = [lab(q) for q in qs]
    end = qs[-1]
    negs = [lab(q) for q, v in zip(qs, rl) if v < 0]
    worst = sorted(zip(rl, labels))[:3]
    src = ("국가데이터처 가계동향조사(KOSIS 101/DT_1L9E006, DT_1L9U103, "
           "DT_1L9U122), 한국은행 소비자물가지수(ECOS 901Y009). 전국 1인 "
           "이상 가구 월평균 소득의 전년 같은 분기 대비 증감률. 단위: %.")
    common = [
        "2019년까지는 옛 가계동향조사, 2020년부터는 현행 조사로 계산했습니다. "
        "2019년에 조사 방식이 바뀌어 소득 수준은 이어지지 않지만, 증감률은 "
        "각 조사 안에서 계산해 이어 볼 수 있습니다.",
        "2019년 이전 실질은 명목 소득을 소비자물가지수 분기 평균으로 나눠 "
        "계산했습니다. 같은 방법으로 2020년 이후를 계산하면 데이터처 실질 "
        f"표와 최대 {mx:.2f}%포인트 차이입니다.",
        "재난지원금, 소비쿠폰을 준 다음 해 같은 분기에는 기저효과로 증감률이 "
        "낮게 나옵니다. 2021년 3분기 국민지원금, 2025년 3분기 소비쿠폰이 "
        "그 예입니다.",
    ]
    it_real = {
        "slide": S_REAL, "category": CAT,
        "title": "가구 실질 소득 증감률",
        "labels": labels, "series": [rl],
        "seriesNames": ["실질 소득, 전년 같은 분기 대비"],
        "signColors": {"plus": BLUE, "minus": RED},
        "unit": "%", "vizType": "column",
        "source": src, "sourceUrl": URL,
        "notes": [
            f"{lab(end)} 실질 소득은 한 해 전보다 {rl[-1]:+.1f}%입니다.",
            f"{labels[0]} 이후 {len(qs)}분기 가운데 실질 소득이 줄어든 "
            f"분기는 {len(negs)}분기입니다. 가장 크게 줄어든 분기는 "
            + ", ".join(f"{l}({v:+.1f}%)" for v, l in worst) + "입니다.",
        ] + common,
        "updated": ymd,
    }
    it_both = {
        "slide": S_BOTH, "category": CAT,
        "title": "가구 소득 증감률, 명목과 실질",
        "labels": labels, "series": [nom, rl],
        "seriesNames": ["명목 소득", "실질 소득"],
        "seriesColors": [BLUE, RED],
        "unit": "%", "vizType": "line",
        "source": src, "sourceUrl": URL,
        "notes": [
            f"{lab(end)}에 명목은 {nom[-1]:+.1f}%, 실질은 {rl[-1]:+.1f}%입니다.",
            "두 선의 간격이 물가 상승률입니다.",
        ] + common,
        "updated": ymd,
    }
    for it in (it_real, it_both):
        print(f"\n  {it['title']} {len(labels)}점 {labels[0]}~{labels[-1]}")
        for s, n in zip(it["series"], it["seriesNames"]):
            print(f"    {n}: " + ", ".join(
                f"{l} {v}" for l, v in list(zip(labels, s))[-6:]))
    chk = ["2021-Q3", "2022-Q3", "2023-Q2", "2025-Q3", "2026-Q3"]
    print("    점검: " + ", ".join(
        f"{l} 명목 {nom[labels.index(l)]} 실질 {rl[labels.index(l)]}"
        for l in chk if l in labels))
    print(f"    실질 감소 분기: {', '.join(negs)}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 manual.json 에 씁니다)")
        return 0
    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in (it_real, it_both):
        prev = idx.get(it["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear(); prev.update(it); prev.update(keep)
        else:
            doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

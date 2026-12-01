#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""국세 수입과 전망(c0277) — 실적과 전망을 갈라 그린다.

  python3 scripts/tax_forecast.py            # 미리보기
  python3 scripts/tax_forecast.py --apply

기준.
  총국세(기획재정부 국세수입)다. 관세를 포함한다. 국세청 국세통계의
  '세목별 세수 현황'은 관세청이 걷는 관세가 빠져 해마다 몇 조 원
  적으므로 섞으면 안 된다. tax_revenue.py 가 손보는 c0301, c0302,
  c0306, c0307, c0310, c0320 이 그쪽 기준이고 이 차트는 아니다.

원천이 둘로 갈린다.
  실적  국가데이터처 KOSIS 110/TX_11007_A785 국세징수실적(국세총액).
        다만 이 표는 2024년까지만 올라온다. 2025년 실적은 표에
        없어서 기존 차트 값을 그대로 쓰고 c0327(국세와 지방세)과
        대조해 맞는지만 본다.
  전망  재정경제부 발표. API 가 없어 손으로 적는다. 아래 FORECAST 를
        해마다 고쳐야 한다. 적을 때 발표 시점을 함께 남긴다.

전망을 왜 따로 긋는가.
  전망은 실적이 아니다. 같은 선으로 이으면 독자가 2027년 584조를
  이미 걷힌 돈으로 읽는다. 그래서 계열을 갈라 전망만 빨강으로 둔다.
  두 계열은 마지막 실적 연도에서 한 점을 공유해 선이 끊기지 않는다.

고친 것.
  전에는 전망 계열 이름이 'Untitled 1' 이었고 색 지정이 없어 기본
  팔레트를 받았다. 실적과 전망이 같은 성격으로 보였다.
  전망값도 한 해 묵어 있었다. 2026년 435.4조는 본예산 기준이고
  2027년 565.4조는 2025년 9월 중기계획 시점 값이었다. 그 뒤
  2026년 추경에서 415.4조로 내려갔다가 2026년 10월 재전망에서
  478.6조로 올라갔고, 2027년은 예산안에서 584.4조가 됐다.
  세수 결손이 초과세수로 뒤집힌 국면이라 묵은 값을 두면 그림이
  거꾸로 읽힌다.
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

CID = "c0277"
ORG, TBL = "110", "TX_11007_A785"
ITM, OBJ = "16110ABH4+", "15110AD6Cq+"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
ACT, FOR = "#2a5ca8", "#c0322f"

# 전망. {연도: (조 원, 무엇을 근거로 한 값인가)}
#   해마다 손으로 고친다. 근거가 바뀌면 괄호 안도 함께 고친다.
FORECAST = {
    "2026": (478.6, "재정경제부 2026년 10월 재전망"),
    "2027": (584.4, "2027년도 예산안"),
}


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


def kosis(key, tries=3):
    p = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": TBL,
         "itmId": ITM, "objL1": OBJ, "format": "json", "jsonVD": "Y",
         "prdSe": "Y", "startPrdDe": "1970", "endPrdDe": "2035"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(p, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')}")
            v = {r["PRD_DE"]: round(float(r["DT"]) * 0.0001, 1) for r in d
                 if r.get("DT") not in (None, "", "-")}
            if len(v) < 20:
                raise RuntimeError(f"{len(v)}해뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{TBL} 를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    now = datetime.datetime.now(KST)
    ymd = now.strftime("%Y-%m-%d %H:%M")

    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}
    o = old.get(CID)
    if not o:
        print(f"  {CID} 를 찾지 못했다")
        return 1

    api = kosis(key)
    ks = sorted(api)
    print(f"    KOSIS 국세징수실적 {len(ks)}해 {ks[0]}~{ks[-1]} "
          f"(끝해 {api[ks[-1]]}조)")

    # 기존 차트의 실적 계열
    labs = [str(x) for x in o["labels"]]
    act = {l: v for l, v in zip(labs, o["series"][0]) if v is not None}

    # ---- 검산 1. 기존 실적이 KOSIS 와 맞는가 ----------------------
    both = sorted(set(act) & set(api))
    gaps = [(y, act[y], api[y]) for y in both if abs(act[y] - api[y]) > 0.051]
    if len(both) < 25 or gaps:
        print(f"  검산 실패: 겹치는 {len(both)}해 중 어긋남 {len(gaps)}개 "
              f"{gaps[:6]}")
        return 1
    print(f"    검산 통과: 기존 실적이 KOSIS 와 {len(both)}해 모두 일치")

    # ---- 검산 2. 표에 없는 끝해는 c0327 과 맞는가 -----------------
    tail = [y for y in act if y not in api]
    ref = old.get("c0327")
    if tail and ref:
        r = {str(l): v for l, v in zip(ref["labels"], ref["series"][0])}
        bad = [(y, act[y], r.get(y)) for y in tail
               if r.get(y) is None or abs(act[y] - r[y]) > 0.051]
        if bad:
            print(f"  검산 실패: 표에 없는 해가 c0327 과 다르다 {bad}")
            return 1
        print(f"    검산 통과: 표에 없는 {sorted(tail)} 가 c0327 과 일치")
    elif tail:
        print(f"  검산 실패: c0327 이 없어 {sorted(tail)} 를 대조할 수 없다")
        return 1

    # ---- 검산 3. 전망이 마지막 실적보다 뒤의 해인가 ----------------
    lastact = max(act)
    bad = [y for y in FORECAST if y <= lastact]
    if bad:
        print(f"  검산 실패: 전망에 실적 구간이 섞였다 {bad} "
              f"(마지막 실적 {lastact})")
        return 1
    # 터무니없는 값을 막는다. 전망이 마지막 실적의 0.8~2배 안이어야 한다.
    base = act[lastact]
    bad = [(y, v) for y, (v, _) in FORECAST.items()
           if not base * 0.8 <= v <= base * 2]
    if bad:
        print(f"  검산 실패: 전망이 마지막 실적 {base}조와 너무 다르다 "
              f"{bad}")
        return 1
    print(f"    검산 통과: 전망 {sorted(FORECAST)} 가 마지막 실적 "
          f"{lastact}년 {base}조 뒤에 있다")

    years = sorted(set(act) | set(FORECAST))
    fser = []
    for y in years:
        if y == lastact:
            fser.append(act[y])          # 선을 잇는 한 점
        elif y in FORECAST:
            fser.append(FORECAST[y][0])
        else:
            fser.append(None)

    f1, f2 = sorted(FORECAST)[0], sorted(FORECAST)[-1]
    src = ("기획재정부 국세수입(총국세, 관세 포함). 실적은 국가데이터처 "
           f"KOSIS {ORG}/{TBL} 국세징수실적, {years[0]}~{lastact}년. "
           + ", ".join(f"{y}년은 {FORECAST[y][1]}"
                       for y in sorted(FORECAST))
           + ". 단위: 조 원.")

    out = {
        "id": CID, "title": "국세 수입과 전망",
        "labels": years,
        "series": [[act.get(y) for y in years], fser],
        "seriesNames": ["국세 수입", "전망"],
        "seriesColors": [ACT, FOR],
        "unit": "조 원", "vizType": "line",
        "source": src, "sourceUrl": URL,
        "notes": [
            f"파란 선이 걷힌 돈이고 빨간 선이 전망입니다. 두 선은 "
            f"마지막 실적인 {lastact}년 {base}조 원에서 만납니다. "
            f"빨간 구간은 아직 걷히지 않은 돈입니다.",
            f"{f1}년 {FORECAST[f1][0]}조 원은 {FORECAST[f1][1]}이고 "
            f"{f2}년 {FORECAST[f2][0]}조 원은 {FORECAST[f2][1]}입니다. "
            f"전망은 해마다 여러 번 고쳐집니다.",
            f"{f1}년 전망이 크게 움직인 해입니다. 본예산에서 435.4조 "
            f"원이었다가 추경에서 415.4조 원으로 내려갔고, 2026년 "
            f"10월 재전망에서 478.6조 원으로 올라갔습니다. 추경보다 "
            f"63.2조 원 많습니다.",
            "2023년과 2024년은 예산보다 덜 걷혀 결손이 났습니다. "
            "2023년은 예산 401조 원에 실적 344.1조 원, 2024년은 예산 "
            "367조 원에 실적 336.5조 원이었습니다. 지금은 반대로 "
            "예산보다 더 걷히는 국면입니다.",
            "총국세 기준입니다. 관세청이 걷는 관세가 들어 있어 국세청 "
            "국세통계의 세목별 세수보다 해마다 몇 조 원 많습니다. "
            "국세 징수 현황 차트들과 숫자를 섞으면 안 됩니다.",
            "전망은 API 로 받을 수 없어 발표 자료를 보고 손으로 "
            "적습니다. 새 전망이 나오면 어댑터를 고쳐야 합니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {CID} {len(years)}점 {years[0]}~{years[-1]}")
    print(f"    실적: {lastact}년까지, 끝값 {base}조")
    print(f"    전망: " + ", ".join(f"{y}년 {FORECAST[y][0]}조"
                                   for y in sorted(FORECAST)))
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    ov.setdefault(CID, {}).update(out)
    ov[CID].pop("revised", None)
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))
    print("-> data/overrides.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

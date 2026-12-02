#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""나라 전체 실질소득과 가구 실질소득을 한 그림에 놓는다.

  python3 scripts/gdi_household.py            # 미리보기
  python3 scripts/gdi_household.py --apply

무엇을 보여주는가.
  나라 전체가 버는 돈과 한 가구가 버는 돈이 같이 가는지 본다.
  2024년까지는 둘이 비슷하게 움직였는데 2026년 들어 벌어진다.
  반도체 값이 오르면서 교역조건이 좋아진 몫이 나라 소득에는
  잡히지만 가구 소득으로는 넘어오지 않은 구간이다.

왜 실질 GDP 가 아니라 실질 GDI 인가.
  실질 GDP 는 얼마나 만들었는지를 재고 실질 GDI 는 그걸 팔아서
  얼마나 벌었는지를 잰다. 둘의 차이가 교역조건이다. 수출품 값이
  오르고 수입품 값이 내리면 같은 양을 만들어도 더 번다. 가구 소득과
  견주려는 것이 '번 돈' 이므로 GDI 를 쓴다.

단위가 다른 둘을 어떻게 포개는가.
  나라 소득은 십억 원이고 가구 소득은 월평균 만 원이다. 그대로는
  한 축에 못 올린다. 기준 분기를 100 으로 둔 지수로 바꿔 포갠다.

계절성을 어떻게 다루는가.
  가구 소득은 분기마다 크게 출렁인다. 2분기가 늘 낮다. 나라 소득도
  원계열은 출렁인다. 둘 다 4분기 이동평균을 내서 계절을 걷어낸다.
  한쪽만 계절조정 자료를 쓰면 기준이 섞이므로 둘 다 원계열에서
  같은 방식으로 처리한다.

  그래서 이 차트의 지수는 특정 두 분기를 직접 견준 변화율과 다르다.
  2024년 3분기와 2026년 3분기를 직접 견주면 나라 소득은 22.0%
  늘었고 가구 소득은 0.6% 줄었다. 이 차트의 지수로는 각각 14.7%
  증가와 1.8% 증가다. 둘 다 맞는 숫자이고 재는 방식이 다르다.
  글에 쓸 때 어느 쪽인지 밝혀야 한다. 검산 3이 그 숫자가 바뀌지
  않았는지 본다.
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

SLIDE = "manual-gdi-household"
SRC_CID = "c2440"              # 가구 월평균 소득, 명목과 실질
STAT, ITEM = "200Y106", "1600"  # 원계열 실질 국내총소득(GDI)
URL = "https://ecos.bok.or.kr/"
NATION, HOUSE = "#2a5ca8", "#c0322f"
BASE = "2019-Q4"               # 지수 기준. 4분기 이동평균의 첫 유효 분기
A, B = "2024-Q3", "2026-Q3"    # 검산 3이 보는 두 분기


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


def ecos(key, tries=3):
    end = str(datetime.datetime.now(KST).year) + "Q4"
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
         f"1/500/{STAT}/Q/2015Q1/{end}/{ITEM}")
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if "StatisticSearch" not in d:
                raise RuntimeError(str(d)[:160])
            v = {r["TIME"]: float(r["DATA_VALUE"]) for r in
                 d["StatisticSearch"]["row"]
                 if r.get("DATA_VALUE") not in (None, "", "-")}
            if len(v) < 30:
                raise RuntimeError(f"{len(v)}분기뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{STAT}/{ITEM} 을 받지 못했다: {last}")


def ma4(seq):
    out = []
    for i, _ in enumerate(seq):
        w = seq[i - 3:i + 1]
        out.append(None if i < 3 or any(x is None for x in w)
                   else sum(w) / 4)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("ECOS_API_KEY")
    if not key:
        print("ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    gdi = ecos(key)
    print(f"    ECOS {STAT}/{ITEM} 실질 GDI {len(gdi)}분기")

    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    src = {i["id"]: i for i in items if i.get("id")}.get(SRC_CID)
    if not src:
        print(f"  {SRC_CID} 를 찾지 못했다")
        return 1
    qs = [str(x) for x in src["labels"]]
    hh = dict(zip(qs, src["series"][1]))        # 실질 소득

    # ---- 검산 1. 두 자료가 같은 분기를 덮는가 ---------------------
    miss = [q for q in qs if q.replace("-Q", "Q") not in gdi]
    if miss:
        print(f"  검산 실패: 실질 GDI 에 없는 분기가 있다 {miss[:6]}")
        return 1
    if len(qs) < 24:
        print(f"  검산 실패: 분기가 {len(qs)}개뿐이다")
        return 1
    print(f"    검산 통과: {qs[0]}~{qs[-1]} {len(qs)}분기를 둘 다 덮는다")

    gs = [gdi[q.replace("-Q", "Q")] for q in qs]
    hs = [hh.get(q) for q in qs]
    gm, hm = ma4(gs), ma4(hs)

    # ---- 검산 2. 기준 분기가 쓸 수 있는가 -------------------------
    if BASE not in qs:
        print(f"  검산 실패: 기준 분기 {BASE} 가 자료에 없다")
        return 1
    bi = qs.index(BASE)
    if gm[bi] is None or hm[bi] is None:
        print(f"  검산 실패: 기준 분기 {BASE} 의 이동평균이 비어 있다. "
              f"BASE 를 뒤로 옮겨라")
        return 1
    print(f"    검산 통과: 기준 분기 {BASE} 로 지수를 맞춘다")

    # ---- 검산 3. 두 분기를 직접 견준 값이 그대로인가 --------------
    for q in (A, B):
        if q not in qs:
            print(f"  검산 실패: {q} 가 자료에 없다. A/B 를 고쳐라")
            return 1
    ia, ib = qs.index(A), qs.index(B)
    graw = (gs[ib] / gs[ia] - 1) * 100
    hraw = (hs[ib] / hs[ia] - 1) * 100
    if not 18 <= graw <= 26 or not -4 <= hraw <= 2:
        print(f"  검산 실패: {A}->{B} 변화가 알던 값과 멀다 "
              f"(나라 {graw:+.1f}%, 가구 {hraw:+.1f}%)")
        return 1
    print(f"    검산 통과: {A}->{B} 직접 비교로 나라 {graw:+.1f}%, "
          f"가구 {hraw:+.1f}%")

    # ---- 검산 4. 끝에서 나라 소득이 가구를 앞서는가 ---------------
    gi = [None if v is None else round(v / gm[bi] * 100, 1) for v in gm]
    hi = [None if v is None else round(v / hm[bi] * 100, 1) for v in hm]
    gap = round(gi[-1] - hi[-1], 1)
    if gap <= 0:
        print(f"  검산 실패: 끝 분기에 나라 소득이 가구보다 낮다 "
              f"({gi[-1]} vs {hi[-1]}). 글이 전제한 그림과 다르다")
        return 1
    print(f"    검산 통과: 끝 분기 지수 나라 {gi[-1]}, 가구 {hi[-1]}, "
          f"격차 {gap}포인트")

    ga, ha = gi[ia], hi[ia]
    item = {
        "slide": SLIDE, "category": "지속가능한 성장",
        "title": "나라 전체 실질소득과 가구 실질소득",
        "labels": qs,
        "series": [gi, hi],
        "seriesNames": ["나라 전체 실질소득(GDI)", "가구 실질소득"],
        "seriesColors": [NATION, HOUSE],
        "unit": f"{BASE}=100", "vizType": "line",
        "source": (f"한국은행 ECOS 국민계정 실질 국내총소득({STAT}, "
                   f"원계열)과 국가데이터처 가계동향조사 가구 월평균 "
                   f"실질소득. 둘 다 4분기 이동평균을 내서 계절을 "
                   f"걷어낸 뒤 {BASE}를 100으로 맞춘 지수. "
                   f"{qs[0]}~{qs[-1]}. 단위: 지수."),
        "sourceUrl": URL,
        "notes": [
            f"{BASE}를 100으로 둔 지수입니다. {A}까지는 나라 "
            f"{ga}, 가구 {ha}로 비슷하게 갔는데 {qs[-1]}에는 "
            f"{gi[-1]}과 {hi[-1]}로 벌어집니다. 격차가 {gap}포인트"
            f"입니다.",
            f"{A}과 {B}를 직접 견주면 나라 전체 실질소득은 "
            f"{graw:+.1f}%이고 가구 실질소득은 {hraw:+.1f}%입니다. "
            f"이 차트의 지수는 4분기 이동평균이어서 "
            f"{gi[ib] - ga:+.1f}포인트와 {hi[ib] - ha:+.1f}포인트로 "
            f"나옵니다. 둘 다 맞는 숫자이고 재는 방식이 다릅니다. "
            f"인용할 때 어느 쪽인지 밝혀야 합니다.",
            "실질 GDP 가 아니라 실질 GDI 입니다. 실질 GDP 는 얼마나 "
            "만들었는지를 재고 실질 GDI 는 그걸 팔아서 얼마나 벌었는지를 "
            "잽니다. 둘의 차이가 교역조건입니다. 수출품 값이 오르면 같은 "
            "양을 만들어도 더 법니다.",
            "가구 소득은 전국 1인 이상 가구의 월평균이고 2020년 가격 "
            "기준입니다. 가구원 수가 줄면 가구당 소득이 제자리여도 "
            "1인당으로는 늘 수 있습니다.",
            "둘 다 원계열에 4분기 이동평균을 냈습니다. 한쪽만 계절조정 "
            "자료를 쓰면 기준이 섞입니다.",
            "가계동향조사는 2019년에 표본과 조사 방식을 바꿨습니다. "
            "그래서 이 차트가 2019년부터입니다. 그 전과 이어 붙이면 "
            "안 됩니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {SLIDE} {len(qs)}점 {qs[0]}~{qs[-1]}")
    for q, x, y in list(zip(qs, gi, hi))[-6:]:
        print(f"    {q}  나라 {x}  가구 {y}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    prev = idx.get(SLIDE)
    if prev:
        keep = {k: prev[k] for k in ("id",) if k in prev}
        prev.clear()
        prev.update(item)
        prev.update(keep)
    else:
        doc["items"].append(item)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""피용자보수비율과, 임금과 이윤의 크기 비교.

  python3 scripts/labor_share.py            # 미리보기
  python3 scripts/labor_share.py --apply

두 차트를 한 어댑터가 맡는다.

  피용자보수비율            한국은행 공표값, 1970년 이후 연간
  상반기 피용자보수와 총영업잉여   금액, 2010년 이후

왜 둘을 같이 두는가.
  비율 하나만 보면 분자와 분모 중 무엇이 움직였는지 알 수 없다.
  비율이 떨어질 때 임금이 줄어서인지 이윤이 늘어서인지는 금액을
  봐야 갈린다. 2026년이 그 경우다. 임금도 늘었는데 이윤이 훨씬 더
  늘어서 비율이 내려간다.

두 비율을 섞지 말 것.
  한국은행이 공표하는 피용자보수비율(200Y101/7010200)의 분모는
  요소비용 국민소득이다. 고정자본소모를 뺀 순 개념이라 2025년에
  66.8% 다.

  이 어댑터가 두 번째 차트에서 쓰는 금액은 총영업잉여(200Y161/6012)
  이고 고정자본소모가 들어 있다. 피용자보수를 그 둘의 합으로 나누면
  2025년 상반기에 52.7% 가 나온다. 66.8% 와 52.7% 는 같은 것을
  다르게 잰 값이다. 한 문장에 섞으면 안 된다. 그래서 두 번째 차트는
  비율을 그리지 않고 금액만 그린다.

왜 상반기인가.
  연간 금액은 2025년까지만 나온다. 2026년의 변화를 보려면 상반기끼리
  견주는 수밖에 없다. 상반기는 1분기와 2분기의 합이다. 계절조정이
  아니라 원계열을 쓰므로 상반기끼리만 견줘야 한다.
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

RATIO_STAT, RATIO_ITEM = "200Y101", "7010200"
AMT_STAT = "200Y161"
COMP, OPER, NGDP = "6011", "6012", "6014"
URL = "https://ecos.bok.or.kr/"
BLUE, RED = "#2a5ca8", "#c0322f"

S_RATIO, S_AMT = "manual-labor-share", "manual-comp-vs-profit"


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


def ecos(key, stat, item, cyc, s, e, tries=3):
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
         f"1/800/{stat}/{cyc}/{s}/{e}/{item}")
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if "StatisticSearch" not in d:
                raise RuntimeError(str(d)[:160])
            v = {r["TIME"]: float(r["DATA_VALUE"]) for r in
                 d["StatisticSearch"]["row"]
                 if r.get("DATA_VALUE") not in (None, "", "-")}
            if not v:
                raise RuntimeError("빈 응답")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{stat}/{item} 을 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("ECOS_API_KEY")
    if not key:
        print("ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    nowy = datetime.datetime.now(KST).year

    rat = ecos(key, RATIO_STAT, RATIO_ITEM, "A", "1970", str(nowy))
    ry = sorted(rat)
    print(f"    피용자보수비율 {len(ry)}해 {ry[0]}~{ry[-1]} "
          f"(끝해 {rat[ry[-1]]}%)")

    cq = ecos(key, AMT_STAT, COMP, "Q", "2010Q1", f"{nowy}Q4")
    oq = ecos(key, AMT_STAT, OPER, "Q", "2010Q1", f"{nowy}Q4")
    gq = ecos(key, AMT_STAT, NGDP, "Q", "2010Q1", f"{nowy}Q4")

    def half(d, y):
        a1, a2 = d.get(f"{y}Q1"), d.get(f"{y}Q2")
        return None if a1 is None or a2 is None else a1 + a2

    hy = [str(y) for y in range(2010, nowy + 1)
          if half(cq, y) and half(oq, y) and half(gq, y)]
    hc = {y: half(cq, int(y)) / 1000 for y in hy}
    ho = {y: half(oq, int(y)) / 1000 for y in hy}
    hg = {y: half(gq, int(y)) / 1000 for y in hy}
    print(f"    상반기 금액 {len(hy)}해 {hy[0]}~{hy[-1]}")

    # ---- 검산 1. 비율이 0~100 안인가 -----------------------------
    bad = [(y, v) for y, v in rat.items() if not 30 <= v <= 90]
    if bad:
        print(f"  검산 실패: 비율이 터무니없다 {bad[:5]}")
        return 1
    print(f"    검산 통과: {len(ry)}해 모두 30~90% 안")

    # ---- 검산 2. 최고가 2023년인가 -------------------------------
    top = max(ry, key=lambda y: rat[y])
    if top != "2023":
        print(f"  검산 실패: 최고가 2023년이 아니라 {top}년 "
              f"({rat[top]}%)이다. 글이 전제한 그림과 다르다")
        return 1
    print(f"    검산 통과: 최고 {top}년 {rat[top]}%")

    # ---- 검산 3. 연간 낙폭이 상식 범위인가 ------------------------
    drops = [round(rat[ry[i]] - rat[ry[i - 1]], 1) for i in range(1, len(ry))]
    if min(drops) < -5 or max(drops) > 5:
        print(f"  검산 실패: 한 해 변동이 5%포인트를 넘는다 "
              f"(최저 {min(drops)}, 최고 {max(drops)})")
        return 1
    worst = min(drops)
    wy = ry[1 + drops.index(worst)]
    print(f"    검산 통과: 역대 최대 낙폭은 {wy}년 {worst}%포인트")

    # ---- 검산 4. 끝 상반기에 이윤이 임금을 앞서는가 ---------------
    ly = hy[-1]
    flip = [y for y in hy if ho[y] > hc[y]]
    print(f"    검산 메모: 상반기 기준 이윤이 임금보다 큰 해 {flip}")
    if ho[ly] <= hc[ly]:
        print(f"  검산 주의: {ly} 상반기는 아직 임금이 더 크다 "
              f"(임금 {hc[ly]:,.1f}조, 이윤 {ho[ly]:,.1f}조). "
              f"비고 문장을 손봐야 한다")
    prev = hy[-2]
    dg = hg[ly] - hg[prev]
    dc = hc[ly] - hc[prev]
    do = ho[ly] - ho[prev]
    print(f"    {prev}->{ly} 상반기 명목GDP +{dg:,.1f}조, "
          f"임금 +{dc:,.1f}조({dc / dg * 100:.1f}%), "
          f"이윤 +{do:,.1f}조({do / dg * 100:.1f}%)")

    low = min(ry[-20:], key=lambda y: rat[y])
    item_ratio = {
        "slide": S_RATIO, "category": "노동",
        "title": "피용자보수비율",
        "labels": ry,
        "series": [[rat[y] for y in ry]],
        "seriesNames": ["피용자보수비율"],
        "seriesColors": [BLUE],
        "unit": "%", "vizType": "line",
        "source": (f"한국은행 ECOS 주요지표({RATIO_STAT}) 피용자보수비율, "
                   f"{ry[0]}~{ry[-1]}년. 요소비용 국민소득에서 "
                   f"피용자보수가 차지하는 비율. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{ry[-1]}년 {rat[ry[-1]]}%입니다. 가장 높았던 해는 "
            f"{top}년 {rat[top]}%입니다.",
            "분모는 요소비용 국민소득입니다. 피용자보수와 영업잉여를 "
            "더한 값이고 고정자본소모를 뺀 순 개념입니다. 고정자본소모가 "
            "들어간 총영업잉여로 나누면 50% 안팎으로 훨씬 낮게 나옵니다. "
            "두 숫자를 섞으면 안 됩니다.",
            f"한 해에 가장 크게 떨어진 것은 {wy}년 {worst}%포인트입니다. "
            f"이 비율은 해마다 1~2%포인트 안에서 움직입니다.",
            "자영업자의 소득이 영업잉여로 잡힙니다. 자영업 비중이 큰 "
            "나라일수록 이 비율이 낮게 나오고, 자영업자가 줄면 비율이 "
            "올라갑니다. 임금 몫의 변화로만 읽으면 안 됩니다.",
            "임금과 이윤의 금액은 따로 차트가 있습니다. 비율이 내려갈 "
            "때 임금이 줄어서인지 이윤이 늘어서인지는 금액을 봐야 "
            "갈립니다.",
        ],
        "updated": ymd,
    }

    item_amt = {
        "slide": S_AMT, "category": "노동",
        "title": "상반기 피용자보수와 총영업잉여",
        "labels": hy,
        "series": [[round(hc[y], 1) for y in hy],
                   [round(ho[y], 1) for y in hy]],
        "seriesNames": ["피용자보수", "총영업잉여"],
        "seriesColors": [BLUE, RED],
        "unit": "조 원", "vizType": "line",
        "source": (f"한국은행 ECOS 부가가치 항목별 명목 GDP"
                   f"({AMT_STAT}, 원계열) 1분기와 2분기의 합, "
                   f"{hy[0]}~{hy[-1]}년. 단위: 조 원."),
        "sourceUrl": URL,
        "notes": [
            f"{ly}년 상반기 피용자보수는 {hc[ly]:,.1f}조 원이고 "
            f"총영업잉여는 {ho[ly]:,.1f}조 원입니다. "
            f"{prev}년 상반기에는 {hc[prev]:,.1f}조 원과 "
            f"{ho[prev]:,.1f}조 원이었습니다.",
            f"{prev}년에서 {ly}년 사이 상반기 명목 국내총생산이 "
            f"{dg:,.1f}조 원 늘었습니다. 그 가운데 피용자보수로 간 것이 "
            f"{dc:,.1f}조 원({dc / dg * 100:.1f}%)이고 총영업잉여로 간 "
            f"것이 {do:,.1f}조 원({do / dg * 100:.1f}%)입니다.",
            "상반기끼리만 견주십시오. 계절조정을 하지 않은 원계열이라 "
            "1분기와 2분기의 합입니다. 연간 금액과 직접 견주면 안 "
            "됩니다.",
            "총영업잉여에는 고정자본소모가 들어 있고 자영업자의 소득도 "
            "들어 있습니다. 기업 이윤만을 뜻하지 않습니다.",
            "피용자보수비율 차트와 분모가 다릅니다. 이 두 금액으로 낸 "
            "비율은 공표 피용자보수비율보다 10%포인트 이상 낮게 "
            "나옵니다. 섞으면 안 됩니다.",
        ],
        "updated": ymd,
    }

    for it in (item_ratio, item_amt):
        print(f"\n  {it['slide']} {len(it['labels'])}점 "
              f"{it['labels'][0]}~{it['labels'][-1]}")
        for s, nm in zip(it["series"], it["seriesNames"]):
            print(f"    {nm}: {s[0]} -> {s[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in (item_ratio, item_amt):
        prev2 = idx.get(it["slide"])
        if prev2:
            keep = {k: prev2[k] for k in ("id",) if k in prev2}
            prev2.clear()
            prev2.update(it)
            prev2.update(keep)
        else:
            doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

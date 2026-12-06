#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가계금융복지조사 마이크로데이터로 만든 순자산 백분위 두 장.

  python3 scripts/networth_percentile.py            # 미리보기
  python3 scripts/networth_percentile.py --apply

  순자산 상위 1%와 하위 50%의 점유율
  순자산 백분위별 평균 순자산

읽는 자료.
  data/mdis_networth.json 하나다. 원자료가 아니라 100분위 집계다.
  개별 가구 자료는 들어 있지 않다. 국가통계자료 제공 및 이용에
  관한 규정 제17조가 제공받은 원자료를 활용이 끝난 뒤 폐기하도록
  정하고 있어서, 저장소에는 집계만 둔다.

집계를 다시 만드는 법.
  MDIS(mdis.mods.go.kr) 다운로드 서비스에서 소득·소비·자산 ->
  가계금융복지조사 -> 가구마스터(제공)를 연도별로 받는다. 한 번에
  다섯 해까지만 고를 수 있어 두 번에 나눠 받는다. 항목은 전부,
  형식은 CSV(항목명포함). 받은 CSV를 한 폴더에 풀고
  scripts/_mdis_build.py 의 머리글대로 돌리면 이 JSON 이 나온다.
  가중값과 순자산, 순자산10분위코드 세 열만 쓴다.

분위를 나누는 법.
  순자산 오름차순으로 세운 뒤 가중값을 누적해 전체 가중합의
  1%씩 잘랐다. 한 가구의 가중값이 경계에 걸치면 걸친 만큼
  나눠 양쪽에 넣었다. 이 방식이 통계청과 같은지는 파일에 들어
  있는 순자산10분위코드로 낸 점유율과 대조해 확인했다. 검산 2가
  그걸 본다.

왜 100분위인가.
  공표 통계는 순자산을 10분위까지만 준다. 상위 10% 안쪽이
  보이지 않는다. 표본이 2만 가구라 100분위는 칸마다 150에서
  230가구가 들어간다. 그보다 잘게 쪼개면 칸이 비어 간다.
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

SRC = os.path.join(DATA, "mdis_networth.json")
URL = "https://mdis.mods.go.kr/"
S_CROSS = "manual-networth-top1-bottom50"
S_CURVE = "manual-networth-percentile-curve"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    if not os.path.exists(SRC):
        print(f"  {SRC} 가 없다. 머리글의 다시 만드는 법을 보라")
        return 2
    doc = json.load(open(SRC, encoding="utf-8"))
    Y = doc["years"]
    ys = sorted(Y)
    nb = doc.get("bins", 100)

    # ---- 검산 1. 칸 수와 칸마다의 표본 ---------------------------
    for y in ys:
        r = Y[y]
        if not (len(r["val"]) == len(r["wt"]) == len(r["ns"]) == nb):
            print(f"  검산 실패: {y}년 칸 수가 {nb}이 아니다")
            return 1
        if min(r["ns"]) < 30:
            print(f"  검산 실패: {y}년에 표본 {min(r['ns'])}가구짜리 칸이 "
                  f"있다. 이 정도면 칸을 더 넓혀야 한다")
            return 1
    lo = min(min(Y[y]["ns"]) for y in ys)
    hi = max(max(Y[y]["ns"]) for y in ys)
    print(f"    검산 통과: {len(ys)}해 모두 {nb}칸, 칸마다 표본 "
          f"{lo}에서 {hi}가구")

    # ---- 검산 2. 직접 나눈 분위가 공표 분위 코드와 맞는가 --------
    bad = []
    for y in ys:
        r = Y[y]
        k = nb // 10
        mine = sum(r["val"][-k:]) / r["value_total"] * 100
        if abs(mine - r["code_top_decile_share"]) > 0.1:
            bad.append((y, round(mine, 2), r["code_top_decile_share"]))
    if bad:
        print(f"  검산 실패: 직접 나눈 상위 10%가 파일의 분위 코드와 "
              f"다르다 {bad[:3]}")
        return 1
    print(f"    검산 통과: 직접 나눈 상위 10%가 분위 코드와 "
          f"0.1%포인트 안에서 같다")

    # ---- 검산 3. 칸 가중합이 고른가 ------------------------------
    for y in ys:
        r = Y[y]
        tgt = r["weight_total"] / nb
        off = max(abs(w - tgt) for w in r["wt"]) / tgt * 100
        if off > 1.0:
            print(f"  검산 실패: {y}년 칸 가중합이 {off:.1f}% 어긋난다")
            return 1
    print("    검산 통과: 칸마다의 가중 가구 수가 고르다")

    y0, y1 = ys[0], ys[-1]
    sh = lambda y, a, b: (sum(Y[y]["val"][a:b]) / Y[y]["value_total"] * 100)

    t1 = [round(sh(y, nb - 1, nb), 2) for y in ys]
    b50 = [round(sh(y, 0, nb // 2), 2) for y in ys]
    t10 = [round(sh(y, nb - nb // 10, nb), 2) for y in ys]

    cross = next((ys[i] for i in range(len(ys)) if t1[i] > b50[i]), None)
    src = (f"국가데이터처 가계금융복지조사 공공용 마이크로데이터"
           f"(MDIS)를 가중값으로 {nb}분위로 나눠 계산. 순자산 기준, "
           f"조사 연도 {y0}~{y1}년.")
    caveat = [
        f"공표 통계는 순자산을 10분위까지만 줍니다. 그 안쪽을 보려고 "
        f"원자료를 받아 직접 나눴습니다. 같은 방식으로 낸 상위 10% "
        f"점유율이 자료에 들어 있는 분위 코드와 0.1%포인트 안에서 "
        f"맞는 것을 확인했습니다.",
        f"표본 약 2만 가구를 {nb}칸으로 나눈 것이라 칸마다 "
        f"{lo}에서 {hi}가구가 들어갑니다. 공표된 수치도 상대표준오차가 "
        f"1.0%에서 25.0%인 표본조사 결과이고, 칸을 잘게 쪼개면 그만큼 "
        f"흔들립니다.",
        "자산은 조사원이 면접으로 시장가격을 묻는 방식입니다. 소득은 "
        "2017년 조사부터 행정자료로 보완하지만 자산은 보완이 "
        "없습니다. 자산이 많은 가구가 응답하지 않거나 적게 답하는 "
        "만큼은 보정되지 않습니다.",
        "연도는 조사 연도이고 자산은 그해 3월 31일 기준입니다.",
        "가구 단위입니다. 사람 단위인 국세청 근로소득 백분위와 "
        "숫자를 바로 견주면 안 됩니다.",
    ]

    it_cross = {
        "slide": S_CROSS, "category": "젠더와 격차",
        "title": "순자산 상위 1%와 하위 50%의 점유율",
        "labels": ys, "series": [t1, b50],
        "seriesNames": ["상위 1%", "하위 50%"],
        "seriesColors": ["#c0322f", "#2a5ca8"],
        "unit": "%", "vizType": "line",
        "source": src + " 전체 순자산에서 차지하는 몫. 단위: %.",
        "sourceUrl": URL,
        "notes": [
            f"{y1}년 조사에서 상위 1%가 전체 순자산의 {t1[-1]:.2f}%를, "
            f"하위 50%가 {b50[-1]:.2f}%를 갖고 있습니다. 가구의 절반이 "
            f"가진 몫이 100분의 1이 가진 몫보다 적습니다.",
            f"{y0}년에는 {t1[0]:.2f}%와 {b50[0]:.2f}%로 하위 50%가 "
            f"더 많았습니다."
            + (f" {cross}년 조사에서 뒤집혔습니다." if cross else ""),
            f"같은 기간 상위 10%는 {t10[0]:.2f}%에서 {t10[-1]:.2f}%로 "
            f"올랐습니다.",
            "상위 1%는 가구의 100분의 1이고 하위 50%는 절반입니다. "
            "사람 수가 쉰 배 다릅니다.",
        ] + caveat,
        "updated": ymd,
    }

    r = Y[y1]
    avg = [r["val"][i] / r["wt"][i] for i in range(nb)]
    labels = [f"하위 {i + 1}%" for i in range(nb - 1)] + ["상위 1%"]
    mid = avg[nb // 2]
    it_curve = {
        "slide": S_CURVE, "category": "젠더와 격차",
        "title": "순자산 백분위별 평균 순자산",
        "labels": labels, "series": [[round(v) for v in avg]],
        "seriesNames": [f"{y1}년 조사 평균 순자산"],
        "seriesColors": ["#2a5ca8"],
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 공공용 "
                   f"마이크로데이터(MDIS)를 가중값으로 {nb}분위로 나눠 "
                   f"계산. {y1}년 조사, 칸마다의 평균. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            "왼쪽이 적게 가진 쪽이고 오른쪽이 많이 가진 쪽입니다. "
            "맨 오른쪽 한 칸이 상위 1%입니다.",
            f"맨 오른쪽 상위 1% 칸이 {avg[-1]:,.0f}만 원입니다. 바로 "
            f"왼쪽 칸은 {avg[-2]:,.0f}만 원으로 절반에 못 미칩니다.",
            f"맨 왼쪽 하위 1% 칸은 {avg[0]:,.0f}만 원입니다. 부채가 "
            f"자산보다 많은 가구입니다.",
            f"가운데 하위 51% 칸은 {mid:,.0f}만 원이고 전체 평균 "
            f"{r['avg']:,.0f}만 원의 절반 수준입니다.",
            "누적이 아니라 각 1%포인트 구간의 평균입니다.",
        ] + caveat,
        "updated": ymd,
    }

    for it in (it_cross, it_curve):
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점")
        for nm, se in zip(it["seriesNames"], it["series"]):
            print(f"    {nm}: {se[0]} -> {se[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    d = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in d["items"] if i.get("slide")}
    for it in (it_cross, it_curve):
        prev = idx.get(it["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear(); prev.update(it); prev.update(keep)
        else:
            d["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1); fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

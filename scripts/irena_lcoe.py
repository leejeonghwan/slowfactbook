#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""태양광과 육상풍력 균등화발전비용(m-0045).

  python3 scripts/irena_lcoe.py            # 미리보기
  python3 scripts/irena_lcoe.py --apply

출처.
  국제재생에너지기구(IRENA) 『Renewable Power Generation Costs in 2024』
  (2025년 7월 발간)의 그림 3.8(태양광)과 그림 2.15(육상풍력)에 찍힌 세계
  가중평균 균등화발전비용(LCOE)이다. 2010년부터 2024년까지 열다섯 해다.

왜 캐시를 읽나.
  IRENA 는 이 수치를 PDF 보고서와 유료 데이터베이스로만 낸다. 엠버처럼
  공개 CSV 를 받아 자동으로 갱신할 길이 없다. 보고서에서 뽑은 값을
  data/irena_lcoe.json 에 넣어 두고 그것을 읽는다. 새 보고서가 나오면
  캐시만 갈아 끼우면 된다.

수치를 어떻게 확인했나.
  그림에 찍힌 값을 연도 순으로 읽은 뒤, 같은 보고서 표 S1 의 2010년과
  2024년 값(태양광 0.417과 0.043, 육상풍력 0.113과 0.034) 및 표에 적힌
  하락률(-90%, -70%)과 맞춰 보았다. 둘이 어긋나면 멈춘다.

단위.
  원문은 킬로와트시당 달러다. 읽기 좋도록 1,000을 곱해 메가와트시당
  달러로 적는다. 2024년 불변 달러 기준이라 물가 상승분이 이미 빠져 있다.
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
SRC = os.path.join(DATA, "irena_lcoe.json")
URL = "https://www.irena.org/Publications"

# 표 S1 로 맞춰 보는 못.
PINS = {"solar_pv": (0.417, 0.043, 0.90), "onshore_wind": (0.113, 0.034, 0.70)}
NAMES = {"solar_pv": ("태양광", "#e0a63c"),
         "onshore_wind": ("육상풍력", "#2a5ca8")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    if not os.path.exists(SRC):
        print(f"  {SRC} 가 없다")
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    yrs = d["years"]
    L = d["lcoe"]
    print(f"    캐시: {d['report']} ({d['published']}), "
          f"{yrs[0]}~{yrs[-1]} {len(yrs)}해")

    # ---- 검산 1. 길이가 맞는가 ----------------------------------
    for k, v in L.items():
        if len(v) != len(yrs):
            print(f"  검산 실패: {k} 가 {len(v)}개로 해 수와 다르다")
            return 1
    print(f"    검산 통과: 두 계열 모두 {len(yrs)}개로 해 수와 같다")

    # ---- 검산 2. 표 S1 과 맞는가 --------------------------------
    for k, (a0, a1, drop) in PINS.items():
        v = L[k]
        if abs(v[0] - a0) > 0.0005 or abs(v[-1] - a1) > 0.0005:
            print(f"  검산 실패: {k} 끝값이 표와 다르다 "
                  f"{v[0]}/{v[-1]} vs {a0}/{a1}")
            return 1
        got = 1 - v[-1] / v[0]
        if abs(got - drop) > 0.01:
            print(f"  검산 실패: {k} 하락률이 {got:.1%} 로 표의 "
                  f"{drop:.0%} 와 다르다")
            return 1
    print("    검산 통과: 두 계열의 끝값과 하락률이 보고서 표 S1 과 같다")

    # ---- 검산 3. 태양광이 더 가파르게 떨어졌는가 ------------------
    ds = 1 - L["solar_pv"][-1] / L["solar_pv"][0]
    dw = 1 - L["onshore_wind"][-1] / L["onshore_wind"][0]
    if ds <= dw:
        print(f"  검산 실패: 태양광 하락률 {ds:.0%} 가 육상풍력 "
              f"{dw:.0%} 보다 크지 않다")
        return 1
    print(f"    검산 통과: 태양광 {ds:.0%} 가 육상풍력 {dw:.0%} 보다 "
          f"가파르게 떨어졌다")

    labels = [str(y) for y in yrs]
    mwh = {k: [round(x * 1000) for x in v] for k, v in L.items()}
    s, w = mwh["solar_pv"], mwh["onshore_wind"]
    cross = [yrs[i] for i in range(len(yrs)) if s[i] < w[i]]
    lo = min(range(len(yrs)), key=lambda i: s[i])

    it = {
        "slide": "m-0045", "category": "기후와 에너지",
        "title": "태양광과 육상풍력 발전비용",
        "labels": labels,
        "series": [s, w],
        "seriesNames": [NAMES["solar_pv"][0] + ".",
                        NAMES["onshore_wind"][0] + "."],
        "seriesColors": [NAMES["solar_pv"][1], NAMES["onshore_wind"][1]],
        "unit": "달러", "vizType": "line",
        "source": (f"국제재생에너지기구(IRENA) 『{d['report']}』"
                   f"({d['published'][:4]}년 {int(d['published'][5:])}월), "
                   f"세계 가중평균 균등화발전비용(LCOE). "
                   f"{yrs[0]}~{yrs[-1]}년. 단위: 달러/MWh, "
                   f"{d['currency'][:4]}년 불변 가격."),
        "sourceUrl": URL,
        "notes": [
            f"{yrs[-1]}년 태양광은 메가와트시당 {s[-1]}달러, 육상풍력은 "
            f"{w[-1]}달러입니다. {yrs[0]}년에는 태양광이 {s[0]}달러, "
            f"육상풍력이 {w[0]}달러였습니다.",
            f"열다섯 해 동안 태양광은 {ds:.0%}, 육상풍력은 {dw:.0%} "
            f"떨어졌습니다. 태양광이 처음에 네 배 가까이 비쌌던 것이 "
            f"이제는 비슷해졌습니다.",
            (f"태양광이 육상풍력보다 싸진 것은 {cross[0]}년입니다."
             if cross else
             "태양광은 아직 육상풍력보다 비쌉니다. 다만 차이가 "
             f"{yrs[0]}년 {s[0] - w[0]}달러에서 {yrs[-1]}년 "
             f"{s[-1] - w[-1]}달러로 좁혀졌습니다."),
            f"태양광은 {yrs[lo]}년 {s[lo]}달러로 바닥을 찍고 "
            f"{yrs[-1]}년 {s[-1]}달러로 조금 올랐습니다. 금리가 오르면서 "
            f"금융비용이 늘어난 영향입니다. 균등화발전비용은 건설비와 "
            f"운영비뿐 아니라 자본비용도 함께 반영합니다.",
            f"{d['currency'][:4]}년 불변 달러입니다. 물가 상승분이 이미 "
            f"빠져 있어서 그해그해의 명목 가격과 다릅니다.",
            "균등화발전비용은 발전소가 평생 만들 전력량으로 평생 들어갈 "
            "비용을 나눈 값입니다. 전력망을 보강하거나 저장장치를 "
            "더하는 비용은 들어 있지 않습니다. 발전원끼리 견줄 때는 이 "
            "점을 감안해야 합니다.",
            "세계 가중평균입니다. 나라마다 일사량과 바람과 금리가 달라 "
            "편차가 큽니다. 같은 보고서가 2024년 태양광의 5분위와 "
            "95분위를 32달러와 122달러로 적습니다.",
            "IRENA가 해마다 보고서로만 내는 수치라 자동으로 갱신되지 "
            "않습니다. 새 보고서가 나오면 사람이 캐시를 갈아 끼웁니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {it['title']} {len(labels)}점 {labels[0]}~{labels[-1]}")
    for n, v in zip(it["seriesNames"], it["series"]):
        print(f"    {n:8s} {v[0]:>4} -> {v[-1]:>3} 달러/MWh")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    hit = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
    if hit:
        ex = items[hit[0]]
        keep = {k: ex[k] for k in ("slide", "id") if k in ex}
        items[hit[0]] = {**it, **keep}
    else:
        items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {it['slide']} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

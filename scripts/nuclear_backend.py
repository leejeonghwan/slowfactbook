#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""사용후핵연료 관리부담금(m-0046).

  python3 scripts/nuclear_backend.py            # 미리보기
  python3 scripts/nuclear_backend.py --apply

출처.
  기후에너지환경부 보도참고자료 「원전 사후처리 비용 현실화… 미래세대
  부담 줄인다」(2026년 1월 20일)에 실린 '원전 사후처리비용 산정 현황'
  표다. 2013년부터 2025년까지 두 해 간격으로 고시된 금액이 들어 있다.
  근거는 「방사성폐기물 관리비용 및 사용후핵연료관리부담금 등의 산정기준에
  관한 규정」이고, 기후에너지환경부 장관이 두 해마다 재검토해 고시한다.

왜 두 해 간격인가.
  규정이 두 해마다 재검토하도록 돼 있어서다. 해마다 바뀌는 값이 아니다.
  2013년에 정한 사용후핵연료 관리부담금은 고준위 방폐물 관리정책이
  확정되지 않았다는 이유로 2023년까지 다섯 차례 '유지' 고시됐고 2025년에
  처음 올랐다.

왜 캐시가 아니라 상수인가.
  열네 개 숫자뿐이고 두 해에 한 번 바뀐다. 받아 올 곳도 보도자료 PDF
  뿐이라 자동화할 거리가 없다. 다음 고시가 나오면 아래 표에 열을 하나
  더하면 된다.

검산.
  보도자료 본문이 적은 인상률(경수로 92.5%, 중수로 9.2%, 중저준위는
  2021년 대비 8.5%)이 표의 금액에서 그대로 나오는지 본다.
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

URL = ("https://www.korea.kr/briefing/pressReleaseView.do"
       "?newsId=156740496")

YEARS = [2013, 2015, 2017, 2019, 2021, 2023, 2025]
# 사용후핵연료 관리부담금, 만원/다발
PWR = [31981, 31981, 31981, 31981, 31981, 31981, 61552]   # 경수로
PHWR = [1320, 1320, 1320, 1320, 1320, 1320, 1441]         # 중수로
# 중저준위 방폐물 관리비용, 만원/드럼(200리터)
LOW = [1193, 1219, 1373, 1519, 1511, 1511, 1639]
# 원전해체 충당금, 억원/호기. 2025년은 노형별 9,300~12,070
DECOM = [6033, 6437, 7515, 8129, 8726, 8726, None]
DECOM25 = (9300, 12070)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    # ---- 검산 1. 보도자료가 적은 인상률이 나오는가 ---------------
    checks = [("경수로", PWR[-1] / PWR[-2] - 1, 0.925),
              ("중수로", PHWR[-1] / PHWR[-2] - 1, 0.092),
              ("중저준위", LOW[-1] / LOW[4] - 1, 0.085)]
    for nm, got, want in checks:
        if abs(got - want) > 0.003:
            print(f"  검산 실패: {nm} 인상률이 {got:.1%} 로 보도자료의 "
                  f"{want:.1%} 와 다르다")
            return 1
    print("    검산 통과: 경수로 92.5%, 중수로 9.2%, 중저준위 8.5% 가 "
          "금액에서 그대로 나온다")

    # ---- 검산 2. 동결 구간이 정말 동결인가 ------------------------
    if len(set(PWR[:-1])) != 1 or len(set(PHWR[:-1])) != 1:
        print("  검산 실패: 2013~2023 이 동결이 아니다")
        return 1
    print("    검산 통과: 경수로와 중수로 모두 2013년부터 2023년까지 "
          "같은 금액이다")

    # ---- 검산 3. 길이가 맞는가 ------------------------------------
    for nm, v in (("경수로", PWR), ("중수로", PHWR), ("중저준위", LOW),
                  ("해체충당금", DECOM)):
        if len(v) != len(YEARS):
            print(f"  검산 실패: {nm} 가 {len(v)}개로 해 수와 다르다")
            return 1
    print(f"    검산 통과: 네 계열 모두 {len(YEARS)}개로 해 수와 같다")

    labels = [f"{y}" for y in YEARS]
    eok = PWR[-1] / 10000                      # 만원 -> 억원
    it = {
        "slide": "m-0046", "category": "기후와 에너지",
        "title": "사용후핵연료 관리부담금",
        "labels": labels,
        "series": [PWR, PHWR],
        "seriesNames": ["경수로(왼쪽).", "중수로(오른쪽)."],
        "seriesColors": ["#8a6fb0", "#c87d3f"],
        "unit": "만 원", "vizType": "combo",
        "seriesKinds": ["bar", "line"], "seriesAxes": [0, 1],
        "source": ("기후에너지환경부 보도참고자료 「원전 사후처리 비용 "
                   "현실화… 미래세대 부담 줄인다」(2026년 1월 20일)의 "
                   "원전 사후처리비용 산정 현황. 사용후핵연료 다발 하나당 "
                   "금액, 2013~2025년 고시 기준. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"2025년 고시로 경수로는 다발당 {PWR[-1]:,}만 원, 곧 "
            f"{eok:.1f}억 원이 됐습니다. 중수로는 {PHWR[-1]:,}만 "
            f"원입니다.",
            f"경수로 부담금은 2013년 {PWR[0]:,}만 원으로 정해진 뒤 "
            f"2023년까지 다섯 차례 '유지'로 고시됐습니다. 열두 해 동안 "
            f"한 푼도 오르지 않다가 이번에 "
            f"{(PWR[-1] / PWR[0] - 1) * 100:.1f}% 올랐습니다.",
            "동결의 이유는 고준위 방폐물 관리정책이 확정되지 않았다는 "
            "것이었습니다. 2013년 10월부터 2015년 6월까지, 2019년 5월부터 "
            "2021년 4월까지 두 차례 공론화가 있었지만 결론이 나지 "
            "않았습니다.",
            f"같은 고시로 중저준위 방사성폐기물 관리비용은 200리터 드럼당 "
            f"{LOW[4]:,}만 원에서 {LOW[-1]:,}만 원으로 2021년 대비 8.5% "
            f"올랐고, 원전해체 충당금은 호기당 {DECOM[4]:,}억 원에서 "
            f"노형별로 {DECOM25[0]:,}억에서 {DECOM25[1]:,}억 원으로 "
            f"나뉘었습니다.",
            "이 인상으로 한국수력원자력이 연간 약 3,000억 원을 더 "
            "부담하게 되고(약 0.8조에서 1.1조 원) 원전 발전원가는 "
            "킬로와트시당 2~3원 오를 것으로 정부는 내다봤습니다.",
            "두 해마다 재검토해 고시하는 금액입니다. 해마다 바뀌는 값이 "
            "아니라서 가로축도 두 해 간격입니다.",
            "축이 둘입니다. 경수로는 왼쪽, 중수로는 오른쪽을 읽어야 "
            "합니다. 중수로 다발은 경수로보다 작고 한 번에 많이 쓰기 "
            "때문에 다발당 금액을 바로 견주면 안 됩니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {it['title']} {len(labels)}점 {labels[0]}~{labels[-1]}")
    for n, v in zip(it["seriesNames"], it["series"]):
        print(f"    {n:16s} {v[0]:>7,} -> {v[-1]:>7,} 만 원")
    print(f"    (참고) 중저준위 {LOW[0]:,} -> {LOW[-1]:,} 만원/드럼, "
          f"해체충당금 {DECOM[0]:,} -> {DECOM25[0]:,}~{DECOM25[1]:,} 억원")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    hit = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
    if hit:
        ex = items[hit[0]]
        # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
        # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
        # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
        same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
        if not same and ex.get("title") != it.get("title"):
            print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                  "골라라" % (it["slide"], ex.get("title")))
            return 1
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

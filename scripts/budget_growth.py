#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""정부 총지출 증가율. c0300 에서 계산해 그린다.

  python3 scripts/budget_growth.py            # 미리보기
  python3 scripts/budget_growth.py --apply

왜 따로 받지 않는가.
  이 차트의 숫자는 c0300(정부 총지출) 금액에서 나온다. 같은 숫자를
  두 군데서 따로 받으면 한쪽만 갱신돼 어긋난다. c0300 을 읽어
  계산하므로 c0300 을 고치면 이 차트가 따라온다. 거꾸로 c0300 을
  고치지 않고 이 차트만 고칠 길은 없다.

기준.
  중앙정부 총지출, 본예산 기준이다. 추가경정예산이 빠져 있다. 추경이
  컸던 해는 실제 집행 증가율이 이 막대와 다르다. 2020년 본예산은
  512.3조 원이지만 네 차례 추경으로 554조 원대까지 늘었다.

  결산 기준 증가율과도 다르다. 본예산끼리 견준 값이다.

마지막 해를 조심할 것.
  c0300 의 마지막 라벨은 '2027(예산안)' 처럼 예산안 표시가 붙는다.
  국회 심의로 바뀌는 숫자다. 그 해만 색을 갈라 둔다. 표시가 붙은
  라벨이 없으면 검산 3이 막는다. 해가 바뀌어 예산이 확정되면
  c0300 의 라벨에서 표시를 떼야 하고, 그러면 이 차트도 따라서
  전부 같은 색이 된다.

출처 표기.
  원본 키노트 슬라이드는 출처를 '국세청' 으로 적었는데 틀렸다. 정부
  총지출은 국세청이 아니라 기획재정부 예산이다. 국세청은 세금을 걷는
  쪽이지 쓰는 쪽이 아니다. c0300 의 고쳐진 출처를 그대로 쓴다.
"""
import argparse
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

SLIDE = "manual-budget-growth"
SRC_CID = "c0300"
BLUE, RED = "#2a5ca8", "#c0322f"

# 검산 2가 보는, 바뀌지 않는 해. (연도, 증가율)
ANCHOR = [("2009", 10.6), ("2019", 9.5), ("2025", 2.5)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}
    src = old.get(SRC_CID)
    if not src:
        print(f"  {SRC_CID} 을 찾지 못했다")
        return 1

    labs = [str(x) for x in src["labels"]]
    vals = src["series"][0]
    pair = [(l, v) for l, v in zip(labs, vals) if v is not None]

    # ---- 검산 1. 금액이 충분히 있고 이어지는가 ---------------------
    if len(pair) < 20:
        print(f"  검산 실패: {SRC_CID} 금액이 {len(pair)}해뿐이다")
        return 1
    yrs = [int(re.match(r"\d{4}", l).group()) for l, _ in pair]
    holes = [yrs[i] for i in range(1, len(yrs)) if yrs[i] - yrs[i - 1] != 1]
    if holes:
        print(f"  검산 실패: 해가 끊긴다 {holes}")
        return 1
    print(f"    {SRC_CID} 금액 {len(pair)}해 {pair[0][0]}~{pair[-1][0]} "
          f"(끝해 {pair[-1][1]}조)")

    rate = {}
    for i in range(1, len(pair)):
        rate[pair[i][0]] = round((pair[i][1] / pair[i - 1][1] - 1) * 100, 1)

    # ---- 검산 2. 알려진 해의 증가율이 그대로인가 -------------------
    bad = []
    for y, want in ANCHOR:
        hit = [k for k in rate if k.startswith(y)]
        if not hit or abs(rate[hit[0]] - want) > 0.051:
            bad.append((y, rate.get(hit[0]) if hit else None, want))
    if bad:
        print(f"  검산 실패: 알려진 해의 증가율이 다르다 {bad}")
        return 1
    print("    검산 통과: "
          + ", ".join(f"{y}년 {w}%" for y, w in ANCHOR))

    # ---- 검산 3. 마지막 해에 예산안 표시가 있는가 ------------------
    keys = list(rate)
    plan = [k for k in keys if not re.fullmatch(r"\d{4}", k)]
    if not plan:
        print(f"  검산 실패: 예산안 표시가 붙은 라벨이 없다. "
              f"{SRC_CID} 의 끝 라벨을 보라 ({keys[-1]})")
        return 1
    if plan[-1] != keys[-1]:
        print(f"  검산 실패: 예산안이 마지막 해가 아니다 "
              f"{plan} vs 끝 {keys[-1]}")
        return 1
    print(f"    검산 통과: 예산안은 {plan} 뿐이고 마지막 해다")

    # ---- 검산 4. 값이 상식 범위인가 --------------------------------
    out = [(k, v) for k, v in rate.items() if not -20 <= v <= 30]
    if out:
        print(f"  검산 실패: 터무니없는 증가율 {out}")
        return 1
    print(f"    검산 통과: {len(rate)}해 모두 -20~30% 안")

    # 최대와 최소는 확정된 해에서만 고른다. 예산안을 '가장 크게 늘린
    # 해' 로 꼽으면 아직 심의도 끝나지 않은 숫자가 기록처럼 읽힌다.
    done = [k for k in keys if k not in plan]
    hi = max(done, key=lambda k: rate[k])
    lo = min(done, key=lambda k: rate[k])
    last = keys[-1]
    prev = keys[-2]

    item = {
        "slide": SLIDE, "category": "조세와 재정",
        "title": "정부 총지출 증가율",
        "labels": keys,
        "series": [[rate[k] for k in keys]],
        "seriesNames": ["증가율"],
        "labelColors": {k: RED for k in plan},
        "unit": "%", "vizType": "column",
        "source": (src.get("source") or "").replace("단위: 조 원.",
                                                    "단위: %.")
                  or "기획재정부 예산안과 e-나라지표. 단위: %.",
        "sourceUrl": src.get("sourceUrl", ""),
        "notes": [
            f"빨간 막대 {last}는 국회에 제출된 예산안입니다. 심의 "
            f"과정에서 바뀝니다. {rate[last]}%는 {prev}년 본예산과 견준 "
            f"값입니다.",
            f"확정된 예산 가운데 가장 크게 늘린 해는 {hi}년 "
            f"{rate[hi]}%이고 가장 적게 늘린 해는 {lo}년 {rate[lo]}%"
            f"입니다. {last} 수치가 그대로 확정되면 이 구간에서 가장 "
            f"큰 증가율이 됩니다.",
            "모두 본예산 기준입니다. 추가경정예산은 들어 있지 "
            "않습니다. 추경이 컸던 해는 실제 집행 증가율이 이 막대와 "
            "다릅니다. 2020년 본예산은 512.3조 원이지만 네 차례 "
            "추경으로 554조 원대까지 늘었습니다.",
            "결산 기준 증가율과도 다릅니다. 본예산끼리 견준 값입니다.",
            "금액은 정부 총지출 차트에 있습니다. 같은 숫자에서 계산한 "
            "증가율입니다.",
            "중앙정부 기준입니다. 지방자치단체와 지방교육재정은 들어 "
            "있지 않습니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {SLIDE} {len(keys)}점 {keys[0]}~{keys[-1]}")
    print("    " + ", ".join(f"{k} {rate[k]}" for k in keys))
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    prevan = idx.get(SLIDE)
    if prevan:
        keep = {k: prevan[k] for k in ("id",) if k in prevan}
        prevan.clear()
        prevan.update(item)
        prevan.update(keep)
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

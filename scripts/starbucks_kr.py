#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""스타벅스코리아(에스씨케이컴퍼니) 실적 — 분기와 연간.

  python3 scripts/starbucks_kr.py            # 미리보기
  python3 scripts/starbucks_kr.py --apply

다루는 차트
  c2115 분기별 매출
  c2114 분기별 영업이익
  c0696 연간 매출과 영업이익

원천.
  SCK컴퍼니는 비상장이라 분기보고서를 내지 않는다. 분기 실적은 모회사
  이마트가 분기 실적을 발표할 때 연결 자회사로 함께 공개된다. 그래서
  API 로 받을 창구가 없고 발표 자료를 보고 손으로 적는다. 아래 Q 를
  분기마다 한 줄 늘리면 된다. 연간은 분기 넷이 모이면 합으로 채운다.

검산이 세 겹이다.
  1. 기존 차트 값이 그대로 재현되는가.
  2. 분기 넷이 모인 해의 합이 연간 값과 맞는가. 2020~2025년 여섯 해가
     매출과 영업이익 모두 2억 원 안에서 맞는다. 공시 연간값과 분기
     합의 반올림 차이다.
  3. 분기 값이 터무니없지 않은가. 매출은 3천억~2조 사이여야 한다.

고친 것.
  c2115 는 매출 차트인데 계열 이름이 '영업이익' 으로 잘못 붙어 있었다.
  값은 매출이 맞다. 이름만 바로잡는다.
  두 분기 차트의 출처가 '단위: 억 원.' 뿐이었다. 어느 회사의 무엇을
  어디서 받았는지 적는다.

섞으면 안 되는 것.
  c0697(스타벅스 자기자본과 당기순이익)은 한국이 아니라 미국 스타벅스
  (SBUX)다. 단위가 10억 달러이고 자기주식 매입 때문에 자기자본이
  마이너스다. 제목에 '코리아' 가 없어 한국 차트로 읽히기 쉽다.
  여기서 건드리지 않는다.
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

SRC = ("이마트 분기 실적 발표에 함께 공개되는 연결 자회사 "
       "에스씨케이컴퍼니(스타벅스코리아) 실적")
URL = "https://dart.fss.or.kr/"
BLUE, RED = "#2a5ca8", "#c0322f"

# 분기: {"YYYY-QN": (매출, 영업이익)} 단위 억 원.
#   분기마다 한 줄 늘린다. 이마트 실적 발표를 보고 적는다.
Q = {
    "2020-Q1": (4545, 263), "2020-Q2": (4826, 617),
    "2020-Q3": (4858, 413), "2020-Q4": (5055, 351),
    "2021-Q1": (5227, 454), "2021-Q2": (5780, 504),
    "2021-Q3": (6266, 860), "2021-Q4": (6583, 575),
    "2022-Q1": (6021, 290), "2022-Q2": (6659, 475),
    "2022-Q3": (6581, 266), "2022-Q4": (6677, 194),
    "2023-Q1": (6829, 205), "2023-Q2": (7070, 364),
    "2023-Q3": (7586, 498), "2023-Q4": (7811, 330),
    "2024-Q1": (7346, 327), "2024-Q2": (7597, 431),
    "2024-Q3": (7875, 664), "2024-Q4": (8183, 486),
    "2025-Q1": (7619, 351), "2025-Q2": (7955, 403),
    "2025-Q3": (8105, 600), "2025-Q4": (8700, 377),
    "2026-Q1": (8179, 293), "2026-Q2": (7473, -184),
    "2026-Q3": (6790, -453),
}
# 연간 공시값. 분기 넷의 합과 대조해 검산한다.
#   2019년까지는 분기 자료가 없다. 그 구간은 코드에 베껴 적지 않고
#   차트에 있던 값을 그대로 읽어 쓴다. 베껴 적으면 틀릴 수 있다.
#   실제로 처음에 기억으로 적었다가 검산에서 전부 걸렸다.
ANN_PUB = {"2020": (19284, 1644), "2021": (23856, 2393),
           "2022": (25939, 1224), "2023": (29295, 1398),
           "2024": (31001, 1908), "2025": (32380, 1730)}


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

    qs = sorted(Q)
    rev = [Q[k][0] for k in qs]
    op = [Q[k][1] for k in qs]
    print(f"    분기 {len(qs)}개 {qs[0]}~{qs[-1]} "
          f"(끝 분기 매출 {rev[-1]:,}억 영업이익 {op[-1]:,}억)")

    # ---- 검산 1. 분기 값이 터무니없지 않은가 ----------------------
    bad = [k for k in qs if not 3000 <= Q[k][0] <= 20000]
    if bad:
        print(f"  검산 실패: 매출이 범위를 벗어난 분기 {bad}")
        return 1

    # ---- 검산 2. 분기 넷이 모인 해의 합이 연간과 맞는가 -----------
    byy = {}
    for k in qs:
        byy.setdefault(k[:4], []).append(Q[k])
    full = {y: v for y, v in byy.items() if len(v) == 4}
    gaps = []
    for y, v in sorted(full.items()):
        sr, so = sum(x[0] for x in v), sum(x[1] for x in v)
        pub = ANN_PUB.get(y)
        if pub and (abs(sr - pub[0]) > 2 or abs(so - pub[1]) > 2):
            gaps.append((y, (sr, so), pub))
    if gaps:
        print(f"  검산 실패: 분기 합과 연간 공시값이 다르다 {gaps}")
        return 1
    print(f"    검산 합계: 분기 넷이 모인 {len(full)}해 모두 연간 "
          f"공시값과 2억 원 안에서 맞음")

    # ---- 검산 3. 기존 차트가 재현되는가 --------------------------
    def gate(cid, arr, idx=0):
        o = old.get(cid)
        if not o:
            print(f"  검산 실패: {cid} 를 찾지 못했다")
            return False
        oy = [str(x) for x in o["labels"]]
        pos = {k: i for i, k in enumerate(qs)}
        hit = tot = 0
        gg = []
        for l, x in zip(oy, o["series"][idx]):
            if x is None or l not in pos:
                continue
            tot += 1
            if abs(arr[pos[l]] - x) < 1:
                hit += 1
            elif len(gg) < 4:
                gg.append((l, x, arr[pos[l]]))
        if tot < 20 or hit != tot:
            print(f"  검산 실패: {cid} 기존 {hit}/{tot} 만 일치 {gg}")
            return False
        print(f"    검산 재현: {cid} 기존 {tot}개 값이 모두 일치 "
              f"({oy[-1]} -> {qs[-1]})")
        return True

    if not gate("c2115", rev) or not gate("c2114", op):
        return 1

    # 연간. 2019년까지는 차트에 있던 값을 그대로 가져온다.
    o696 = old.get("c0696")
    if not o696:
        print("  검산 실패: c0696 을 찾지 못했다")
        return 1
    ann = {str(l): (o696["series"][0][i], o696["series"][1][i])
           for i, l in enumerate(o696["labels"])
           if str(l) < "2020" and o696["series"][0][i] is not None}
    if len(ann) < 15:
        print(f"  검산 실패: 2019년까지의 연간 값이 {len(ann)}해뿐이다")
        return 1
    ann.update({y: ANN_PUB[y] for y in sorted(ANN_PUB)})
    for y, v in sorted(full.items()):
        if y not in ann:
            ann[y] = (sum(x[0] for x in v), sum(x[1] for x in v))
            print(f"    연간 {y}년을 분기 합으로 채웠다: "
                  f"매출 {ann[y][0]:,}억 영업이익 {ann[y][1]:,}억")
    ys = sorted(ann)
    if o696:
        oy = [str(x) for x in o696["labels"]]
        gg = [(l, o696["series"][0][i], ann[l][0]) for i, l in enumerate(oy)
              if l in ann and o696["series"][0][i] is not None
              and abs(o696["series"][0][i] - ann[l][0]) > 1]
        if gg:
            print(f"  검산 실패: c0696 연간이 다르다 {gg[:4]}")
            return 1
        print(f"    검산 재현: c0696 기존 {len(oy)}해가 모두 일치")

    # 2026년 누적. 기사 대조용으로 비고에 적는다.
    cur = max(k[:4] for k in qs)
    curq = [Q[k] for k in qs if k.startswith(cur)]
    cum_r = sum(x[0] for x in curq)
    cum_o = sum(x[1] for x in curq)

    out = {
        "c2115": {
            "id": "c2115", "labels": list(qs), "series": [rev],
            "seriesNames": ["매출"], "seriesColors": [BLUE],
            "unit": "억 원", "vizType": "column",
            "source": f"{SRC}. 분기 매출, {qs[0]}~{qs[-1]}. 단위: 억 원.",
            "sourceUrl": URL,
            "notes": [
                f"{qs[-1]} 매출은 {rev[-1]:,}억 원입니다. 한 해 전 같은 "
                f"분기 {Q[str(int(cur)-1)+qs[-1][4:]][0]:,}억 원보다 "
                f"{(rev[-1] / Q[str(int(cur)-1)+qs[-1][4:]][0] - 1) * 100:+.1f}% "
                f"입니다."
                if str(int(cur) - 1) + qs[-1][4:] in Q else
                f"{qs[-1]} 매출은 {rev[-1]:,}억 원입니다.",
                f"{cur}년 {len(curq)}분기까지 누적 매출은 "
                f"{cum_r:,}억 원입니다.",
                "전에는 계열 이름이 '영업이익'으로 잘못 붙어 있었습니다. "
                "값은 매출이 맞고 이름만 바로잡았습니다.",
                "비상장사라 분기보고서를 내지 않습니다. 모회사 이마트가 "
                "분기 실적을 발표할 때 연결 자회사로 함께 공개되는 "
                "숫자입니다.",
                "분기 넷을 더하면 연간 공시값과 2억 원 안에서 맞습니다. "
                "반올림 차이입니다.",
            ],
            "updated": ymd,
        },
        "c2114": {
            "id": "c2114", "labels": list(qs), "series": [op],
            "seriesNames": ["영업이익"],
            # 0 을 넘나드는 지표다. 오른 분기는 파랑, 적자는 빨강.
            "signColors": [BLUE, RED],
            "unit": "억 원", "vizType": "column",
            "source": (f"{SRC}. 분기 영업이익, {qs[0]}~{qs[-1]}. "
                       f"단위: 억 원."),
            "sourceUrl": URL,
            "notes": [
                f"{qs[-1]} 영업"
                + (f"손실 {abs(op[-1]):,}억 원입니다."
                   if op[-1] < 0 else f"이익 {op[-1]:,}억 원입니다."),
                (f"적자가 이어진 분기는 "
                 + ", ".join(k for k in qs if Q[k][1] < 0) + " 입니다."
                 if any(Q[k][1] < 0 for k in qs) else
                 "적자를 낸 분기는 없습니다."),
                f"{cur}년 {len(curq)}분기까지 누적 영업"
                + (f"손실 {abs(cum_o):,}억 원입니다."
                   if cum_o < 0 else f"이익 {cum_o:,}억 원입니다."),
                "비상장사라 분기보고서를 내지 않습니다. 모회사 이마트가 "
                "분기 실적을 발표할 때 연결 자회사로 함께 공개되는 "
                "숫자입니다.",
                "분기 영업이익은 계절이 작용합니다. 여름 음료 성수기와 "
                "연말 행사가 든 분기가 높습니다. 인접한 분기끼리 견주지 "
                "말고 한 해 전 같은 분기와 봐야 합니다.",
            ],
            "updated": ymd,
        },
        "c0696": {
            "id": "c0696", "labels": list(ys),
            "series": [[ann[y][0] for y in ys], [ann[y][1] for y in ys]],
            "seriesNames": ["매출", "영업이익"],
            "seriesColors": [BLUE, RED],
            "unit": "억 원", "vizType": "column",
            "source": (f"에스씨케이컴퍼니(스타벅스코리아) 연간 실적. "
                       f"{ys[0]}~{ys[-1]}년. 단위: 억 원."),
            "sourceUrl": URL,
            "notes": [
                f"{ys[-1]}년 매출 {ann[ys[-1]][0]:,}억 원, 영업이익 "
                f"{ann[ys[-1]][1]:,}억 원입니다.",
                "매출은 해마다 늘었지만 영업이익은 2021년 2,393억 원을 "
                "꼭지로 내려왔습니다. 매출이 늘어도 이익이 따라오지 "
                "않는 구간입니다.",
                f"{cur}년은 아직 끝나지 않아 들어 있지 않습니다. "
                f"{len(curq)}분기까지 누적 매출 {cum_r:,}억 원, 영업"
                + (f"손실 {abs(cum_o):,}억 원" if cum_o < 0
                   else f"이익 {cum_o:,}억 원")
                + "입니다. 분기별 차트를 보십시오.",
                "2020년부터는 분기 넷의 합이 연간 공시값과 맞는지 해마다 "
                "대조합니다. 2019년까지는 분기 자료가 없어 차트에 있던 "
                "값을 그대로 두었습니다.",
                "스타벅스 자기자본과 당기순이익 차트(c0697)는 한국이 "
                "아니라 미국 스타벅스입니다. 단위가 10억 달러이고 "
                "자기주식 매입 때문에 자기자본이 마이너스입니다. 이 "
                "차트와 숫자를 섞으면 안 됩니다.",
            ],
            "updated": ymd,
        },
    }

    print()
    for cid, x in out.items():
        print(f"  {cid} {len(x['labels'])}점 {x['labels'][0]}~"
              f"{x['labels'][-1]} | {x['seriesNames']}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    for cid, x in out.items():
        ov.setdefault(cid, {}).update(x)
        ov[cid].pop("revised", None)
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))
    print(f"-> data/overrides.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

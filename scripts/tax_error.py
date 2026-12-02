#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""국세 수입 오차액(c0285). 결손이 초과로 뒤집히는 자리를 그린다.

  python3 scripts/tax_error.py            # 미리보기
  python3 scripts/tax_error.py --apply

무엇을 그리는가.
  걷힌 돈에서 걷겠다고 잡아둔 돈을 뺀 값이다. 양수면 초과세수,
  음수면 세수 결손이다.

어느 '예산' 과 견주는가.
  최종 예산이다. 추가경정예산에서 세입을 고친 해는 고친 뒤 금액과
  견주고, 고치지 않은 해는 본예산과 견준다. 이 차트에 이미 들어 있던
  값들이 그 기준으로 만들어져 있다. 2021년이 그 증거다. 본예산
  282.7조와 견주면 초과세수가 61.4조인데 차트에는 29.8조로 적혀
  있고, 이는 2차 추경 뒤 314.3조와 견준 값이다.

  기준을 섞으면 안 된다. 언론이 쓰는 '2021년 초과세수 61.4조' 는
  본예산 기준이어서 이 차트의 29.8조와 다른 숫자다.

2026년을 왜 따로 긋는가.
  2026년은 아직 끝나지 않았다. 막대의 63.2조는 걷힌 돈이 아니라
  재정경제부가 2026년 10월에 다시 내놓은 전망 478.6조에서 추경
  415.4조를 뺀 값이다. 다른 해와 같은 색으로 두면 이미 걷힌 돈으로
  읽히므로 계열을 갈라 옅은 색으로 둔다.

  연말까지 추경이 한 번 더 있으면 분모가 바뀌어 이 값도 바뀐다.

실적은 어디서 오는가.
  c0277(국세 수입과 전망)에서 읽는다. 같은 숫자를 두 군데서 따로
  들고 있으면 한쪽만 갱신돼 어긋난다. BUDGET 에 적은 해는 c0277
  실적에서 빼서 기존 오차액이 재현되는지 검산 1이 본다. 재현되지
  않으면 멈춘다.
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

CID, SRC_CID = "c0285", "c0277"
UP, DOWN, SOFT = "#2a5ca8", "#c0322f", "#8fb0dd"

# 최종 예산. {연도: (조 원, 근거)}
#   전부 적지 않는다. 최근 해와 전망 연도만 적어 검산에 쓴다.
#   해마다 새 해를 더하고 전망 연도를 옮긴다.
BUDGET = {
    "2022": (396.6, "2차 추경"),
    "2023": (400.5, "본예산, 세입경정 없음"),
    "2024": (367.3, "본예산, 세입경정 없음"),
    "2025": (382.4, "본예산, 세입경정 없음"),
    "2026": (415.4, "추경"),
}
FORE = "2026"                 # 실적이 없어 전망으로 채우는 해


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    d = {i["id"]: i for i in items if i.get("id")}
    o, src = d.get(CID), d.get(SRC_CID)
    if not o or not src:
        print(f"  {CID} 또는 {SRC_CID} 를 찾지 못했다")
        return 1

    sl = [str(x) for x in src["labels"]]
    act = {y: v for y, v in zip(sl, src["series"][0]) if v is not None}
    fore = {y: v for y, v in zip(sl, src["series"][1]) if v is not None}

    el = [str(x) for x in o["labels"]]
    up = dict(zip(el, o["series"][0]))
    dn = dict(zip(el, o["series"][1]))
    err = {y: (up[y] if up.get(y) is not None else dn.get(y)) for y in el}

    # ---- 검산 1. BUDGET 이 기존 오차액을 재현하는가 ----------------
    chk = [y for y in BUDGET if y in err and err[y] is not None
           and y in act]
    bad = [(y, err[y], round(act[y] - BUDGET[y][0], 1))
           for y in chk if abs(act[y] - BUDGET[y][0] - err[y]) > 0.051]
    if len(chk) < 3 or bad:
        print(f"  검산 실패: BUDGET 이 기존 오차액과 맞지 않는다. "
              f"대조 {len(chk)}해 중 어긋남 {len(bad)}개 {bad}")
        return 1
    print(f"    검산 통과: BUDGET 이 {sorted(chk)} 의 오차액을 재현한다")

    # ---- 검산 2. 전망 연도에 실적이 아직 없는가 --------------------
    if FORE in act:
        print(f"  검산 실패: {FORE} 에 실적이 들어왔다. 전망이 아니라 "
              f"실적으로 옮기고 FORE 를 다음 해로 바꿔라")
        return 1
    if FORE not in fore:
        print(f"  검산 실패: {SRC_CID} 에 {FORE} 전망이 없다")
        return 1
    if FORE not in BUDGET:
        print(f"  검산 실패: BUDGET 에 {FORE} 이 없다")
        return 1
    gap = round(fore[FORE] - BUDGET[FORE][0], 1)
    print(f"    검산 통과: {FORE} 는 실적이 없고 전망 {fore[FORE]}조와 "
          f"예산 {BUDGET[FORE][0]}조의 차이가 {gap:+.1f}조")

    # ---- 검산 3. 결손에서 초과로 뒤집히는가 ------------------------
    done = [y for y in el if err.get(y) is not None]
    tail = done[-3:]
    if not all(err[y] < 0 for y in tail):
        print(f"  검산 실패: 마지막 세 해가 모두 결손이 아니다 "
              f"{[(y, err[y]) for y in tail]}. 글이 전제한 그림과 다르다")
        return 1
    if gap <= 0:
        print(f"  검산 실패: {FORE} 전망이 초과가 아니다 ({gap})")
        return 1
    print(f"    검산 통과: {tail[0]}~{tail[-1]} 세 해 연속 결손 뒤 "
          f"{FORE} 전망이 초과로 뒤집힌다")

    # ---- 검산 4. 값이 상식 범위인가 --------------------------------
    out = [(y, v) for y, v in err.items()
           if v is not None and not -100 <= v <= 100]
    if out or not -100 <= gap <= 100:
        print(f"  검산 실패: 터무니없는 값 {out} {gap}")
        return 1
    print(f"    검산 통과: {len(done) + 1}해 모두 ±100조 안")

    labels = el + [f"{FORE}(전망)"]
    s_up = [up.get(y) for y in el] + [None]
    s_dn = [dn.get(y) for y in el] + [None]
    s_fo = [None] * len(el) + [gap]

    worst = min(done, key=lambda y: err[y])
    best = max(done, key=lambda y: err[y])
    three = sum(err[y] for y in tail)

    item = {
        # 제목은 건드리지 않는다. 제목을 바꾸면 ids.json 이 새 id 를
        # 발급해 기존 임베드 주소가 끊긴다.
        "id": CID,
        "labels": labels,
        "series": [s_up, s_dn, s_fo],
        "seriesNames": ["초과세수", "세수 결손", f"{FORE} 전망"],
        "seriesColors": [UP, DOWN, SOFT],
        "unit": "조 원", "vizType": "stacked_bar",
        "source": (f"기획재정부 국세수입. 걷힌 돈에서 최종 예산을 뺀 값, "
                   f"{el[0]}~{done[-1]}년. 추가경정예산에서 세입을 고친 "
                   f"해는 고친 뒤 금액과 견줬다. {FORE}년은 실적이 아니라 "
                   f"재정경제부 2026년 10월 재전망 {fore[FORE]}조에서 "
                   f"{BUDGET[FORE][1]} {BUDGET[FORE][0]}조를 뺀 값. "
                   f"단위: 조 원."),
        "sourceUrl": src.get("sourceUrl", ""),
        "notes": [
            f"{tail[0]}년부터 {tail[-1]}년까지 세 해 연속 결손이고 합치면 "
            f"{abs(three):.1f}조 원입니다. {FORE}년은 {gap:+.1f}조 원으로 "
            f"뒤집힙니다.",
            f"옅은 막대 {FORE}는 걷힌 돈이 아닙니다. 재정경제부가 "
            f"2026년 10월에 다시 내놓은 전망 {fore[FORE]}조 원에서 "
            f"{BUDGET[FORE][1]} {BUDGET[FORE][0]}조 원을 뺀 값입니다. "
            f"연말까지 추경이 한 번 더 있으면 이 값도 바뀝니다.",
            "견주는 상대는 최종 예산입니다. 추가경정예산에서 세입을 "
            "고친 해는 고친 뒤 금액과 견줬고, 고치지 않은 해는 "
            "본예산과 견줬습니다.",
            f"그래서 2021년이 {err['2021']}조 원입니다. 본예산 282.7조 "
            f"원과 견주면 61.4조 원이 되는데, 언론이 쓰는 '2021년 "
            f"초과세수 61.4조' 가 그 숫자입니다. 두 숫자를 같은 문장에 "
            f"섞으면 안 됩니다.",
            f"가장 큰 결손은 {worst}년 {err[worst]}조 원이고 실적으로 "
            f"가장 큰 초과는 {best}년 {err[best]:+.1f}조 원입니다.",
            "총국세 기준입니다. 관세를 포함합니다. 국세청 국세통계의 "
            "세목별 세수 현황은 관세가 빠져 해마다 몇 조 원 적습니다.",
        ],
        "revised": ymd,
    }

    print(f"\n  {CID} {len(labels)}칸 {labels[0]}~{labels[-1]}")
    print(f"    최근: " + ", ".join(f"{y} {err[y]}" for y in done[-4:])
          + f", {FORE}(전망) {gap:+.1f}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    ov.setdefault(CID, {}).update(item)
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))
    print("-> data/overrides.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""취임 후 개월 수로 겹쳐 본 두 대통령 지지율(c2072).

  python3 scripts/realmeter_term.py            # 미리보기
  python3 scripts/realmeter_term.py --apply

가로축이 날짜가 아니라 취임 후 개월 수다. 임기 60개월을 같은 자리에
놓고 이재명 정부와 윤석열 정부를 겹쳐 본다. 주간 조사라 한 달에
점이 네다섯 개씩 들어간다.

왜 캐시를 그대로 못 쓰나.
  realmeter_weekly.py 가 쌓는 캐시(.cache/poll/realmeter_weeks.json)
  는 주간통계표 목록에서 받은 것만 담긴다. 목록 양식이 바뀐 주는
  빠져 있어서, 2025년 6월부터 2026년 10월까지 차트에는 70주가 있는데
  캐시에는 60주뿐이다. 캐시로 전 구간을 다시 세우면 열 주가 사라진다.
  그래서 차트에 이미 있는 값은 손대지 않고 뒤에만 잇는다.

어디에 이어 붙일지 찾는 법.
  차트의 마지막 두 값을 캐시에서 연속으로 찾는다. 그 쌍이 캐시
  전체에서 꼭 한 번만 나와야 한다. 두 번 이상이면 어느 자리인지
  가릴 수 없으므로 손대지 않는다. 찾은 자리 다음 주부터 붙인다.

윤석열 계열은 건드리지 않는다. 임기가 끝나 더 들어올 값이 없다.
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

CID = "c2072"
WEEKS = os.path.join(ROOT, ".cache", "poll", "realmeter_weeks.json")
EMBED = os.path.join(ROOT, "site", "embed", f"{CID}.json")
OV = os.path.join(DATA, "overrides.json")
SITE = "https://www.realmeter.net/"
LEE = "이재명"


def cur():
    """지금 차트. overrides 가 라벨을 들고 있으면 그것을, 아니면 빌드 결과."""
    ov = json.load(open(OV, encoding="utf-8")).get(CID) or {}
    if ov.get("labels") and ov.get("series"):
        return ov
    if os.path.exists(EMBED):
        return json.load(open(EMBED, encoding="utf-8"))
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    it = cur()
    if not it.get("labels"):
        print(f"  {CID} 를 찾지 못했다")
        return 2
    names = it.get("seriesNames") or []
    if LEE not in names:
        print(f"  검산 실패: 계열에 {LEE} 가 없다 {names}")
        return 1
    li = names.index(LEE)
    ser = [list(s) for s in it["series"]]
    lee = ser[li]
    have = [v for v in lee if v is not None]
    if len(have) < 20:
        print(f"  검산 실패: {LEE} 값이 {len(have)}개뿐이다")
        return 1

    w = json.load(open(WEEKS, encoding="utf-8"))
    ws = [v for v in w.values() if isinstance(v, dict) and "week" in v]
    ws.sort(key=lambda x: x["week"])
    app = [x.get("approve") for x in ws]
    lab = [f"{x['week'][0]}-{x['week'][1]:02d}-{x['week'][2]}주" for x in ws]

    # ---- 검산 1. 끝 두 값이 캐시에 꼭 한 번 연속으로 나오는가 -----
    tail = have[-2:]
    hit = [i for i in range(len(app) - 1)
           if app[i] is not None and app[i + 1] is not None
           and abs(app[i] - tail[0]) < 0.05
           and abs(app[i + 1] - tail[1]) < 0.05]
    if len(hit) != 1:
        print(f"  검산 실패: 차트 끝 {tail} 가 캐시에서 "
              f"{len(hit)}번 나온다. 어느 자리인지 가릴 수 없다")
        return 1
    pos = hit[0] + 1
    print(f"    검산 통과: 차트 끝 {tail} 가 캐시 {lab[pos - 1]}, "
          f"{lab[pos]} 와 한 번만 맞는다")

    add = [(lab[i], app[i]) for i in range(pos + 1, len(app))
           if app[i] is not None]
    if not add:
        print("  붙일 새 주가 없다. 이미 최신이다")
        return 0

    # ---- 검산 2. 자리가 남는가 -----------------------------------
    room = len(it["labels"]) - len(have)
    if len(add) > room:
        print(f"  검산 실패: 붙일 주가 {len(add)}개인데 남은 칸이 "
              f"{room}개다")
        return 1

    # ---- 검산 3. 한 주에 15%포인트 넘게 튀지 않는가 ---------------
    chain = have + [v for _, v in add]
    jump = [(i, round(chain[i] - chain[i - 1], 1))
            for i in range(len(have), len(chain))
            if abs(chain[i] - chain[i - 1]) > 15]
    if jump:
        print(f"  검산 실패: 한 주에 15%포인트 넘게 움직인다 {jump}")
        return 1
    print(f"    검산 통과: 이어 붙이는 구간에 15%포인트 넘는 뜀이 없다")

    for k, (_, v) in enumerate(add):
        lee[len(have) + k] = v
    ser[li] = lee
    n = len([v for v in lee if v is not None])

    out = dict(it)
    out["id"] = CID
    out["series"] = ser
    out["source"] = (f"리얼미터 주간집계 대통령 국정수행 긍정률. "
                     f"가로축은 취임 후 개월 수이고 임기는 60개월입니다. "
                     f"주간 조사라 한 달에 점이 여럿입니다. 단위: %.")
    out["sourceUrl"] = SITE
    out["notes"] = [
        f"{LEE} 정부는 {n}주째이고 끝 값은 {add[-1][1]:.1f}%"
        f"({add[-1][0]})입니다.",
        f"윤석열 정부는 {len([v for v in ser[names.index('윤석열')] if v is not None])}주까지"
        f" 있습니다. 임기가 끝나 더 들어올 값이 없습니다.",
        "같은 자리에 놓인 두 점은 날짜가 아니라 취임 후 같은 시점을 "
        "가리킵니다.",
        "리얼미터 주간집계입니다. 한국갤럽과는 조사 방식과 문항이 "
        "달라 숫자를 바로 견주면 안 됩니다.",
        "주간통계표 목록에서 빠진 주가 있어 캐시로 전 구간을 다시 "
        "세우지 않고, 이미 들어 있는 값은 그대로 두고 뒤에만 "
        "이었습니다.",
    ]
    out["updated"] = ymd
    if "revised" in out:
        out.pop("revised")

    print(f"\n  {CID} {LEE} {len(have)} -> {n}주")
    for t, v in add:
        print(f"    + {t} {v}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    ov = json.load(open(OV, encoding="utf-8"))
    ov.setdefault(CID, {}).update(out)
    with open(OV, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(OV, encoding="utf-8"))
    print(f"-> data/overrides.json 에 {CID} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

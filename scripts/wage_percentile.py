#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""국세청 근로소득 백분위(천분위) 자료로 세 장.

  python3 scripts/wage_percentile.py            # 미리보기
  python3 scripts/wage_percentile.py --apply

  근로소득 상위 1%와 하위 90%의 급여 점유율
  근로소득 백분위별 평균 연봉
  근로소득 상위 1%의 급여 비중과 세액 비중

자료.
  공공데이터포털 '국세청_근로소득 백분위(천분위) 자료'(15082063).
  data/nts_wage/*.csv 를 읽는다. 연 1회 갱신이고 포털의 파일
  다운로드가 세션 ajax 를 거쳐야 하는 탓에 CSV 를 저장소에 둔다.

  새 해가 나오면 사람이 받아 넣는다.
    https://www.data.go.kr/data/15082063/fileData.do 에서 '다운로드'.
    파일명 날짜 그대로 data/nts_wage/<그 연도>.csv 로 저장하면 된다.
    FILE_... 아이디는 해마다 바뀌어서 박아둘 수 없다.

파일명 연도와 귀속 연도.
  둘이 어긋난다. 2015~2019 파일은 파일명이 귀속 연도이고 2021~2025
  파일은 귀속 다음 해에 등록돼 파일명이 한 해 크다. 2020 파일이
  없는 것도 그 때문이고, 귀속 연도로는 2015~2024년이 빈 해 없이
  이어진다. 검산 3이 평균 연봉으로 이 매핑을 확인한다.

행 구조.
  109행이다. 상위 0.1%에서 1.0%까지 0.1%포인트 폭으로 10행,
  그 뒤는 상위 2%에서 100%까지 1%포인트 폭으로 99행. 누적이
  아니라 구간이라 전부 더하면 전체가 된다. 검산 2가 그걸 본다.
  그래서 상위 1%는 앞의 10행 합이고 하위 90%는 11% 이후 90행
  합이다.

단위.
  총급여와 결정세액은 억 원이다. 평균 연봉은 만 원으로 바꿔 쓴다.
"""
import argparse
import csv
import datetime
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
SRCDIR = os.path.join(DATA, "nts_wage")
KST = datetime.timezone(datetime.timedelta(hours=9))

URL = "https://www.data.go.kr/data/15082063/fileData.do"
S_SHARE = "manual-wage-top1-share"
S_CURVE = "manual-wage-percentile-curve"
S_TAX = "manual-wage-top1-tax"

# 파일명 연도 -> 귀속 연도.
YMAP = {"2015": "2015", "2016": "2016", "2017": "2017", "2018": "2018",
        "2019": "2019", "2021": "2020", "2022": "2021", "2023": "2022",
        "2024": "2023", "2025": "2024"}
# 국세청이 발표한 귀속 연도별 평균 연봉(만 원). 매핑 검산용.
ANCHOR = {"2015": 3245, "2018": 3647, "2023": 4332}


def load(path):
    rows = None
    for enc in ("utf-8-sig", "cp949", "utf-8"):
        try:
            rows = list(csv.reader(open(path, encoding=enc)))
            break
        except Exception:                                # noqa: BLE001
            continue
    if not rows:
        raise RuntimeError(f"{path} 를 읽지 못했다")
    rows = [r for r in rows if r and any(x.strip() for x in r)][1:]
    out = []
    for r in rows:
        m = re.search(r"([\d.]+)\s*%", r[0])
        if not m:
            raise RuntimeError(f"{path} 의 구분 칸을 읽지 못했다: {r[0]!r}")
        f = lambda i: float(r[i].replace(",", "").strip())   # noqa: E731
        out.append({"pct": float(m.group(1)), "n": f(1), "pay": f(2),
                    "tax": f(6)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    files = sorted(glob.glob(os.path.join(SRCDIR, "*.csv")))
    if not files:
        print(f"  {SRCDIR} 에 CSV 가 없다. 머리글의 받는 방법을 보라")
        return 2

    agg, raw = {}, {}
    for p in files:
        stem = os.path.basename(p)[:4]
        y = YMAP.get(stem)
        if not y:
            print(f"  건너뜀: {os.path.basename(p)} 는 귀속 연도를 "
                  f"모른다. YMAP 에 넣어야 한다")
            continue
        d = load(p)

        # ---- 검산 1. 구간 수 -------------------------------------
        if len(d) != 109:
            print(f"  검산 실패: {y}년 귀속 파일이 109행이 아니다 "
                  f"({len(d)}행)")
            return 1
        top1 = [x for x in d if x["pct"] <= 1.0]
        bot90 = [x for x in d if x["pct"] >= 11.0]
        if len(top1) != 10 or len(bot90) != 90:
            print(f"  검산 실패: {y}년 구간 나누기가 어긋났다 "
                  f"(상위1% {len(top1)}, 하위90% {len(bot90)})")
            return 1

        s = lambda g, k: sum(x[k] for x in g)            # noqa: E731
        tn, tp, tx = s(d, "n"), s(d, "pay"), s(d, "tax")

        # ---- 검산 2. 구간이 누적이 아니라 분할인가 ----------------
        # 상위 1.0% 구간의 인원이 전체의 0.1% 안팎이어야 한다.
        r01 = d[0]["n"] / tn * 1000
        if not 0.9 < r01 < 1.1:
            print(f"  검산 실패: {y}년 첫 구간이 전체의 "
                  f"{r01 / 10:.3f}%다. 누적 자료일 수 있다")
            return 1

        top10 = [x for x in d if x["pct"] <= 10.0]
        bot50 = [x for x in d if x["pct"] > 50.0]
        agg[y] = {
            "avg": tp * 1e4 / tn,
            "a01": d[0]["pay"] * 1e4 / d[0]["n"],
            "a1": s(top1, "pay") * 1e4 / s(top1, "n"),
            "a10": s(top10, "pay") * 1e4 / s(top10, "n"),
            "b50": s(bot50, "pay") * 1e4 / s(bot50, "n"),
            "sh1": s(top1, "pay") / tp * 100,
            "sh90": s(bot90, "pay") / tp * 100,
            "tx1": s(top1, "tax") / tx * 100,
            "n": tn, "pay": tp,
        }
        raw[y] = d

    ys = sorted(agg)
    if len(ys) < 5:
        print(f"  검산 실패: 연도가 {len(ys)}해뿐이다")
        return 1

    # ---- 검산 3. 평균 연봉이 국세청 발표와 맞는가 -----------------
    bad = [(y, round(agg[y]["avg"]), v) for y, v in ANCHOR.items()
           if y in agg and abs(agg[y]["avg"] - v) > 2]
    if bad:
        print(f"  검산 실패: 평균 연봉이 발표값과 다르다 {bad}. "
              f"귀속 연도 매핑을 다시 봐야 한다")
        return 1
    print(f"    검산 통과: 평균 연봉이 발표값과 맞다 "
          f"({', '.join(f'{y}년 {v:,}만 원' for y, v in sorted(ANCHOR.items()) if y in agg)})")

    # ---- 검산 4. 귀속 연도가 빈 해 없이 이어지는가 ----------------
    gap = [y for y in range(int(ys[0]), int(ys[-1]) + 1)
           if str(y) not in agg]
    if gap:
        print(f"  검산 실패: 귀속 연도에 빈 해가 있다 {gap}")
        return 1

    # ---- 검산 5. 인원이 해마다 늘어나는가 -------------------------
    drop = [(ys[i], ys[i + 1]) for i in range(len(ys) - 1)
            if agg[ys[i + 1]]["n"] < agg[ys[i]]["n"]]
    if drop:
        print(f"  검산 실패: 신고 인원이 줄어든 해가 있다 {drop}")
        return 1
    print(f"    검산 통과: {ys[0]}~{ys[-1]}년 귀속 {len(ys)}해, "
          f"구간 합과 인원 추세 모두 정상")

    y0, y1 = ys[0], ys[-1]
    base = (f"국세청 근로소득 백분위(천분위) 자료(공공데이터포털 "
            f"15082063). 연말정산 신고 기준, {y0}~{y1}년 귀속.")
    yn = ("연도는 소득이 발생한 귀속 연도입니다. 자료 파일명의 연도와 "
          "한 해 어긋나는 경우가 있습니다.")
    scope = ("근로소득 연말정산 신고분입니다. 사업소득과 금융소득, "
             "퇴직소득은 들어 있지 않고 일용근로자도 빠집니다. 가구가 "
             "아니라 사람 단위입니다.")
    parttime = ("신고 인원에는 1년 내내 일하지 않은 사람이 섞여 "
                "있습니다. 중간에 들어오거나 그만둔 사람, 몇 달만 "
                "일한 사람이 모두 한 명으로 들어가 아래쪽 구간의 "
                "평균을 끌어내립니다. 아래쪽 금액을 연봉으로 읽으면 "
                "안 됩니다.")

    it_share = {
        "slide": S_SHARE, "category": "젠더와 격차",
        "title": "근로소득 상위 1%와 하위 90%의 급여 점유율",
        "labels": ys,
        "series": [[round(agg[y]["sh1"], 2) for y in ys],
                   [round(agg[y]["sh90"], 2) for y in ys]],
        "seriesNames": ["상위 1%", "하위 90%"],
        "seriesColors": ["#c0322f", "#2a5ca8"],
        "unit": "%", "vizType": "two_axis",
        "seriesAxes": [1, 0],
        "source": base + " 총급여 기준 점유율. 단위: %.",
        "sourceUrl": URL,
        "notes": [
            f"{y1}년 귀속 상위 1%가 총급여의 {agg[y1]['sh1']:.2f}%를, "
            f"하위 90%가 {agg[y1]['sh90']:.2f}%를 받았습니다.",
            f"{y0}년에는 {agg[y0]['sh1']:.2f}%와"
            f" {agg[y0]['sh90']:.2f}%였습니다.",
            f"상위 1%의 평균 연봉은 {agg[y1]['a1']:,.0f}만 원이고 "
            f"상위 0.1%는 {agg[y1]['a01']:,.0f}만 원입니다. 하위 50%는 "
            f"{agg[y1]['b50']:,.0f}만 원입니다.",
            f"전체 평균은 {agg[y1]['avg']:,.0f}만 원, 신고 인원은 "
            f"{agg[y1]['n'] / 1e4:,.0f}만 명입니다.",
            "두 선의 축이 다릅니다. 상위 1%는 오른쪽, 하위 90%는 "
            "왼쪽을 읽어야 합니다.",
            "점유율이라 상위 1%가 오르면 나머지가 내려갑니다. 금액이 "
            "줄었다는 뜻이 아닙니다.",
            scope, parttime, yn,
        ],
        "updated": ymd,
    }

    # ---- 분포 곡선. 상위 1% 한 칸 + 2%에서 100% 까지 99칸 --------
    d = raw[y1]
    s = lambda g, k: sum(x[k] for x in g)                # noqa: E731
    # 왼쪽이 저소득, 오른쪽이 고소득이 되게 뒤집는다. 라벨도 하위
    # 기준으로 바꿔 적는다. 상위 100% 구간이 하위 1%, 상위 2%
    # 구간이 하위 99%다. 맨 오른쪽 한 칸만 상위 1% 전체를 묶는다.
    t1 = [x for x in d if x["pct"] <= 1.0]
    curve = []
    for x in reversed(d):
        if x["pct"] > 1.0:
            curve.append((f"하위 {101 - int(x['pct'])}%",
                          x["pay"] * 1e4 / x["n"]))
    curve.append(("상위 1%", s(t1, "pay") * 1e4 / s(t1, "n")))
    it_curve = {
        "slide": S_CURVE, "category": "젠더와 격차",
        "title": "근로소득 백분위별 평균 연봉",
        "labels": [c[0] for c in curve],
        "series": [[round(c[1]) for c in curve]],
        "seriesNames": [f"{y1}년 귀속 평균 연봉"],
        "seriesColors": ["#2a5ca8"],
        "unit": "만 원", "vizType": "line",
        "source": (f"국세청 근로소득 백분위(천분위) 자료(공공데이터포털 "
                   f"15082063). {y1}년 귀속, 총급여를 인원으로 나눈 "
                   f"구간 평균. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            "왼쪽이 적게 버는 쪽이고 오른쪽이 많이 버는 쪽입니다. "
            "맨 오른쪽 한 칸만 상위 1% 전체를 묶었고 나머지는 "
            "1%포인트씩 끊은 칸입니다.",
            f"맨 오른쪽 상위 1% 칸이 {curve[-1][1]:,.0f}만 원입니다. "
            f"그 안쪽 상위 0.1%만 떼면 "
            f"{agg[y1]['a01']:,.0f}만 원입니다.",
            f"맨 왼쪽 하위 1% 칸은 {curve[0][1]:,.0f}만 원입니다.",
            f"가운데 하위 51% 칸은 "
            f"{dict(curve)['하위 51%']:,.0f}만 원이고 전체 평균 "
            f"{agg[y1]['avg']:,.0f}만 원보다 낮습니다. 위쪽이 평균을 "
            f"끌어올립니다.",
            "누적이 아니라 각 1%포인트 구간의 평균입니다. 하위 51% "
            "칸은 아래에서 50%와 51% 사이 구간입니다.",
            "오른쪽 끝이 치솟아 가운데가 눌려 보입니다. 금액 차이가 "
            "그만큼 크다는 뜻입니다.",
            scope, parttime, yn,
        ],
        "updated": ymd,
    }

    it_tax = {
        "slide": S_TAX, "category": "조세와 재정",
        "title": "근로소득 상위 1%의 급여 비중과 세액 비중",
        "labels": ys,
        "series": [[round(agg[y]["tx1"], 2) for y in ys],
                   [round(agg[y]["sh1"], 2) for y in ys]],
        "seriesNames": ["결정세액 비중", "총급여 비중"],
        "seriesColors": ["#c0322f", "#2a5ca8"],
        "unit": "%", "vizType": "line", "yMin": 0,
        "source": base + " 상위 1%가 차지하는 몫. 단위: %.",
        "sourceUrl": URL,
        "notes": [
            f"{y1}년 귀속 상위 1%가 총급여의 "
            f"{agg[y1]['sh1']:.2f}%를 받고 결정세액의 "
            f"{agg[y1]['tx1']:.2f}%를 냈습니다.",
            f"{y0}년에는 {agg[y0]['sh1']:.2f}%와 "
            f"{agg[y0]['tx1']:.2f}%였습니다. 급여 비중은 올랐고 세액 "
            f"비중은 내렸습니다.",
            "결정세액은 연말정산으로 정해진 세액입니다. 실제로 낸 "
            "돈과는 환급과 추가 납부만큼 다릅니다.",
            "세액 비중이 급여 비중보다 높은 것은 누진세율 때문입니다.",
            scope, yn,
        ],
        "updated": ymd,
    }

    for it in (it_share, it_curve, it_tax):
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점")
        for nm, se in zip(it["seriesNames"], it["series"]):
            print(f"    {nm}: {se[0]} -> {se[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in (it_share, it_curve, it_tax):
        prev = idx.get(it["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear()
            prev.update(it)
            prev.update(keep)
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

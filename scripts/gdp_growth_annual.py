#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""연도별 실질 경제 성장률과 전망.

  python3 scripts/gdp_growth_annual.py            # 미리보기
  python3 scripts/gdp_growth_annual.py --apply

왜 이 차트를 따로 두는가.
  팩트북에 연간 성장률을 단독으로 담은 차트가 없었다. c0152 는 물가
  상승률과, c0156 은 실질임금 상승률과 묶여 있어 성장률만 보여줄 수
  없다. 분기 차트(c1034, c1035, c2143)는 주기가 다르다.

어느 숫자를 쓰는가.
  ECOS 200Y101 주요지표(연간지표)의 20101 '국내총생산(실질성장률)'
  이다. 한국은행이 직접 공표하는 증감률이다.

  200Y110 의 실질 GDP 금액을 앞해로 나눠 성장률을 만들면 안 될 것
  같지만 실제로는 맞는다. 둘을 대조하는 것이 검산 2다. 연쇄가중
  방식이라 어긋날 것을 걱정했는데 소수점 한 자리에서는 일치한다.

기준년 개편을 조심할 것.
  한국은행은 기준년을 2015년에서 2020년으로 개편했다. 개편 뒤 과거
  전 구간의 성장률이 다시 계산돼 바뀌었다. 팩트북의 c0152 가 담고
  있는 값은 개편 전 수치여서 거의 모든 해가 어긋난다.

    1987년 12.7 → 12.9    1998년 -5.1 → -4.9
    2021년  4.3 →  4.7    2023년  1.4 →  1.5

  옛 기사나 옛 슬라이드의 숫자를 이 차트와 같은 문장에 섞으면 안
  된다. 이 차트는 2020년 기준년 한 가지로만 채운다.

전망을 왜 따로 긋는가.
  전망은 실적이 아니다. 같은 색 막대로 두면 독자가 2027년 4.1%를
  이미 일어난 일로 읽는다. 그래서 계열을 갈라 전망만 빨강으로 둔다.
  아래 FORECAST 를 한국은행 전망이 바뀔 때마다 고쳐야 한다.

색을 가르지 않는 이유.
  팩트북은 증감률 막대에서 오른 해를 파랑, 내린 해를 빨강으로 가르는
  규칙을 쓴다. 이 차트는 그 규칙을 쓰지 않는다. 빨강을 전망에 이미
  썼기 때문이다. 한 차트에서 빨강이 두 가지를 뜻하면 읽을 수 없다.
  마이너스 성장은 막대가 0 아래로 내려가는 것으로 충분히 보인다.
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

SLIDE = "manual-gdp-growth"
STAT, ITEM = "200Y101", "20101"
LVL_STAT, LVL_ITEM = "200Y110", "10601"
URL = "https://ecos.bok.or.kr/"
ACT, FOR = "#2a5ca8", "#c0322f"

# 전망. {연도: (%, 무엇을 근거로 한 값인가)}
#   한국은행 전망이 바뀌면 손으로 고친다. 발표 시점을 함께 남긴다.
FORECAST = {
    "2026": (3.9, "한국은행 2026년 11월 경제전망"),
    "2027": (4.1, "한국은행 2026년 11월 경제전망"),
}

# 검산 3이 확인하는, 바뀌지 않는 사실. (연도, 기대값, 무엇인가)
ANCHOR = [
    ("1980", -1.5, "2차 석유파동"),
    ("1998", -4.9, "외환위기"),
    ("2020", -0.7, "코로나19"),
]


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


def ecos(key, stat, item, tries=3):
    end = str(datetime.datetime.now(KST).year)
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
         f"1/300/{stat}/A/1953/{end}/{item}")
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if "StatisticSearch" not in d:
                raise RuntimeError(str(d)[:160])
            v = {r["TIME"]: float(r["DATA_VALUE"]) for r in
                 d["StatisticSearch"]["row"]
                 if r.get("DATA_VALUE") not in (None, "", "-")}
            if len(v) < 60:
                raise RuntimeError(f"{len(v)}해뿐이다")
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

    act = ecos(key, STAT, ITEM)
    ys = sorted(act)
    print(f"    ECOS {STAT}/{ITEM} 공표 성장률 {len(ys)}해 "
          f"{ys[0]}~{ys[-1]} (끝해 {act[ys[-1]]}%)")

    # ---- 검산 1. 금액에서 따로 계산한 성장률과 맞는가 --------------
    lvl = ecos(key, LVL_STAT, LVL_ITEM)
    ls = sorted(lvl)
    calc = {ls[i]: round((lvl[ls[i]] / lvl[ls[i - 1]] - 1) * 100, 1)
            for i in range(1, len(ls))}
    both = sorted(set(act) & set(calc))
    gaps = [(y, act[y], calc[y]) for y in both if abs(act[y] - calc[y]) > 0.051]
    if len(both) < 60 or len(gaps) > 2:
        print(f"  검산 실패: 공표값과 금액 계산이 어긋난다. 겹치는 "
              f"{len(both)}해 중 {len(gaps)}개 {gaps[:6]}")
        return 1
    print(f"    검산 통과: 공표값이 {LVL_STAT} 금액 계산과 {len(both)}해 "
          f"중 {len(both) - len(gaps)}해 일치"
          + (f" (어긋남 {gaps})" if gaps else ""))

    # ---- 검산 2. 알려진 마이너스 성장 해가 그대로인가 --------------
    bad = [(y, act.get(y), w, what) for y, w, what in ANCHOR
           if act.get(y) is None or abs(act[y] - w) > 0.051]
    if bad:
        print(f"  검산 실패: 알려진 해의 값이 다르다 {bad}")
        return 1
    print("    검산 통과: "
          + ", ".join(f"{y}년 {w}%({what})" for y, w, what in ANCHOR))

    # ---- 검산 3. 전망이 실적 구간을 침범하지 않는가 ----------------
    lastact = max(act)
    bad = [y for y in FORECAST if y <= lastact]
    if bad:
        print(f"  검산 실패: 전망에 실적 구간이 섞였다 {bad} "
              f"(마지막 실적 {lastact})")
        return 1
    bad = [(y, v) for y, (v, _) in FORECAST.items() if not -10 <= v <= 15]
    if bad:
        print(f"  검산 실패: 전망값이 터무니없다 {bad}")
        return 1
    print(f"    검산 통과: 전망 {sorted(FORECAST)} 가 마지막 실적 "
          f"{lastact}년({act[lastact]}%) 뒤에 있다")

    # ---- 검산 4. 전망 연도가 묵지 않았는가 -------------------------
    now = datetime.datetime.now(KST).year
    if max(int(y) for y in FORECAST) < now:
        print(f"  검산 실패: 전망이 모두 지난 해다. FORECAST 를 고쳐라 "
              f"(올해 {now})")
        return 1
    print(f"    검산 통과: 전망에 올해({now}) 이후가 들어 있다")

    years = ys + sorted(FORECAST)
    neg = [y for y in ys if act[y] < 0]
    hi = max(ys, key=lambda y: act[y])
    f1, f2 = sorted(FORECAST)[0], sorted(FORECAST)[-1]

    item = {
        "slide": SLIDE, "category": "지속가능한 성장",
        "title": "연도별 경제 성장률과 전망",
        "labels": years,
        "series": [
            [act.get(y) for y in years],
            [FORECAST[y][0] if y in FORECAST else None for y in years],
        ],
        "seriesNames": ["성장률", "전망"],
        "seriesColors": [ACT, FOR],
        # 쌓기로 둔다. column 으로 두면 계열이 둘이라 막대가 나란히
        # 그려져 각 막대가 반 폭이 되고 전망 계열이 값 없는 해에도
        # 자리를 차지한다. 두 계열은 겹치는 해가 없으므로 쌓아도
        # 더해지지 않고 한 자리에 한 막대만 선다.
        "unit": "%", "vizType": "stacked_bar",
        "source": (f"한국은행 ECOS 주요지표({STAT}) 국내총생산 실질성장률, "
                   f"{ys[0]}~{lastact}년. 2020년 기준년. "
                   + ", ".join(f"{y}년은 {FORECAST[y][1]}"
                               for y in sorted(FORECAST))
                   + ". 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"파란 막대가 실적이고 빨간 막대가 전망입니다. {f1}년 "
            f"{FORECAST[f1][0]}%와 {f2}년 {FORECAST[f2][0]}%는 아직 "
            f"일어나지 않은 일입니다.",
            f"마지막 실적은 {lastact}년 {act[lastact]}%입니다.",
            "2020년 기준년으로 계산한 값입니다. 한국은행이 기준년을 "
            "2015년에서 2020년으로 개편하면서 과거 전 구간이 다시 "
            "계산됐습니다. 개편 전 숫자와 섞으면 안 됩니다. 1987년은 "
            "12.7%가 아니라 12.9%, 1998년은 -5.1%가 아니라 -4.9%, "
            "2021년은 4.3%가 아니라 4.7%입니다.",
            ("마이너스 성장은 "
             + ", ".join(f"{y}년 {act[y]}%" for y in neg)
             + f", 모두 {len(neg)}해입니다."),
            f"가장 높았던 해는 {hi}년 {act[hi]}%입니다.",
            "물가를 걷어낸 실질 기준입니다. 명목 성장률과 다릅니다.",
            "분기 성장률 차트와 숫자를 섞으면 안 됩니다. 분기는 전 분기 "
            "대비와 전년 동기 대비가 따로 있고 계절조정 여부도 다릅니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {SLIDE} {len(years)}점 {years[0]}~{years[-1]} | "
          f"{item['seriesNames']}")
    print(f"    마이너스 {neg} | 최고 {hi}년 {act[hi]}%")
    print(f"    전망 " + ", ".join(f"{y} {FORECAST[y][0]}%"
                                   for y in sorted(FORECAST)))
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

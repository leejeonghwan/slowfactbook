#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""경제심리지수(ESI) — 원계열과 순환변동치.

  python3 scripts/esi.py            # 미리보기
  python3 scripts/esi.py --apply

표는 한국은행 ECOS 513Y001 경제심리지수다. 2003년 1월부터 월별로 있고
항목이 둘이다.
  E1000  원계열
  E2000  순환변동치

경제심리지수가 무엇인가.
  기업경기실사지수(BSI)와 소비자동향지수(CSI) 가운데 경기 흐름을 잘
  보여주는 항목을 뽑아 합성한 지수다. 2003년 1월 이후 장기 평균이
  100이 되도록 맞춰져 있다. 100보다 크면 과거 평균보다 낙관이다.

두 계열을 함께 그리는 이유.
  원계열은 계절과 일시적 충격에 흔들린다. 순환변동치는 그걸 걷어낸
  추세다. 한 달의 급락은 원계열에 크게 찍히고 순환변동치에는 작게
  찍힌다. 2024년 12월이 그렇다. 원계열은 93.4에서 83.6으로 9.8포인트
  떨어졌는데 순환변동치는 91.1에서 90.4로 0.7포인트만 움직였다.
  어느 쪽을 인용하느냐에 따라 같은 달의 그림이 달라지므로 둘을 같이
  둔다.

인용할 때 주의할 것.
  언론이 쓰는 '경제심리지수'는 대개 원계열이다. 2025년 12월 슬로우뉴스
  기사가 "83까지 떨어졌다가 94까지 회복"이라고 쓴 것도 원계열이다.
  순환변동치를 같은 문장에 섞으면 숫자가 어긋난다.

  소비자심리지수(CCSI)와도 다른 지표다. CCSI 는 소비자동향조사만 쓰고
  ESI 는 기업 조사를 합성한다. 팩트북의 소비자 심리지수 차트(c0874)와
  숫자를 섞으면 안 된다.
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

SLIDE = "manual-esi"
STAT = "513Y001"
RAW, CYC = "E1000", "E2000"
URL = "https://ecos.bok.or.kr/"
BLUE, GREY = "#2a5ca8", "#6e6e6e"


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


def ecos(key, item, tries=3):
    end = datetime.datetime.now(KST).strftime("%Y%m")
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
         f"1/5000/{STAT}/M/200301/{end}/{item}")
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            rows = d.get("StatisticSearch", {}).get("row", [])
            v = {r["TIME"]: float(r["DATA_VALUE"]) for r in rows
                 if r.get("DATA_VALUE") not in (None, "", "-")}
            if len(v) < 200:
                raise RuntimeError(f"{len(v)}달뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"ECOS {STAT}/{item} 를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("ECOS_API_KEY")
    if not key:
        print("ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    raw = ecos(key, RAW)
    cyc = ecos(key, CYC)
    ms = sorted(set(raw) & set(cyc))
    print(f"    받음: {len(ms)}달 {ms[0]}~{ms[-1]} "
          f"(끝달 원계열 {raw[ms[-1]]}, 순환변동치 {cyc[ms[-1]]})")

    # ---- 검산 1. 두 계열의 달이 같은가 ---------------------------
    if len(ms) != len(raw) or len(ms) != len(cyc):
        print(f"  검산 실패: 달 수가 다르다 "
              f"(원계열 {len(raw)}, 순환변동치 {len(cyc)}, 겹침 {len(ms)})")
        return 1

    # ---- 검산 2. 값이 터무니없지 않은가 --------------------------
    allv = [raw[m] for m in ms] + [cyc[m] for m in ms]
    if not (50 < min(allv) and max(allv) < 150):
        print(f"  검산 실패: 지수 범위가 {min(allv)}~{max(allv)}")
        return 1

    # ---- 검산 3. 계엄 달이 그 무렵 최저인가 ----------------------
    #   2003년 이후 전체로 보면 금융위기와 감염병 확산 때가 더 낮아서
    #   순위로 거는 것은 뜻이 없다. 대신 2023년부터 2025년까지 36달
    #   안에서 2024년 12월이 가장 낮아야 한다. 계열을 잘못 집었거나
    #   항목이 바뀌면 여기서 걸린다.
    win = [m for m in ms if "202301" <= m <= "202512"]
    bot = min(win, key=lambda m: raw[m])
    if bot != "202412":
        print(f"  검산 실패: 2023~2025년 {len(win)}달 가운데 가장 낮은 "
              f"달이 {bot}({raw[bot]})다. 2024년 12월이 아니다")
        return 1
    rank = sorted(ms, key=lambda m: raw[m]).index("202412") + 1
    print(f"    검산 통과: 2024년 12월 원계열 {raw['202412']}이 "
          f"2023~2025년 {len(win)}달 가운데 가장 낮음 "
          f"(2003년 이후 {len(ms)}달 가운데 {rank}번째)")

    # ---- 검산 4. 작년 기사가 쓴 두 숫자가 원계열에서 나오는가 ----
    #   2025년 12월 슬로우뉴스 기사가 83 과 94 를 썼다.
    if not (abs(raw["202412"] - 83) < 1.5 and abs(raw["202511"] - 94) < 1.5):
        print(f"  검산 실패: 작년 기사의 83과 94가 재현되지 않는다 "
              f"(2024-12 {raw['202412']}, 2025-11 {raw['202511']})")
        return 1
    print(f"    검산 통과: 작년 기사의 83과 94가 원계열에서 재현됨 "
          f"(2024-12 {raw['202412']}, 2025-11 {raw['202511']})")

    labs = [f"{m[:4]}-{m[4:]}" for m in ms]
    low = min(ms, key=lambda m: raw[m])
    pre, post = raw.get("202411"), raw.get("202412")
    last = ms[-1]
    over = [m for m in ms if m >= "202601" and cyc[m] >= 100]

    item = {
        "slide": SLIDE, "category": "소비와 물가",
        "title": "경제심리지수",
        "labels": labs,
        "series": [[raw[m] for m in ms], [cyc[m] for m in ms]],
        "seriesNames": ["원계열", "순환변동치"],
        "seriesColors": [BLUE, GREY],
        "unit": "지수", "vizType": "line",
        "source": (f"한국은행 ECOS 경제심리지수({STAT}). 기업경기실사지수와 "
                   f"소비자동향지수를 합성한 지수, 2003년 1월 이후 장기 "
                   f"평균이 100. {labs[0]}~{labs[-1]}."),
        "sourceUrl": URL,
        "notes": [
            f"{labs[-1]} 원계열은 {raw[last]}, 순환변동치는 "
            f"{cyc[last]}입니다. 100보다 크면 과거 평균보다 낙관이라는 "
            f"뜻입니다.",
            f"가장 낮았던 달은 {low[:4]}년 {int(low[4:])}월의 "
            f"{raw[low]}입니다. 비상계엄이 선포된 달입니다. 그 전달 "
            f"{pre}에서 {pre - post:.1f}포인트 떨어졌습니다.",
            ("순환변동치가 100을 넘은 것은 "
             + f"{over[0][:4]}년 {int(over[0][4:])}월부터입니다."
             if over else "순환변동치는 아직 100을 넘지 않았습니다."),
            "원계열은 계절과 일시적 충격에 흔들리고 순환변동치는 그걸 "
            "걷어낸 추세입니다. 2024년 12월에 원계열은 9.8포인트 "
            "떨어졌는데 순환변동치는 0.7포인트만 움직였습니다. 어느 "
            "쪽을 인용하느냐에 따라 같은 달의 그림이 달라집니다.",
            "언론이 쓰는 '경제심리지수'는 대개 원계열입니다. 두 계열을 "
            "한 문장에 섞으면 숫자가 어긋납니다.",
            "소비자심리지수와 다른 지표입니다. 소비자심리지수는 "
            "소비자동향조사만 쓰고 경제심리지수는 기업 조사를 합성합니다. "
            "두 숫자를 섞으면 안 됩니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {SLIDE} {len(labs)}점 {labs[0]}~{labs[-1]} | "
          f"{item['seriesNames']}")
    print(f"    최저 {low} 원계열 {raw[low]} | 끝달 원계열 {raw[last]} "
          f"순환변동치 {cyc[last]}")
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

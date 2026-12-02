#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""GDP 대비 공공사회복지지출 나라 비교(c0754, c0755).

  python3 scripts/socx_compare.py            # 미리보기
  python3 scripts/socx_compare.py --apply

원천.
  OECD SOCX(Social Expenditure Database)를 SDMX 로 받는다.
  dataflow  OECD.ELS.SPD,DSD_SOCX_AGG@DF_SOCX_AGG
  키        {나라}.A.SOCX.PT_B1GQ.ES10._T._T._Z
            ES10 이 공공(Public)이다. 법정민간(ES20)이나 순(ES40)을
            섞으면 숫자가 달라진다.

왜 2024년이 아니라 2022년인가.
  보고가 나라마다 늦다. 2024년은 25개국, 2023년은 35개국뿐이고
  일본은 2022년, 영국은 2023년이 마지막이다. 비교 차트에서 어떤
  나라는 2024년, 어떤 나라는 2022년을 쓰면 그건 비교가 아니다.
  전원이 실측으로 있는 가장 최근 해를 골라 한 해로 통일한다.
  YEAR 는 고정값이 아니라 아래 pick() 이 해마다 다시 고른다.

OECD 평균을 조심할 것.
  이 표의 'OECD' 는 OECD 가 직접 공표하는 집계다. 보고한 나라만으로
  단순평균을 내면 다른 숫자가 나온다. 직접 계산하지 말고 OECD 행을
  그대로 쓴다. 검산 2가 그 둘이 얼마나 벌어지는지 찍어둔다.

c0754 가 왜 틀렸는가.
  기존 값은 2020년 기준이었고 출처가 'OECD, 2023년 1월 자료' 였다.
  한국 14.4, 미국 24.5, OECD 평균 23.0 이었는데 OECD SOCX 의 2020년
  값은 한국 14.803, 미국 25.894, OECD 21.178 이다. 어느 기준인지
  확인되지 않아 전면 재작성한다.

  2020년은 코로나 지출로 모든 나라가 부풀었던 해다. 그 해의 OECD
  평균 23.0 을 최근 한국 값과 나란히 놓으면 격차가 과장된다.
"""
import argparse
import csv
import datetime
import io
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

FLOW = "OECD.ELS.SPD,DSD_SOCX_AGG@DF_SOCX_AGG"
KEY = ".A.SOCX.PT_B1GQ.ES10._T._T._Z"
BASE = "https://sdmx.oecd.org/public/rest/data"
URL = "https://data-explorer.oecd.org/"
BLUE, GREY = "#2a5ca8", "#9a9a9a"

# c0754 가 비교하는 나라. 한글 표기는 기존 차트를 따른다.
NINE = [("KOR", "한국"), ("SWE", "스웨덴"), ("DNK", "덴마크"),
        ("FRA", "프랑스"), ("GBR", "영국"), ("NLD", "네덜란드"),
        ("JPN", "일본"), ("USA", "미국")]
AVG = ("OECD", "OECD 평균")


def fetch(tries=3):
    """{해: {나라: 비율}}, {나라: 이름}. urllib 이 403 을 받는 자리라
    elderly_jobs.py 와 같이 curl 로 받는다."""
    u = f"{BASE}/{FLOW}/{KEY}?startPeriod=1980&endPeriod=2030"
    last = None
    for i in range(tries):
        try:
            r = subprocess.run(
                ["curl", "-sS", "--max-time", "120", "--max-filesize",
                 "20000000", "-H",
                 "Accept: application/vnd.sdmx.data+csv; version=1.0.0; "
                 "labels=both", u],
                capture_output=True, text=True, timeout=150)
            rows = list(csv.DictReader(io.StringIO(r.stdout)))
            if len(rows) < 500:
                raise RuntimeError(f"{len(rows)}행뿐이다 "
                                   f"({r.stdout[:80]})")
            out, name = {}, {}
            for r in rows:
                v = r.get("OBS_VALUE")
                if v in (None, ""):
                    continue
                area = r["REF_AREA: Reference area"]
                code, _, nm = area.partition(": ")
                name[code] = nm
                out.setdefault(r["TIME_PERIOD: Time period"], {})[code] = float(v)
            return out, name
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"OECD SOCX 를 받지 못했다: {last}")


def pick(d):
    """비교에 필요한 나라가 전원 실측으로 있는 가장 최근 해."""
    need = [c for c, _ in NINE] + [AVG[0]]
    for y in sorted(d, reverse=True):
        if all(c in d[y] for c in need):
            return y
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    d, name = fetch()
    ys = sorted(d)
    print(f"    OECD SOCX {len(ys)}해 {ys[0]}~{ys[-1]}")
    for y in ys[-4:]:
        print(f"      {y} 보고 {len(d[y])}곳")

    year = pick(d)
    if not year:
        print("  검산 실패: 비교 대상이 전원 있는 해가 없다")
        return 1
    newest = ys[-1]
    print(f"    고른 해 {year} (가장 최근 해 {newest} 는 "
          f"{len(d[newest])}곳뿐)")

    cur = d[year]

    # ---- 검산 1. 한국 값이 c0231 과 맞는가 -------------------------
    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}
    ref = old.get("c0231")
    if not ref:
        print("  검산 실패: c0231 을 찾지 못했다")
        return 1
    rk = {str(l): v for l, v in zip(ref["labels"], ref["series"][0])}
    mine, theirs = cur["KOR"], rk.get(year)
    if theirs is None or abs(mine - theirs) > 0.11:
        print(f"  검산 실패: {year}년 한국이 c0231 과 다르다 "
              f"(OECD {mine}, 보건복지부 {theirs})")
        return 1
    print(f"    검산 통과: {year}년 한국 OECD {mine} vs 보건복지부 "
          f"{theirs}")

    # ---- 검산 2. OECD 행과 단순평균이 얼마나 다른가 ----------------
    ctry = {c: v for c, v in cur.items() if c != "OECD"}
    simple = sum(ctry.values()) / len(ctry)
    gap = abs(simple - cur["OECD"])
    print(f"    검산 메모: OECD 공표 {cur['OECD']:.3f} vs 보고 "
          f"{len(ctry)}곳 단순평균 {simple:.3f} (차이 {gap:.3f}%p). "
          f"공표값을 쓴다")
    if gap > 3:
        print("  검산 실패: 둘이 너무 벌어진다. 집계 기준을 다시 보라")
        return 1

    # ---- 검산 3. 한국이 OECD 평균보다 낮은가 -----------------------
    if cur["KOR"] >= cur["OECD"]:
        print(f"  검산 실패: 한국 {cur['KOR']} 이 OECD 평균 "
              f"{cur['OECD']} 보다 낮지 않다. 기준을 다시 보라")
        return 1
    print(f"    검산 통과: 한국 {cur['KOR']:.1f} < OECD 평균 "
          f"{cur['OECD']:.1f} (차이 {cur['OECD'] - cur['KOR']:.1f}%p)")

    # ---- 검산 4. 값이 상식 범위인가 --------------------------------
    bad = [(c, v) for c, v in cur.items() if not 0 < v < 45]
    if bad:
        print(f"  검산 실패: 터무니없는 값 {bad}")
        return 1
    print(f"    검산 통과: {len(cur)}곳 모두 0~45% 안")

    src = (f"OECD 사회지출(SOCX) 공공사회복지지출, GDP 대비 비율, "
           f"{year}년. 법정민간지출과 자발적민간지출을 뺀 공공지출만이다. "
           f"단위: %.")
    why = (f"{year}년을 쓴 이유는 비교 대상이 모두 실측으로 있는 가장 "
           f"최근 해이기 때문입니다. 가장 최근 해인 {newest}년은 "
           f"{len(d[newest])}곳만 보고했고 일본과 영국이 빠져 있습니다. "
           f"나라마다 다른 해를 쓰면 비교가 되지 않습니다.")

    # ---- c0754 아홉 칸 --------------------------------------------
    nine = NINE + [AVG]
    labs9 = [k for _, k in nine]
    vals9 = [round(cur[c], 1) for c, _ in nine]
    c754 = {
        "id": "c0754", "labels": labs9, "series": [vals9],
        "seriesNames": [f"{year}년"],
        "labelColors": {"한국": "#c0322f", "OECD 평균": GREY},
        "unit": "%", "vizType": "bar", "source": src, "sourceUrl": URL,
        "notes": [
            f"{year}년 한국은 {cur['KOR']:.1f}%, OECD 평균은 "
            f"{cur['OECD']:.1f}%입니다. 차이는 "
            f"{cur['OECD'] - cur['KOR']:.1f}%포인트입니다.",
            why,
            "공공지출만입니다. 법정민간지출과 자발적민간지출을 더한 "
            "총사회복지지출은 이보다 큽니다. 두 기준을 섞으면 안 됩니다.",
            "2020년 수치와 섞지 마십시오. 코로나 지출로 모든 나라가 "
            "부풀었던 해라 그 해의 OECD 평균(21.2%)을 최근 한국 값과 "
            "나란히 놓으면 격차가 왜곡됩니다.",
            "GDP 대비 비율이라 분모인 경제 규모가 커지면 지출을 늘려도 "
            "비율은 그대로일 수 있습니다.",
        ],
        "revised": ymd,
    }

    # ---- c0755 전체 순위 ------------------------------------------
    order = sorted(ctry, key=lambda c: -ctry[c])
    labs = [name.get(c, c) for c in order]
    vals = [round(ctry[c], 3) for c in order]
    # OECD 평균을 제자리에 끼워 넣는다
    pos = sum(1 for c in order if ctry[c] > cur["OECD"])
    labs.insert(pos, "OECD")
    vals.insert(pos, round(cur["OECD"], 3))
    krank = labs.index(name.get("KOR", "Korea")) + 1
    c755 = {
        "id": "c0755", "labels": labs, "series": [vals],
        "seriesNames": [f"{year}"],
        "labelColors": {name.get("KOR", "Korea"): "#c0322f", "OECD": GREY},
        "unit": "%", "vizType": "bar", "source": src, "sourceUrl": URL,
        "notes": [
            f"{year}년 보고한 {len(ctry)}곳을 높은 순으로 세웠습니다. "
            f"한국은 {krank}번째이고 {cur['KOR']:.1f}%입니다.",
            why,
            "회색 막대는 나라가 아니라 OECD 가 공표한 평균입니다. "
            "보고한 나라만으로 낸 단순평균과 다릅니다.",
            "공공지출만입니다. 법정민간지출과 자발적민간지출은 "
            "빠져 있습니다.",
        ],
        "revised": ymd,
    }

    print(f"\n  c0754 {year}년 {len(labs9)}칸")
    print("    " + ", ".join(f"{k} {v}" for k, v in zip(labs9, vals9)))
    print(f"\n  c0755 {year}년 {len(labs)}칸 (한국 {krank}번째)")
    print("    위 5곳 " + ", ".join(f"{labs[i]} {vals[i]}" for i in range(5)))
    print("    아래 5곳 " + ", ".join(f"{labs[i]} {vals[i]}"
                                      for i in range(len(labs) - 5, len(labs))))

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    for item in (c754, c755):
        o = ov.setdefault(item["id"], {})
        o.update(item)
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))
    print("-> data/overrides.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

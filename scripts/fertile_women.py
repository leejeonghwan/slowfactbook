#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""출산이 몰리는 나이의 여성 인구(m-0056).

  KOSIS_API_KEY=... python3 scripts/fertile_women.py --fetch   # 원자료 받기
  python3 scripts/fertile_women.py                             # 미리보기
  python3 scripts/fertile_women.py --apply

왜 이 차트인가.
  2023년에 바닥을 친 출생아 수가 2024년부터 다시 늘었다. 혼인도 함께
  늘었다. 그런데 반등의 얼마가 정책이고 얼마가 인구 구조인지는 분모를
  봐야 가려진다. 아이를 낳는 사람이 늘어난 것인지, 낳을 나이의 사람이
  늘어난 것인지는 다른 이야기다.

  한국에서 출산은 30대 초반에 가장 몰린다. 그 나이의 여성 인구가
  2020년부터 늘고 있다. 1991년부터 1995년 사이에 태어난 2차 에코붐
  세대가 그 구간에 들어섰기 때문이다. 그리고 그 흐름은 곧 꺾인다.

무엇을 담나.
  25~29세, 30~34세, 35~39세 여성 인구를 2000년부터 2050년까지 그린다.
  2025년까지는 확정 추계이고 그 뒤는 중위 시나리오다.

출처.
  국가데이터처 장래인구추계 1세별 추계인구(DT_1BPA001), 중위 가정,
  여자. pop_projection.py 가 쓰는 표와 같지만 그쪽은 남녀 전체를
  받는다. 여기서는 여자만 따로 받아 캐시에 둔다.

검산.
  세 칸의 합이 같은 표에서 받은 25~39세 여성 합과 맞는지 본다. 또
  해가 끊기지 않는지, 세 칸 모두 음수가 없는지 확인한다.
"""
import argparse
import datetime
import json
import os
import re
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
SRC = os.path.join(DATA, "fertile_women.json")
KST = datetime.timezone(datetime.timedelta(hours=9))

URL = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1BPA001"
START, END = 2000, 2050

# (칸 이름, 나이 구간, 색)
BANDS = [
    ("25~29세", (25, 29), "#9a9a9a"),
    ("30~34세", (30, 34), "#2a5ca8"),
    ("35~39세", (35, 39), "#c87d3f"),
]


def call(key, s, e):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": "101", "tblId": "DT_1BPA001", "prdSe": "Y",
         "startPrdDe": str(s), "endPrdDe": str(e),
         "itmId": "T10+", "objL1": "1+", "objL2": "2+", "objL3": "ALL"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=240).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS: {str(d)[:200]}")
    return d


def fetch(key):
    out = {}
    for a in range(START, END + 1, 20):
        b = min(a + 19, END)
        for r in call(key, a, b):
            if not r.get("DT"):
                continue
            nm = str(r["C3_NM"]).replace(" ", "")
            m = re.fullmatch(r"(\d{1,2})세", nm)
            if not m:
                continue
            age = int(m.group(1))
            if 25 <= age <= 39:
                out.setdefault(r["PRD_DE"], {})[str(age)] = float(r["DT"])
    blob = {"fetched": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
            "age": out}
    with open(SRC, "w", encoding="utf-8") as fh:
        json.dump(blob, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"-> {SRC} ({len(out)}개 연도)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    if a.fetch:
        key = os.environ.get("KOSIS_API_KEY")
        if not key:
            raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
        fetch(key)
    if not os.path.exists(SRC):
        print(f"  {SRC} 가 없다. --fetch 로 먼저 받는다")
        return 2
    blob = json.load(open(SRC, encoding="utf-8"))
    age = blob["age"]
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    yrs = sorted(int(y) for y in age)
    if yrs != list(range(yrs[0], yrs[-1] + 1)):
        print("  검산 실패: 해가 끊긴다")
        return 1
    print(f"    검산 통과: {yrs[0]}년부터 {yrs[-1]}년까지 빠진 해가 없다")

    ser = []
    for nm, (lo, hi), _ in BANDS:
        v = [sum(age[str(y)].get(str(x), 0.0) for x in range(lo, hi + 1))
             for y in yrs]
        if min(v) <= 0:
            print(f"  검산 실패: {nm} 에 0 이하인 해가 있다")
            return 1
        ser.append([round(x / 10000, 1) for x in v])
    tot = [sum(age[str(y)].get(str(x), 0.0) for x in range(25, 40))
           for y in yrs]
    off = [(yrs[i], round(sum(s[i] for s in ser), 1), round(tot[i] / 10000, 1))
           for i in range(len(yrs))
           if abs(sum(s[i] for s in ser) - tot[i] / 10000) > 0.15]
    if off:
        print(f"  검산 실패: 세 칸의 합이 25~39세 합과 다르다 {off[:4]}")
        return 1
    print(f"    검산 통과: {len(yrs)}해 모두 세 칸의 합이 "
          f"25~39세 여성 전체와 같다")

    i30 = 1
    v30 = ser[i30]
    # 2000년대 초반에 더 높은 봉우리가 있고 2050년이 가장 낮다. 그래서
    # 전체 최대와 최소를 쓰면 엉뚱한 해를 가리킨다. 지금 이야기하려는
    # 것은 2010년대 후반에 바닥을 친 뒤 다시 올라온 이번 주기다.
    lo = min((i for i, y in enumerate(yrs) if 2015 <= y <= 2030),
             key=lambda i: v30[i])
    hi = max((i for i, y in enumerate(yrs) if yrs[lo] <= y <= 2035),
             key=lambda i: v30[i])
    base = yrs.index(2025) if 2025 in yrs else 0
    out = {
        "slide": "m-0056", "category": "인구",
        "title": "출산이 몰리는 나이의 여성 인구",
        "labels": [str(y) for y in yrs],
        "series": ser,
        "seriesNames": [nm + "." for nm, _, _ in BANDS],
        "seriesColors": [c for _, _, c in BANDS],
        "unit": "만 명", "vizType": "line", "yMin": 0,
        "source": (f"국가데이터처 장래인구추계 1세별 추계인구, 여자. "
                   f"{yrs[0]}~{yrs[-1]}년. {yrs[base]}년 이후는 중위 "
                   f"시나리오. 단위: 만 명."),
        "sourceUrl": URL,
        "notes": [
            f"30~34세 여성은 {yrs[lo]}년 {v30[lo]:,.0f}만 명으로 바닥을 "
            f"친 뒤 {yrs[hi]}년 {v30[hi]:,.0f}만 명까지 올라옵니다. "
            f"1991년부터 1995년 사이에 태어난 2차 에코붐 "
            f"세대가 이 나이에 들어섰기 때문입니다.",
            f"그 뒤로는 줄어듭니다. {yrs[hi]}년을 꼭지로 2037년 "
            f"{v30[yrs.index(2037)]:,.0f}만 명까지 "
            f"{(1 - v30[yrs.index(2037)] / v30[hi]) * 100:.0f}% "
            f"줄어듭니다. 11년 사이의 일입니다.",
            f"출생아 수가 2024년부터 다시 늘어난 것을 읽을 때 이 그림이 "
            f"필요합니다. 아이를 낳는 비율이 올라간 것인지, 낳을 나이의 "
            f"사람이 늘어난 것인지는 다른 이야기입니다. 둘 다일 수도 "
            f"있습니다.",
            f"25~29세는 이미 줄고 있습니다. {yrs[0]}년 "
            f"{ser[0][0]:,.0f}만 명에서 {yrs[-1]}년 {ser[0][-1]:,.0f}만 "
            f"명이 됩니다. 30~34세의 다음 차례입니다.",
            f"{yrs[base]}년까지는 확정된 추계이고 그 뒤는 중위 "
            f"시나리오입니다. 이 구간의 인구는 이미 태어난 사람들이라 "
            f"출산율 가정에 거의 영향을 받지 않습니다. 국제 이동만이 "
            f"변수입니다.",
            "여성 인구만 센 것이고 혼인 여부나 출산 의향은 들어 있지 "
            "않습니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {out['slide']} {out['title']} {len(yrs)}점 "
          f"({yrs[0]}~{yrs[-1]})")
    for nm, s in zip(out["seriesNames"], ser):
        print(f"    {nm:10s} {s[0]:>6,.1f} -> {s[-1]:>6,.1f} 만 명 "
              f"(최대 {max(s):,.1f})")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    hit = [i for i, x in enumerate(items) if x.get("slide") == out["slide"]]
    if hit:
        ex = items[hit[0]]
        keep = {k: ex[k] for k in ("slide", "id") if k in ex}
        items[hit[0]] = {**out, **keep}
    else:
        items.append(out)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {out['slide']} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

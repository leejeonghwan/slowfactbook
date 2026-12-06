#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""연령대별 실질임금 두 장.

  python3 scripts/wage_age_real.py            # 미리보기
  python3 scripts/wage_age_real.py --apply

  연령대별 실질임금
  연령대별 실질임금 증감률

왜 원자료를 집계했나.
  근로형태별 부가조사가 KOSIS 에 올리는 임금 표는 근로형태별과 성별
  시간제 둘뿐이다. 연령계층별 월평균임금 표가 없고 보도자료에도
  없다. 연령대별로 보려면 마이크로데이터를 직접 집계하는 수밖에
  없다. 고용노동부 고용형태별근로실태조사에는 연령별 임금이 있지만
  조사도 기준도 달라(2025년 29세 이하 월임금총액 269만 원) 부가조사
  수치와 섞으면 안 된다.

읽는 자료.
  data/eaps_wage.json 하나다. 원자료가 아니라 연령대별 집계다.
  국가통계자료 제공 및 이용에 관한 규정 제17조가 제공받은 원자료를
  활용이 끝난 뒤 폐기하도록 정하고 있어 저장소에는 집계만 둔다.

집계를 다시 만드는 법.
  MDIS(mdis.mods.go.kr) 다운로드 서비스에서 노동 -> 경제활동인구조사
  -> 8월_근로형태별(제공)을 연도별로 받는다. 한 번에 다섯 해까지만
  고를 수 있어 두 번에 나눠 받는다. 항목은 전부, 형식은
  CSV(항목명포함). 받은 CSV 를 한 폴더에 풀고 scripts/_eaps_build.py
  를 돌리면 이 JSON 이 나온다.

실질화.
  한국은행 소비자물가지수(901Y009)의 8월 값으로 나눈다. 조사가 8월
  기준이라 연평균이 아니라 8월을 쓴다. 기준은 2020년이다. 지수가
  2020년 평균을 100으로 잡은 계열이라 그대로 쓰면 2020년 가격이
  된다.

검산.
  해마다의 전체 임금근로자 평균이 공표값과 맞는지 본다. 연령별은
  공표가 없어 대조할 데가 없지만, 같은 자료 같은 가중값으로 낸
  전체가 맞으면 연령별도 같은 방식으로 맞다고 본다.
"""
import argparse
import datetime
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

SRC = os.path.join(DATA, "eaps_wage.json")
URL = "https://mdis.mods.go.kr/"
S_LEVEL = "manual-wage-age-real"
S_CHANGE = "manual-wage-age-real-change"
BASE = 2020                      # 물가지수 기준년
AGES = ["20대", "30대", "40대", "50대", "60세 이상"]
SHADE = ["#c0322f", "#2a5ca8", "#5b8bc9", "#6e6e6e", "#e0a765"]
UP, DN = "#2a5ca8", "#c0322f"

# 공표된 임금근로자 월평균임금(8월, 만 원). KOSIS 101/DT_1DE7082S.
PUB = {"2017": 243.0, "2018": 255.8, "2019": 264.3, "2020": 268.1,
       "2021": 273.4, "2022": 288.0, "2023": 300.7, "2024": 312.8,
       "2025": 320.5, "2026": 330.5}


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


def cpi_aug(key, y0, y1):
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/1/400/"
         f"901Y009/M/{y0}01/{y1}12/0")
    d = json.loads(urllib.request.urlopen(u, timeout=60).read().decode("utf-8"))
    rows = d.get("StatisticSearch", {}).get("row")
    if not rows:
        raise RuntimeError("소비자물가지수를 받지 못했다")
    m = {r["TIME"]: float(r["DATA_VALUE"]) for r in rows if r.get("DATA_VALUE")}
    return {str(y): m.get(f"{y}08") for y in range(int(y0), int(y1) + 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("ECOS_API_KEY")
    if not key:
        print("ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    if not os.path.exists(SRC):
        print(f"  {SRC} 가 없다. 머리글의 다시 만드는 법을 보라")
        return 2
    doc = json.load(open(SRC, encoding="utf-8"))
    Y = doc["years"]
    ys = sorted(Y)

    # ---- 검산 1. 전체 평균이 공표값과 맞는가 ---------------------
    bad = [(y, Y[y]["all"], PUB[y]) for y in ys
           if y in PUB and abs(Y[y]["all"] - PUB[y]) > 0.1]
    seen = [y for y in ys if y in PUB]
    if len(seen) < len(ys):
        print(f"  검산 실패: 공표값을 모르는 해가 있다 "
              f"{[y for y in ys if y not in PUB]}")
        return 1
    if bad:
        print(f"  검산 실패: 전체 평균이 공표값과 다르다 {bad[:3]}")
        return 1
    print(f"    검산 통과: {len(ys)}해 모두 전체 평균이 공표값과 "
          f"0.1만 원 안에서 같다")

    # ---- 검산 2. 연령대가 다 있고 표본이 넉넉한가 ----------------
    for y in ys:
        miss = [k for k in AGES if k not in Y[y]["age"]]
        if miss:
            print(f"  검산 실패: {y}년에 {miss} 가 없다")
            return 1
        small = [(k, Y[y]["age"][k]["sample"]) for k in AGES
                 if Y[y]["age"][k]["sample"] < 500]
        if small:
            print(f"  검산 실패: {y}년에 표본이 적은 연령대가 있다 {small}")
            return 1
    lo = min(Y[y]["age"][k]["sample"] for y in ys for k in AGES)
    print(f"    검산 통과: 연령대마다 해마다 표본이 적어도 {lo:,}명")

    cpi = cpi_aug(key, ys[0], ys[-1])
    gap = [y for y in ys if not cpi.get(y)]
    if gap:
        print(f"  검산 실패: 물가지수가 없는 해가 있다 {gap}")
        return 1

    # ---- 검산 3. 기준년 물가지수가 100 언저리인가 ----------------
    b = cpi.get(str(BASE))
    if b and abs(b - 100) > 1.5:
        print(f"  검산 실패: {BASE}년 8월 물가지수가 {b}다. 지수 기준년이 "
              f"바뀐 것 같으니 BASE 를 다시 봐야 한다")
        return 1
    print(f"    검산 통과: {BASE}년 8월 물가지수 {b} (기준년 확인)")

    real = {y: {k: Y[y]["age"][k]["avg"] / cpi[y] * 100 for k in AGES}
            for y in ys}
    y0, y1 = ys[0], ys[-1]
    y5 = str(int(y1) - 5)
    if y5 not in real:
        y5 = y0
    chg = {k: (real[y1][k] / real[y5][k] - 1) * 100 for k in AGES}
    down = [k for k in AGES if chg[k] < 0]

    note_base = [
        f"{BASE}년 가격으로 바꾼 실질임금입니다. 물가를 걷어낸 값이라 "
        f"그해 받은 금액 그대로가 아닙니다. {y1}년 명목으로는 20대 "
        f"{Y[y1]['age']['20대']['avg']:,.0f}만 원입니다.",
        "최근 3개월 월평균임금이고 해마다 8월 기준입니다. 물가지수도 "
        "8월 값을 썼습니다.",
        "임금근로자만입니다. 고용주와 자영업자, 무급가족종사자는 "
        "빠집니다.",
        f"공표 통계에 연령대별 임금표가 없어 원자료를 직접 집계했습니다. "
        f"해마다 전체 임금근로자 평균이 공표값과 0.1만 원 안에서 맞는 "
        f"것을 {len(ys)}해 모두 확인했습니다.",
        "표본조사입니다. 연령대로 쪼개면 그만큼 오차가 커집니다.",
        "고용노동부 고용형태별근로실태조사의 연령별 임금과는 조사도 "
        "기준도 달라 숫자를 섞으면 안 됩니다.",
    ]

    it_level = {
        "slide": S_LEVEL, "category": "노동",
        "title": "연령대별 실질임금",
        "labels": ys,
        "series": [[round(real[y][k], 1) for y in ys] for k in AGES],
        "seriesNames": AGES, "seriesColors": SHADE,
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 경제활동인구조사 8월 근로형태별 "
                   f"부가조사 공공용 마이크로데이터를 가중값으로 집계. "
                   f"한국은행 소비자물가지수(901Y009) 8월 값으로 "
                   f"{BASE}년 가격 환산. {y0}~{y1}년. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"{y1}년 20대 {real[y1]['20대']:,.0f}만 원, 30대 "
            f"{real[y1]['30대']:,.0f}만 원, 40대 "
            f"{real[y1]['40대']:,.0f}만 원, 50대 "
            f"{real[y1]['50대']:,.0f}만 원입니다.",
            f"{y5}년과 견주면 20대는 {real[y5]['20대']:,.0f}만 원에서 "
            f"{real[y1]['20대']:,.0f}만 원으로 줄었고 나머지는 "
            f"늘었습니다.",
            f"40대가 가장 높고 50대가 그다음입니다. 60세 이상은 "
            f"{real[y1]['60세 이상']:,.0f}만 원으로 20대보다 낮습니다.",
        ] + note_base,
        "updated": ymd,
    }

    it_chg = {
        "slide": S_CHANGE, "category": "노동",
        "title": f"연령대별 실질임금 증감률({y5}년 대비 {y1}년)",
        "labels": AGES, "series": [[round(chg[k], 1) for k in AGES]],
        "seriesNames": ["실질임금 증감률"],
        "unit": "%", "vizType": "column",
        "signColors": {"plus": UP, "minus": DN},
        "source": (f"국가데이터처 경제활동인구조사 8월 근로형태별 "
                   f"부가조사 공공용 마이크로데이터를 가중값으로 집계. "
                   f"한국은행 소비자물가지수(901Y009) 8월 값으로 "
                   f"{BASE}년 가격 환산. {y5}년 대비 {y1}년. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            (f"{'와 '.join(down)}만 줄었습니다." if down
             else "줄어든 연령대가 없습니다."),
            f"20대 {chg['20대']:+.1f}%, 30대 {chg['30대']:+.1f}%, 40대 "
            f"{chg['40대']:+.1f}%, 50대 {chg['50대']:+.1f}%, 60세 이상 "
            f"{chg['60세 이상']:+.1f}%입니다.",
            f"같은 기간 전체 임금근로자 평균은 "
            f"{(Y[y1]['all'] / cpi[y1]) / (Y[y5]['all'] / cpi[y5]) * 100 - 100:+.1f}% "
            f"입니다.",
            "파란 막대가 증가, 빨간 막대가 감소입니다.",
        ] + note_base,
        "updated": ymd,
    }

    print(f"\n  {y5}년 -> {y1}년 ({BASE}년 가격, 만 원)")
    for k in AGES:
        print(f"    {k:8} {real[y5][k]:7.1f} -> {real[y1][k]:7.1f}  "
              f"{chg[k]:+6.1f}%")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    d = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in d["items"] if i.get("slide")}
    for it in (it_level, it_chg):
        prev = idx.get(it["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear(); prev.update(it); prev.update(keep)
        else:
            d["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(d, fh, ensure_ascii=False, indent=1); fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

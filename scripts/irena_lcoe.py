#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""태양광과 육상풍력 균등화발전비용(m-0045).

  python3 scripts/irena_lcoe.py            # 미리보기
  python3 scripts/irena_lcoe.py --apply
  python3 scripts/irena_lcoe.py --fetch    # CSV 를 새로 받는다

출처.
  국제재생에너지기구(IRENA) 『Renewable Power Generation Costs in 2025』
  (2026년 7월 발간)의 세계 가중평균 균등화발전비용(LCOE)이다. 2010년부터
  2025년까지 열여섯 해다.

어디서 읽나.
  IRENA 는 이 수치를 PDF 보고서와 유료 데이터베이스로만 낸다. 다만 Our
  World in Data 가 보고서가 나올 때마다 같은 수치를 표로 옮겨 공개
  CSV 로 내놓는다. 그 CSV 를 읽는다. 예전에는 보고서에서 손으로 뽑은
  값을 data/irena_lcoe.json 에 넣어 두고 읽었는데, 그러면 보고서가
  나와도 사람이 갈아 끼우기 전까지 묵었다. 이제 자동으로 갱신된다.

수치를 어떻게 확인했나.
  보고서 본문에 적힌 2025년 값과 2010년 대비 하락률(태양광 44달러와
  -89%, 육상풍력 33달러와 -71%)을 못으로 박아 두고 CSV 값과 맞춰 본다.
  어긋나면 멈춘다. 2010년 값도 같은 방식으로 박아 두었다.

단위.
  원문은 킬로와트시당 달러다. 읽기 좋도록 1,000을 곱해 메가와트시당
  달러로 적는다. 2025년 불변 달러 기준이라 물가 상승분이 이미 빠져 있다.
  앞서 쓰던 2024년 보고서는 2024년 불변 달러였다. 기준 해가 바뀌면 옛
  구간의 값도 조금씩 달라진다.
"""
import argparse
import csv
import datetime
import io
import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "owid")
KST = datetime.timezone(datetime.timedelta(hours=9))

CSV_URL = ("https://ourworldindata.org/grapher/levelized-cost-of-energy.csv"
           "?v=1&csvType=full&useColumnShortNames=true")
URL = "https://ourworldindata.org/grapher/levelized-cost-of-energy"
REPORT = "Renewable Power Generation Costs in 2025"
PUBLISHED = "2026-07"
CURRENCY = "2025"

# 보고서 본문으로 맞춰 보는 못. (2010년 값, 끝값, 하락률)
PINS = {"solar_photovoltaic": (0.408, 0.0435, 0.89),
        "onshore_wind": (0.1136, 0.0329, 0.71)}
NAMES = {"solar_photovoltaic": ("태양광", "#e0a63c"),
         "onshore_wind": ("육상풍력", "#2a5ca8")}


def load(fetch):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "lcoe.csv")
    if fetch or not os.path.exists(path):
        req = urllib.request.Request(CSV_URL,
                                     headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=180) as r:
            raw = r.read()
        with open(path, "wb") as fh:
            fh.write(raw)
    rows = {}
    with open(path, encoding="utf-8") as fh:
        for d in csv.DictReader(fh):
            if d["entity"] == "World":
                rows[int(d["year"])] = d
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    rows = load(a.fetch)
    keys = list(PINS)
    yrs = [y for y in sorted(rows)
           if all(rows[y].get(k) not in ("", None) for k in keys)]
    if not yrs:
        print("  CSV 에서 두 계열이 함께 있는 해를 찾지 못했다")
        return 2
    L = {k: [float(rows[y][k]) for y in yrs] for k in keys}
    print(f"    OWID CSV: {REPORT}, {yrs[0]}~{yrs[-1]} {len(yrs)}해")

    # ---- 검산 1. 해가 끊기지 않는가 -----------------------------
    if yrs != list(range(yrs[0], yrs[-1] + 1)):
        miss = [y for y in range(yrs[0], yrs[-1] + 1) if y not in yrs]
        print(f"  검산 실패: 빠진 해가 있다 {miss}")
        return 1
    print(f"    검산 통과: {yrs[0]}년부터 {yrs[-1]}년까지 빠진 해가 없다")

    # ---- 검산 2. 보고서 본문과 맞는가 ---------------------------
    for k, (a0, a1, drop) in PINS.items():
        v = L[k]
        if abs(v[0] - a0) > 0.0015 or abs(v[-1] - a1) > 0.0015:
            print(f"  검산 실패: {k} 끝값이 보고서와 다르다 "
                  f"{v[0]:.4f}/{v[-1]:.4f} vs {a0}/{a1}")
            return 1
        got = 1 - v[-1] / v[0]
        if abs(got - drop) > 0.01:
            print(f"  검산 실패: {k} 하락률이 {got:.1%} 로 보고서의 "
                  f"{drop:.0%} 와 다르다")
            return 1
    print("    검산 통과: 두 계열의 2010년 값과 끝값과 하락률이 "
          "보고서 본문과 같다")

    # ---- 검산 3. 태양광이 더 가파르게 떨어졌는가 ------------------
    ds = 1 - L["solar_photovoltaic"][-1] / L["solar_photovoltaic"][0]
    dw = 1 - L["onshore_wind"][-1] / L["onshore_wind"][0]
    if ds <= dw:
        print(f"  검산 실패: 태양광 하락률 {ds:.0%} 가 육상풍력 "
              f"{dw:.0%} 보다 크지 않다")
        return 1
    print(f"    검산 통과: 태양광 {ds:.0%} 가 육상풍력 {dw:.0%} 보다 "
          f"가파르게 떨어졌다")

    labels = [str(y) for y in yrs]
    mwh = {k: [round(x * 1000) for x in v] for k, v in L.items()}
    s, w = mwh["solar_photovoltaic"], mwh["onshore_wind"]
    cross = [yrs[i] for i in range(len(yrs)) if s[i] < w[i]]
    lo = min(range(len(yrs)), key=lambda i: s[i])

    it = {
        "slide": "m-0045", "category": "기후와 에너지",
        "title": "태양광과 육상풍력 발전비용",
        "labels": labels,
        "series": [s, w],
        "seriesNames": [NAMES["solar_photovoltaic"][0] + ".",
                        NAMES["onshore_wind"][0] + "."],
        "seriesColors": [NAMES["solar_photovoltaic"][1],
                         NAMES["onshore_wind"][1]],
        "unit": "달러", "vizType": "line", "yMin": 0,
        "source": (f"국제재생에너지기구(IRENA) 『{REPORT}』"
                   f"({PUBLISHED[:4]}년 {int(PUBLISHED[5:])}월), Our World "
                   f"in Data 가 옮긴 표. 세계 가중평균 균등화발전비용"
                   f"(LCOE). {yrs[0]}~{yrs[-1]}년. 단위: 달러/MWh, "
                   f"{CURRENCY}년 불변 가격."),
        "sourceUrl": URL,
        "notes": [
            f"{yrs[-1]}년 태양광은 메가와트시당 {s[-1]}달러, 육상풍력은 "
            f"{w[-1]}달러입니다. {yrs[0]}년에는 태양광이 {s[0]}달러, "
            f"육상풍력이 {w[0]}달러였습니다.",
            f"열여섯 해 동안 태양광은 {ds:.0%}, 육상풍력은 {dw:.0%} "
            f"떨어졌습니다. 태양광이 처음에 네 배 가까이 비쌌던 것이 "
            f"이제는 비슷해졌습니다.",
            (f"태양광이 육상풍력보다 싸진 것은 {cross[0]}년입니다."
             if cross else
             "태양광은 아직 육상풍력보다 비쌉니다. 다만 차이가 "
             f"{yrs[0]}년 {s[0] - w[0]}달러에서 {yrs[-1]}년 "
             f"{s[-1] - w[-1]}달러로 좁혀졌습니다."),
            f"태양광은 {yrs[lo]}년 {s[lo]}달러로 바닥을 찍은 뒤 더 "
            f"내려가지 않고 있습니다. 보고서는 중국의 전력시장 개편으로 "
            f"금융비용이 오른 것을 까닭으로 듭니다. 균등화발전비용은 "
            f"건설비와 운영비뿐 아니라 자본비용도 함께 반영합니다.",
            f"중국을 빼면 숫자가 달라집니다. {yrs[-1]}년 세계 가중평균은 "
            f"태양광 55달러, 육상풍력 51달러입니다. 중국이 새로 지은 "
            f"설비의 가장 큰 몫을 차지해 세계 평균을 끌어내립니다.",
            f"{CURRENCY}년 불변 달러입니다. 물가 상승분이 이미 빠져 "
            f"있어서 그해그해의 명목 가격과 다릅니다. 기준 해가 바뀌면 "
            f"옛 구간의 값도 함께 조정됩니다.",
            "균등화발전비용은 발전소가 평생 만들 전력량으로 평생 들어갈 "
            "비용을 나눈 값입니다. 전력망을 보강하거나 저장장치를 "
            "더하는 비용은 들어 있지 않습니다. 발전원끼리 견줄 때는 이 "
            "점을 감안해야 합니다.",
            f"세계 가중평균입니다. 나라마다 일사량과 바람과 금리가 달라 "
            f"편차가 큽니다. 같은 보고서가 {yrs[-1]}년 육상풍력의 5분위와 "
            f"95분위를 21달러와 80달러로 적습니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {it['title']} {len(labels)}점 {labels[0]}~{labels[-1]}")
    for n, v in zip(it["seriesNames"], it["series"]):
        print(f"    {n:8s} {v[0]:>4} -> {v[-1]:>3} 달러/MWh")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    hit = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
    if hit:
        ex = items[hit[0]]
        # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
        # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
        # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
        same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
        if not same and ex.get("title") != it.get("title"):
            print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                  "골라라" % (it["slide"], ex.get("title")))
            return 1
        keep = {k: ex[k] for k in ("slide", "id") if k in ex}
        items[hit[0]] = {**it, **keep}
    else:
        items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {it['slide']} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

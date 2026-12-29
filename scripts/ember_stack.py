#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""나라별 발전원 구성 누적 차트(m-0039 ~ m-0043).

  python3 scripts/ember_stack.py            # 미리보기
  python3 scripts/ember_stack.py --apply

무엇을 담나.
  한국, 독일, 프랑스, 일본, 스페인, 스웨덴의 발전원별 발전량을 쌓아 그린다.
  ember_generation.py 의 선 차트(c2509 독일, c2513 프랑스)가 발전원끼리
  견주는 그림이라면, 이쪽은 한 나라의 전력이 무엇으로 채워지는지와 전체
  발전량이 어떻게 움직였는지를 함께 본다.

계열.
  쌓는 그림이므로 합이 총발전량과 맞아야 한다. 엠버의 발전원을 하나도
  빠뜨리지 않고 여덟 칸으로 묶었다. 석탄, 가스, 기타 화석, 원전, 수력,
  풍력, 태양광, 바이오와 기타 재생이다. 해마다 여덟 칸의 합이 엠버가 적은
  총발전량과 같은지 검산한다.

쌓는 순서.
  아래부터 화석(석탄, 기타 화석, 가스), 원전, 재생(수력, 바이오, 풍력,
  태양광)이다. 바닥이 줄고 꼭대기가 자라는 모양이 눈에 들어오게 했다.

나라를 고른 까닭.
  독일은 원전을 끝냈고 프랑스는 유지했다. 일본은 후쿠시마로 한꺼번에
  멈췄다가 더디게 돌아오는 중이다. 스페인은 재생 에너지가 절반을 넘었고
  스웨덴은 원전과 수력을 함께 써서 화석이 거의 없다. 한국까지 여섯을 같은
  기준과 같은 색으로 그려 나란히 볼 수 있게 했다. 한국은 비중(%)으로 그린
  c2136 과 c0958 이 이미 있지만 발전량(TWh)을 쌓은 그림은 없었다.
"""
import argparse
import csv
import datetime
import io
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

CSV = ("https://files.ember-energy.org/public-downloads/generation/"
       "outputs/release_generation_yearly_global.csv")
HOME = "https://ember-energy.org/data/yearly-electricity-data/"
START = 2000

# (쌓을 칸 이름, 엠버 발전원들, 색). 아래부터 쌓인다.
BANDS = [
    ("석탄", ["Coal"], "#5f5f5f"),
    ("기타 화석", ["Other fossil"], "#8a8a8a"),
    ("가스", ["Gas"], "#c87d3f"),
    ("원전", ["Nuclear"], "#8a6fb0"),
    ("수력", ["Hydro"], "#2f7d8f"),
    ("바이오와 기타 재생", ["Bioenergy", "Other renewables"], "#7a9a4a"),
    ("풍력", ["Wind"], "#2a5ca8"),
    ("태양광", ["Solar"], "#e0a63c"),
]

# (엠버 나라 이름, 한국 이름, slide 키, 그 나라만의 비고 두 줄)
LANDS = [
    ("South Korea", "한국", "m-0044", [
        "한국은 석탄과 원전과 가스 셋이 거의 전부입니다. 2025년에도 이 "
        "셋이 발전량의 88%를 차지합니다.",
        "태양광이 자라기는 했지만 다른 나라에 견주면 더딥니다. 풍력은 "
        "특히 적어서 2025년에도 3.7TWh 에 그칩니다. 스웨덴의 10분의 1 "
        "수준인데 스웨덴 전체 발전량은 한국의 4분의 1입니다.",
    ]),
    ("Germany", "독일", "m-0039", [
        "독일은 2023년 4월 마지막 원전 셋을 껐습니다. 2011년 후쿠시마 "
        "사고 직후 노후 원전 여덟 기를 멈추고 2022년 말 완전 폐쇄를 "
        "법으로 정한 뒤, 에너지 위기로 석 달 반 미뤘다가 끝냈습니다.",
        "보라색 띠가 사라진 자리를 파랑과 노랑이 채웠습니다. 다만 전체 "
        "높이도 함께 낮아졌습니다. 제조업 전력 수요가 줄고 전력을 "
        "수입으로 메운 몫이 늘어난 결과입니다.",
    ]),
    ("France", "프랑스", "m-0040", [
        "프랑스는 원전 비중이 세계에서 가장 높은 나라입니다. 보라색 띠가 "
        "거의 전부를 차지합니다.",
        "2022년에 띠가 움푹 들어갑니다. 배관 응력부식균열이 발견돼 "
        "원자로 여럿을 멈추고 점검하던 해입니다. 그해 프랑스는 사상 "
        "처음으로 전력 순수입국이 됐습니다.",
    ]),
    ("Japan", "일본", "m-0041", [
        "2011년 3월 후쿠시마 사고 뒤 일본은 원전을 모두 멈췄습니다. "
        "2014년에는 원전 발전량이 0이었습니다. 보라색 띠가 통째로 "
        "사라진 해입니다.",
        "그 자리를 가스와 석탄이 메웠습니다. 원전은 2015년부터 조금씩 "
        "돌아왔지만 사고 전 수준에는 한참 못 미칩니다. 대신 태양광이 "
        "빠르게 자랐습니다.",
    ]),
    ("Spain", "스페인", "m-0042", [
        "스페인은 석탄을 거의 없앴습니다. 2000년대에 가장 큰 발전원이던 "
        "석탄이 지금은 띠라고 부르기 어려울 만큼 얇습니다.",
        "풍력과 태양광이 그 자리를 채웠습니다. 2025년 4월 28일 이베리아 "
        "반도 대정전 뒤 재생 에너지 비중이 높은 전력망의 안정성을 두고 "
        "논쟁이 이어지고 있습니다. 이 차트는 연간 발전량이라 그날의 "
        "사건은 드러나지 않습니다.",
    ]),
    ("Sweden", "스웨덴", "m-0043", [
        "스웨덴은 화석연료가 거의 없습니다. 수력과 원전이 오랫동안 "
        "절반씩 받쳐 왔고 거기에 풍력이 더해졌습니다.",
        "원전을 줄이면서 풍력을 키웠지만 독일과 달리 원전을 끝내지는 "
        "않았습니다. 2023년에는 신규 원전 건설을 지원하는 쪽으로 정책을 "
        "돌렸습니다.",
    ]),
]


def get(url, timeout=240):
    req = urllib.request.Request(url, headers={"User-Agent": "slowfactbook/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def load():
    want = {a for a, _, _, _ in LANDS}
    out = {}
    for x in csv.DictReader(io.StringIO(get(CSV))):
        if x["Area"] not in want:
            continue
        y = x.get("Year")
        if not y or int(y) < START:
            continue
        g = x.get("Generation (TWh)")
        out[(x["Area"], x["Electricity source"], int(y))] = (
            float(g) if g not in (None, "") else None)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    D = load()
    yrs = sorted({k[2] for k in D})
    last = yrs[-1]
    labels = [str(y) for y in yrs]
    print(f"    받음: {len(D):,}칸 {yrs[0]}~{last}, 나라 {len(LANDS)}개")

    g = lambda ar, sr, y: D.get((ar, sr, y))                     # noqa
    def band(ar, nm, y):
        srcs = next(b[1] for b in BANDS if b[0] == nm)
        return sum(g(ar, s, y) or 0 for s in srcs)

    # ---- 검산. 여덟 칸의 합이 총발전량과 같은가 -------------------
    off = []
    for ar, ko, _, _ in LANDS:
        for y in yrs:
            tot = g(ar, "Total generation", y)
            if tot is None:
                off.append((ko, y, "총발전량 없음"))
                continue
            s = sum(band(ar, nm, y) for nm, _, _ in BANDS)
            if abs(s - tot) > max(0.5, tot * 0.002):
                off.append((ko, y, round(s, 1), round(tot, 1)))
    if off:
        print(f"  검산 실패: 쌓은 합이 총발전량과 다른 곳 {len(off)}군데 "
              f"{off[:4]}")
        return 1
    print(f"    검산 통과: 여덟 칸의 합이 {len(LANDS)}개 나라 "
          f"{len(yrs)}해 모두 총발전량과 같다")

    out = []
    for ar, ko, slide, own in LANDS:
        ser = [[round(band(ar, nm, y), 1) for y in yrs]
               for nm, _, _ in BANDS]
        tot = [round(g(ar, "Total generation", y), 1) for y in yrs]
        pick = lambda nm: ser[[b[0] for b in BANDS].index(nm)]      # noqa
        nuc, sol, wind = pick("원전"), pick("태양광"), pick("풍력")
        fos = [pick("석탄")[i] + pick("가스")[i] + pick("기타 화석")[i]
               for i in range(len(yrs))]
        cln = [tot[i] - fos[i] for i in range(len(yrs))]
        hi = max(range(len(yrs)), key=lambda i: tot[i])
        top = sorted(((ser[j][-1], BANDS[j][0]) for j in range(len(BANDS))),
                     reverse=True)[:3]
        out.append({
            "slide": slide, "category": "기후와 에너지",
            "title": f"{ko} 발전원 구성",
            "labels": labels, "series": ser,
            "seriesNames": [nm + "." for nm, _, _ in BANDS],
            "seriesColors": [c for _, _, c in BANDS],
            "unit": "TWh", "vizType": "area",
            # 쌓아 그리는 그림이라 바닥이 0 이어야 띠의 높이가 곧 발전량이
            # 된다. 자동 축에 맡기면 아래가 잘려 비율이 어긋나 보인다.
            "yMin": 0,
            "source": (f"엠버 Yearly Electricity Data, {ko}의 발전원별 "
                       f"발전량. {yrs[0]}~{last}년. 단위: TWh."),
            "sourceUrl": HOME,
            "notes": [
                f"{last}년 {ko}의 발전량은 {tot[-1]:,.0f}TWh 입니다. "
                + "가장 큰 발전원은 "
                + ", ".join(f"{n} {v:,.0f}TWh" for v, n in top)
                + " 순입니다.",
                f"화석연료(석탄과 가스와 기타 화석)는 {yrs[0]}년 "
                f"{fos[0]:,.0f}TWh 에서 {last}년 {fos[-1]:,.0f}TWh 로 "
                f"바뀌었고, 화석이 아닌 몫은 {cln[0]:,.0f}TWh 에서 "
                f"{cln[-1]:,.0f}TWh 가 됐습니다. 전체에서 화석이 차지하는 "
                f"비율은 {fos[0] / tot[0] * 100:.0f}% 에서 "
                f"{fos[-1] / tot[-1] * 100:.0f}% 입니다.",
                f"원전은 {yrs[0]}년 {nuc[0]:,.0f}TWh 에서 {last}년 "
                f"{nuc[-1]:,.0f}TWh, 풍력과 태양광을 더하면 "
                f"{wind[0] + sol[0]:,.0f}TWh 에서 "
                f"{wind[-1] + sol[-1]:,.0f}TWh 입니다.",
                f"전체 발전량이 가장 많았던 해는 {yrs[hi]}년으로 "
                f"{tot[hi]:,.0f}TWh 였습니다."
                + ("" if hi == len(yrs) - 1 else
                   f" {last}년은 그보다 "
                   f"{(1 - tot[-1] / tot[hi]) * 100:.0f}% 적습니다."),
            ] + own + [
                "쌓아 그린 그림이라 띠의 높이를 다 더하면 그해 총발전량이 "
                "됩니다. 엠버가 적은 발전원을 하나도 빼지 않고 여덟 칸으로 "
                "묶었고, 해마다 합이 총발전량과 같은 것을 확인했습니다.",
                "발전량이지 소비량이 아닙니다. 나라 사이에 주고받은 전력은 "
                "들어 있지 않습니다.",
                "엠버는 각국 통계기관과 전력거래소 자료를 모아 같은 기준으로 "
                "다시 집계합니다. 그래서 그 나라 통계기관이 내는 수치와 "
                "조금씩 다릅니다.",
            ],
            "updated": ymd,
        })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점")
        tt = [sum(s[i] for s in it["series"]) for i in (0, -1)]
        print(f"    총발전량 {tt[0]:,.0f} -> {tt[1]:,.0f} TWh")
        for n, s in zip(it["seriesNames"], it["series"]):
            if max(s) > 0:
                print(f"      {n:14s} {s[0]:>8,.1f} -> {s[-1]:>8,.1f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    for it in out:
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
    print(f"-> data/manual.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

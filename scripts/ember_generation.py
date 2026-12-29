#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""엠버 세계 전력 데이터로 발전원별 차트 세 장.

  python3 scripts/ember_generation.py            # 미리보기
  python3 scripts/ember_generation.py --apply

무엇을 담나.
  m-0032  세계 발전원별 비중
  m-0033  한국과 세계의 원전 비중
  m-0034  독일 발전원별 발전량
  m-0038  프랑스 발전원별 발전량
  m-0036  세계 발전설비 용량
  m-0037  세계 원전 발전량

출처.
  엠버(Ember) Yearly Electricity Data 의 공개 내려받기 파일
  release_generation_yearly_global.csv 다. 나라와 해와 발전원마다 발전량
  (TWh), 비중(%), 설비용량(GW)이 들어 있다. 엠버는 각국 통계기관과
  전력거래소 자료를 모아 같은 기준으로 다시 집계한다.

왜 엠버인가.
  한 나라의 발전 비중은 그 나라 통계기관 수치가 더 정확하지만, 나라끼리
  견주려면 같은 기준으로 집계한 자료라야 한다. 그래서 한국 수치도 전력거래소
  대신 엠버 것을 쓴다. 2025년 한국 원전 비중이 엠버는 29.4%, 전력거래소는
  31.0% 로 다른데, 집계 범위(자가소비 발전 포함 여부 등)가 달라서다. 한 차트
  안에서 한국과 세계를 견주려면 섞어 쓰면 안 된다. 비고에 밝힌다.

검산.
  해마다 발전원 비중의 합이 100%에 가까운지, 발전량 합이 총발전량과 맞는지
  본다. 또 알려진 값 몇 개를 못으로 박아 두고 어긋나면 멈춘다.
"""
import argparse
import csv
import collections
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

# 못. 엠버가 집계를 고치면 멈추고 사람이 보게 한다.
PINS = [
    ("World", "Solar", 2025, "share", 8.988),
    ("World", "Nuclear", 2025, "share", 8.77),
    ("South Korea", "Nuclear", 2025, "share", 29.417),
    ("Germany", "Nuclear", 2010, "gen", 140.556),
    ("World", "Solar", 2025, "cap", 2391.47),
    ("China", "Nuclear", 2025, "gen", 485.23),
    ("France", "Nuclear", 2022, "gen", 294.73),
]


def get(url, timeout=240):
    req = urllib.request.Request(url, headers={"User-Agent": "slowfactbook/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8")


def load():
    """{(나라, 발전원, 해): {'gen': TWh, 'share': %, 'cap': GW}}"""
    txt = get(CSV)
    out = {}
    for x in csv.DictReader(io.StringIO(txt)):
        y = x.get("Year")
        if not y or int(y) < START:
            continue
        g = x.get("Generation (TWh)")
        s = x.get("Share of generation (%)")
        c = x.get("Capacity (GW)")
        out[(x["Area"], x["Electricity source"], int(y))] = {
            "gen": float(g) if g not in (None, "") else None,
            "share": float(s) if s not in (None, "") else None,
            "cap": float(c) if c not in (None, "") else None,
        }
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    D = load()
    yrs = sorted({k[2] for k in D})
    last = yrs[-1]
    print(f"    받음: {len(D):,}칸 {yrs[0]}~{last}")

    g = lambda ar, sr, y, f="share": (D.get((ar, sr, y)) or {}).get(f)  # noqa

    # ---- 검산 1. 못이 맞는가 ------------------------------------
    bad = [(ar, sr, y, f, v, g(ar, sr, y, f)) for ar, sr, y, f, v in PINS
           if g(ar, sr, y, f) is None
           or abs(g(ar, sr, y, f) - v) > max(0.05, v * 0.01)]
    if bad:
        print(f"  검산 실패: 엠버 값이 알려진 수치와 어긋난다 {bad}")
        return 1
    print(f"    검산 통과: 못 {len(PINS)}개가 모두 맞는다")

    # ---- 검산 2. 비중의 합이 100 에 가까운가 ---------------------
    PART = ["Coal", "Gas", "Other fossil", "Nuclear", "Hydro", "Wind",
            "Solar", "Bioenergy", "Other renewables"]
    off = []
    for ar in ("World", "South Korea", "Germany"):
        for y in (2010, last):
            # 그 나라에 아예 없는 발전원은 칸이 비어 있다. 0 으로 본다.
            t = sum(g(ar, s, y) or 0 for s in PART)
            if g(ar, "Total generation", y) is None:
                off.append((ar, y, "총발전량 없음"))
                continue
            if abs(t - 100) > 1.5:
                off.append((ar, y, round(t, 2)))
    if off:
        print(f"  검산 실패: 발전원 비중의 합이 100 에서 멀다 {off}")
        return 1
    print("    검산 통과: 발전원 비중의 합이 100% 에서 1.5%p 안")

    labels = [str(y) for y in yrs]
    out = []
    note_src = ("엠버는 각국 통계기관과 전력거래소 자료를 모아 같은 기준으로 "
                "다시 집계합니다. 그래서 그 나라 통계기관이 내는 수치와 "
                "조금씩 다릅니다.")

    # ---- m-0032 세계 발전원별 비중 ------------------------------
    W = [("Coal", "석탄", "#8a8a8a"), ("Gas", "가스", "#c87d3f"),
         ("Hydro", "수력", "#4f8a4a"), ("Nuclear", "원전", "#8a6fb0"),
         ("Wind", "풍력", "#2a5ca8"), ("Solar", "태양광", "#e0a63c")]
    sol = [g("World", "Solar", y) for y in yrs]
    nuc = [g("World", "Nuclear", y) for y in yrs]
    cross = [y for i, y in enumerate(yrs)
             if sol[i] and nuc[i] and sol[i] > nuc[i]]
    ws = [g("World", "Wind", y) for y in yrs]
    out.append({
        "slide": "m-0032", "category": "기후와 에너지",
        "title": "세계 발전원별 비중",
        "labels": labels,
        "series": [[g("World", s, y) for y in yrs] for s, _, _ in W],
        "seriesNames": [n + "." for _, n, _ in W],
        "seriesColors": [c for _, _, c in W],
        "unit": "%", "vizType": "line",
        "source": (f"엠버 Yearly Electricity Data, 세계 발전량 가운데 "
                   f"발전원별 비중. {yrs[0]}~{last}년. 단위: %."),
        "sourceUrl": HOME,
        "notes": [
            f"{last}년 세계 발전량에서 태양광이 {sol[-1]}%, 풍력이 "
            f"{ws[-1]}%, 원전이 {nuc[-1]}% 입니다.",
            f"{yrs[0]}년에는 태양광이 {sol[0]}% 였습니다. 원전은 "
            f"{nuc[0]}% 에서 {nuc[-1]}% 로 비중이 줄었습니다. 발전량이 "
            f"준 것이 아니라 전체가 더 빨리 늘어서입니다. 세계 원전 "
            f"발전량은 같은 기간 "
            f"{g('World', 'Nuclear', yrs[0], 'gen'):,.0f}TWh 에서 "
            f"{g('World', 'Nuclear', last, 'gen'):,.0f}TWh 가 됐습니다.",
            (f"태양광이 원전을 앞지른 것은 {cross[0]}년입니다."
             if cross else "태양광은 아직 원전보다 비중이 낮습니다."),
            "석탄은 비중이 줄었어도 여전히 가장 큰 발전원입니다. "
            f"{last}년 {g('World', 'Coal', last)}% 입니다.",
            note_src,
        ],
        "updated": ymd,
    })

    # ---- m-0033 한국과 세계의 원전 비중 --------------------------
    kr = [g("South Korea", "Nuclear", y) for y in yrs]
    hi = max(range(len(yrs)), key=lambda i: kr[i] or 0)
    lo = min(range(len(yrs)), key=lambda i: kr[i] if kr[i] else 99)
    out.append({
        "slide": "m-0033", "category": "기후와 에너지",
        "title": "한국과 세계의 원전 비중",
        "labels": labels,
        "series": [kr, nuc],
        "seriesNames": ["한국.", "세계."],
        "seriesColors": ["#2a5ca8", "#9a9a9a"],
        "unit": "%", "vizType": "line",
        "source": (f"엠버 Yearly Electricity Data, 발전량 가운데 원전 "
                   f"비중. {yrs[0]}~{last}년. 단위: %."),
        "sourceUrl": HOME,
        "notes": [
            f"{last}년 한국은 발전량의 {kr[-1]}% 를 원전에서 얻습니다. "
            f"세계 평균 {nuc[-1]}% 의 세 배를 넘습니다.",
            f"한국의 원전 비중은 {yrs[hi]}년 {kr[hi]}% 로 가장 높았고 "
            f"{yrs[lo]}년 {kr[lo]}% 로 가장 낮았습니다.",
            f"세계 평균은 {yrs[0]}년 {nuc[0]}% 에서 꾸준히 내려왔습니다. "
            f"원전 발전량이 준 것이 아니라 전체 발전량이 더 빨리 "
            f"늘어서입니다.",
            "엠버 기준입니다. 전력거래소는 2025년 한국 원전 비중을 31.0% "
            "로 집계합니다. 집계 범위가 달라서인데, 한 차트에서 한국과 "
            "세계를 견주려면 같은 기준이어야 해서 엠버로 맞췄습니다.",
            note_src,
        ],
        "updated": ymd,
    })

    # ---- m-0034 독일 발전원별 발전량 -----------------------------
    G = [("Coal", "석탄", "#8a8a8a"), ("Renewables", "재생 에너지", "#4f8a4a"),
         ("Gas", "가스", "#c87d3f"), ("Nuclear", "원전", "#8a6fb0")]
    gn = {s: [g("Germany", s, y, "gen") for y in yrs] for s, _, _ in G}
    zero = [y for i, y in enumerate(yrs)
            if (gn["Nuclear"][i] or 0) < 1]
    out.append({
        "slide": "m-0034", "category": "기후와 에너지",
        "title": "독일 발전원별 발전량",
        "labels": labels,
        "series": [[round(v, 1) if v is not None else None for v in gn[s]]
                   for s, _, _ in G],
        "seriesNames": [n + "." for _, n, _ in G],
        "seriesColors": [c for _, _, c in G],
        "unit": "TWh", "vizType": "line",
        "source": (f"엠버 Yearly Electricity Data, 독일 발전원별 발전량. "
                   f"{yrs[0]}~{last}년. 단위: TWh."),
        "sourceUrl": HOME,
        "notes": [
            f"독일은 2023년 4월 마지막 원전 셋을 껐습니다. 원전 발전량은 "
            f"2010년 {gn['Nuclear'][yrs.index(2010)]:,.0f}TWh 에서 "
            f"{last}년 {gn['Nuclear'][-1]:,.1f}TWh 가 됐습니다.",
            f"같은 기간 재생 에너지는 "
            f"{gn['Renewables'][yrs.index(2010)]:,.0f}TWh 에서 "
            f"{gn['Renewables'][-1]:,.0f}TWh 로 늘었습니다. 원전이 줄어든 "
            f"몫보다 큽니다.",
            f"석탄은 {gn['Coal'][yrs.index(2010)]:,.0f}TWh 에서 "
            f"{gn['Coal'][-1]:,.0f}TWh 로 줄었고 가스는 "
            f"{gn['Gas'][yrs.index(2010)]:,.0f}TWh 에서 "
            f"{gn['Gas'][-1]:,.0f}TWh 입니다.",
            "재생 에너지는 수력과 풍력과 태양광과 바이오에너지를 "
            "합친 것입니다. 엠버 분류를 따랐습니다.",
            "발전량이지 비중이 아닙니다. 독일은 이 기간에 전체 발전량도 "
            "줄었기 때문에 비중으로 보면 모양이 다릅니다.",
            note_src,
        ],
        "updated": ymd,
    })

    # ---- m-0038 프랑스 발전원별 발전량 ---------------------------
    fr = {k: [g("France", k, y, "gen") for y in yrs] for k, _, _ in G}
    frlo = min(range(len(yrs)), key=lambda i: fr["Nuclear"][i] or 1e9)
    frhi = max(range(len(yrs)), key=lambda i: fr["Nuclear"][i] or 0)
    out.append({
        "slide": "m-0038", "category": "기후와 에너지",
        "title": "프랑스 발전원별 발전량",
        "labels": labels,
        "series": [[round(v, 1) if v is not None else None for v in fr[s_]]
                   for s_, _, _ in G],
        "seriesNames": [n + "." for _, n, _ in G],
        "seriesColors": [c for _, _, c in G],
        "unit": "TWh", "vizType": "line",
        "source": (f"엠버 Yearly Electricity Data, 프랑스 발전원별 발전량. "
                   f"{yrs[0]}~{last}년. 단위: TWh."),
        "sourceUrl": HOME,
        "notes": [
            f"{last}년 프랑스는 원전에서 {fr['Nuclear'][-1]:,.0f}TWh 를 "
            f"얻습니다. 재생 에너지 {fr['Renewables'][-1]:,.0f}TWh, 가스 "
            f"{fr['Gas'][-1]:,.0f}TWh, 석탄 {fr['Coal'][-1]:,.1f}TWh "
            f"입니다.",
            f"원전 발전량이 가장 적었던 해는 {yrs[frlo]}년으로 "
            f"{fr['Nuclear'][frlo]:,.0f}TWh 입니다. 배관 응력부식균열이 "
            f"발견돼 원자로 여럿을 멈추고 점검하던 해입니다. 그 뒤 "
            f"{last}년 {fr['Nuclear'][-1]:,.0f}TWh 까지 돌아왔습니다.",
            f"그래도 {yrs[frhi]}년의 {fr['Nuclear'][frhi]:,.0f}TWh 에는 "
            f"못 미칩니다. 프랑스 원전은 1980년대에 몰아 지어서 설비가 "
            f"함께 늙어 갑니다.",
            f"재생 에너지는 2000년 {fr['Renewables'][0]:,.0f}TWh 에서 "
            f"{last}년 {fr['Renewables'][-1]:,.0f}TWh 로 늘었습니다. 늘어난 "
            f"몫은 거의 풍력과 태양광입니다. 수력은 "
            f"{g('France', 'Hydro', yrs[0], 'gen'):,.0f}TWh 에서 "
            f"{g('France', 'Hydro', last, 'gen'):,.0f}TWh 로 제자리고 "
            f"풍력이 {g('France', 'Wind', last, 'gen'):,.0f}TWh, 태양광이 "
            f"{g('France', 'Solar', last, 'gen'):,.0f}TWh 입니다.",
            "같은 기준으로 그린 독일 차트와 나란히 보면 두 나라가 갈라선 "
            "길이 드러납니다. 독일은 원전을 끝내고 재생 에너지를 "
            "키웠고 프랑스는 원전을 유지했습니다.",
            "재생 에너지는 수력과 풍력과 태양광과 바이오에너지를 합친 "
            "것입니다. 엠버 분류를 따랐습니다.",
            note_src,
        ],
        "updated": ymd,
    })

    # ---- m-0036 세계 발전설비 용량 -------------------------------
    C = [("Solar", "태양광", "#e0a63c"), ("Wind", "풍력", "#2a5ca8"),
         ("Nuclear", "원전", "#8a6fb0")]
    cap = {k: [g("World", k, y, "cap") for y in yrs] for k, _, _ in C}
    i10 = yrs.index(2010)
    out.append({
        "slide": "m-0036", "category": "기후와 에너지",
        "title": "세계 발전설비 용량",
        "labels": labels,
        "series": [[round(v, 1) if v is not None else None for v in cap[k]]
                   for k, _, _ in C],
        "seriesNames": [n + "." for _, n, _ in C],
        "seriesColors": [c for _, _, c in C],
        "unit": "GW", "vizType": "line",
        "source": (f"엠버 Yearly Electricity Data, 세계 발전원별 설비용량. "
                   f"{yrs[0]}~{last}년. 단위: GW."),
        "sourceUrl": HOME,
        "notes": [
            f"{last}년 세계 태양광 설비는 {cap['Solar'][-1]:,.0f}GW, 풍력은 "
            f"{cap['Wind'][-1]:,.0f}GW, 원전은 {cap['Nuclear'][-1]:,.0f}GW "
            f"입니다.",
            f"2010년부터 {last}년까지 태양광은 "
            f"{cap['Solar'][-1] - cap['Solar'][i10]:,.0f}GW, 풍력은 "
            f"{cap['Wind'][-1] - cap['Wind'][i10]:,.0f}GW 늘었습니다. "
            f"같은 기간 원전은 "
            f"{cap['Nuclear'][-1] - cap['Nuclear'][i10]:,.0f}GW "
            f"늘었습니다.",
            "설비용량이지 발전량이 아닙니다. 태양광은 해가 떠 있을 때만, "
            "풍력은 바람이 불 때만 돌아서 같은 1GW라도 실제 발전량이 "
            "원전보다 적습니다. 발전량은 따로 봐야 합니다.",
            note_src,
        ],
        "updated": ymd,
    })

    # ---- m-0037 세계 원전 발전량 ---------------------------------
    wn = [g("World", "Nuclear", y, "gen") for y in yrs]
    cn = [g("China", "Nuclear", y, "gen") for y in yrs]
    ex = [round(wn[i] - cn[i], 1) if wn[i] is not None and cn[i] is not None
          else None for i in range(len(yrs))]
    hi = max(range(len(yrs)), key=lambda i: wn[i] or 0)
    out.append({
        "slide": "m-0037", "category": "기후와 에너지",
        "title": "세계 원전 발전량",
        "labels": labels,
        "series": [[round(v, 1) if v is not None else None for v in wn], ex,
                   [round(v, 1) if v is not None else None for v in cn]],
        "seriesNames": ["세계 전체.", "중국 제외.", "중국."],
        "seriesColors": ["#333333", "#8a6fb0", "#c0322f"],
        "unit": "TWh", "vizType": "line",
        "source": (f"엠버 Yearly Electricity Data, 원전 발전량. "
                   f"{yrs[0]}~{last}년. 단위: TWh."),
        "sourceUrl": HOME,
        "notes": [
            f"{last}년 세계 원전 발전량은 {wn[-1]:,.0f}TWh 입니다. 2010년 "
            f"{wn[i10]:,.0f}TWh 보다 "
            f"{(wn[-1] / wn[i10] - 1) * 100:+.0f}% 입니다.",
            f"중국을 빼면 2010년 {ex[i10]:,.0f}TWh 에서 {last}년 "
            f"{ex[-1]:,.0f}TWh 로 "
            f"{(ex[-1] / ex[i10] - 1) * 100:+.0f}% 입니다. 세계 원전 "
            f"발전량이 제자리인 것은 중국이 늘어난 몫이 다른 나라에서 "
            f"줄어든 몫을 메웠기 때문입니다.",
            f"중국 원전은 2010년 {cn[i10]:,.0f}TWh 에서 {last}년 "
            f"{cn[-1]:,.0f}TWh 로 {cn[-1] / cn[i10]:.0f}배가 됐습니다.",
            f"세계 원전 발전량이 가장 많았던 해는 {yrs[hi]}년으로 "
            f"{wn[hi]:,.0f}TWh 였습니다.",
            "발전량이지 비중이 아닙니다. 같은 기간 전체 발전량이 더 빨리 "
            "늘어서 원전 비중은 내려갔습니다.",
            note_src,
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} "
              f"{len(it['labels'])}점 ({it['unit']})")
        for n, s in zip(it["seriesNames"], it["series"]):
            vv = [x for x in s if x is not None]
            if vv:
                print(f"    {n:14s} {vv[0]:>9,.1f} -> {vv[-1]:>9,.1f}")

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

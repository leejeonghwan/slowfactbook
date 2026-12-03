#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""최저임금 인상률과 소비자물가 상승률, 그리고 실질 인상률.

  python3 scripts/minwage_cpi.py            # 미리보기
  python3 scripts/minwage_cpi.py --apply

  c0079  최저임금 인상률과 소비자 물가 상승률   1993년 이후
  c0861  물가와 최저임금                 2004년 이후
  신규   실질 최저임금 인상률             최저임금에서 물가를 뺀 값

연도는 적용 연도다.
  최저임금은 전해 여름에 정해 이듬해에 적용한다. 2017년 7월에 정한
  16.4%는 2018년 적용분이다. 이 차트는 모두 적용 연도에 적는다.

  고치기 전 c0079 는 1994~2024년 구간이 결정 연도로, 2025~2027년
  구간이 적용 연도로 적혀 있어 한 칸이 어긋나 있었다. 그 바람에
  2025년 적용분 1.7%가 2024년과 2025년에 두 번 들어가 있었다.
  c0861 은 처음부터 적용 연도였고, 그래서 c0861 이 검증 기준이다.

2007년 이전은 적용 기간이 다르다.
  2007년 전에는 9월부터 이듬해 8월까지 적용했다. 이 차트는 그 적용분을
  끝나는 해에 적는다. 2003년 9월부터 2004년 8월까지 적용된 10.3%가
  2004년 자리에 있다. 2005년 9월부터 2006년 12월까지는 16개월이었고
  2007년 1월부터 역년과 맞았다.

물가는 받고 최저임금은 적는다.
  물가는 한국은행 ECOS 소비자물가지수(901Y009) 연간 지수에서 등락률을
  계산한다. 기존 차트의 물가 값 전부와 소수점 한 자리까지 맞는 것을
  검산 1이 확인한다.

  최저임금은 API 가 없어 아래 MIN 에 손으로 적는다. 해마다 7월에
  이듬해 적용분이 정해지면 한 줄 더한다.

올해 물가는 잠정이다.
  12월 소비자물가가 나오기 전까지는 연간 확정치가 없다. 그래서 끝해는
  1월부터 나온 달까지의 평균을 한 해 전 같은 기간과 견준 값을 쓰고
  비고에 잠정이라고 적는다. 연간 확정치가 나오면 저절로 덮인다.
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

STAT, ITEM = "901Y009", "0"
URL = "https://www.minimumwage.go.kr/"
BLUE, RED, GREY = "#2a5ca8", "#c0322f", "#9a9a9a"
S_REAL = "manual-minwage-real"

# 최저임금 인상률, 적용 연도 기준. {연도: %}
#   해마다 7월에 이듬해 적용분이 정해지면 한 줄 더한다.
MIN = {
    "1995": 7.8341, "1996": 8.9744, "1997": 9.8039, "1998": 6.0714,
    "1999": 2.6936, "2000": 4.918, "2001": 16.5625, "2002": 12.6005,
    "2003": 8.3333, "2004": 10.3297, "2005": 13.1474, "2006": 9.1549,
    "2007": 12.2581, "2008": 8.3333, "2009": 6.1008, "2010": 2.75,
    "2011": 5.1095, "2012": 6.0185, "2013": 6.1135, "2014": 7.2016,
    "2015": 7.1017, "2016": 8.0645, "2017": 7.2968, "2018": 16.3833,
    "2019": 10.8898, "2020": 2.8743, "2021": 1.5134, "2022": 5.0459,
    "2023": 5.0218, "2024": 2.4948, "2025": 1.7241, "2026": 2.9,
    "2027": 3.7,
}
# 결정한 정부. 적용 연도 기준이고 비고에 적는다.
GOV = [("2018", "2022", "문재인 정부"), ("2023", "2025", "윤석열 정부"),
       ("2026", "2027", "이재명 정부")]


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


def ecos(key, cyc, s, e, tries=3):
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
         f"1/900/{STAT}/{cyc}/{s}/{e}/{ITEM}")
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if "StatisticSearch" not in d:
                raise RuntimeError(str(d)[:160])
            v = {r["TIME"]: float(r["DATA_VALUE"]) for r in
                 d["StatisticSearch"]["row"]
                 if r.get("DATA_VALUE") not in (None, "", "-")}
            if len(v) < 12:
                raise RuntimeError(f"{len(v)}개뿐이다")
            return v
        except Exception as e2:                      # noqa: BLE001
            last = e2
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{STAT} 를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("ECOS_API_KEY")
    if not key:
        print("ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    nowy = datetime.datetime.now(KST).year

    idx = ecos(key, "A", "1985", str(nowy))
    iy = sorted(idx)
    cpi = {iy[i]: round((idx[iy[i]] / idx[iy[i - 1]] - 1) * 100, 1)
           for i in range(1, len(iy))}

    # 연간이 아직 없는 해는 나온 달까지의 평균으로 잠정치를 낸다.
    mon = ecos(key, "M", f"{nowy - 2}01", f"{nowy}12")
    ms = sorted(mon)
    prov = None
    if ms and int(ms[-1][:4]) == nowy:
        n = int(ms[-1][4:])
        cur = [mon[f"{nowy}{i:02d}"] for i in range(1, n + 1)
               if f"{nowy}{i:02d}" in mon]
        pre = [mon[f"{nowy - 1}{i:02d}"] for i in range(1, n + 1)
               if f"{nowy - 1}{i:02d}" in mon]
        if len(cur) == len(pre) == n and str(nowy) not in cpi:
            prov = (str(nowy), n,
                    round((sum(cur) / n) / (sum(pre) / n) * 100 - 100, 1))
            cpi[prov[0]] = prov[2]
    print(f"    ECOS {STAT} 물가 {min(cpi)}~{max(cpi)}"
          + (f" (끝해 {prov[0]}년은 1~{prov[1]}월 잠정 {prov[2]}%)"
             if prov else ""))

    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}

    # ---- 검산 1. 기존 차트의 물가가 재현되는가 -------------------
    hit, bad = 0, []
    for cid, i in (("c0079", 1), ("c0861", 0)):
        o = old.get(cid)
        if not o:
            print(f"  검산 실패: {cid} 를 찾지 못했다")
            return 1
        for l, v in zip([str(x) for x in o["labels"]], o["series"][i]):
            if v is None or l not in cpi:
                continue
            hit += 1
            if abs(v - cpi[l]) > 0.051:
                bad.append((cid, l, v, cpi[l]))
    if bad or hit < 40:
        print(f"  검산 실패: 기존 물가와 어긋난다 (대조 {hit}, "
              f"어긋남 {len(bad)}) {bad[:5]}")
        return 1
    print(f"    검산 통과: 기존 물가 {hit}칸이 ECOS 계산과 일치")

    # ---- 검산 2. 최저임금이 c0861 과 맞는가 ----------------------
    o = old["c0861"]
    ref = {str(l): v for l, v in zip(o["labels"], o["series"][1])}
    bad = [(y, ref[y], MIN[y]) for y in ref
           if ref[y] is not None and y in MIN
           and abs(ref[y] - MIN[y]) > 0.051]
    if bad or len(ref) < 20:
        print(f"  검산 실패: MIN 이 c0861 과 다르다 {bad[:6]}")
        return 1
    print(f"    검산 통과: MIN 이 c0861 의 {len(ref)}해와 일치")

    # ---- 검산 3. 한 값이 두 해에 들어가 있지 않은가 ---------------
    dup = [y for y in MIN
           if str(int(y) - 1) in MIN and abs(MIN[y] - MIN[str(int(y) - 1)]) < 1e-9]
    if dup:
        print(f"  검산 실패: 같은 값이 잇따른 두 해에 있다 {dup}. "
              f"정렬이 다시 꼬였는지 보라")
        return 1
    print("    검산 통과: 잇따른 두 해에 같은 값이 없다")

    # ---- 검산 4. 끝해가 이미 정해진 해인가 ------------------------
    last = max(MIN)
    if int(last) <= nowy:
        print(f"  검산 실패: MIN 의 끝해가 {last}로 올해({nowy}) 이전이다. "
              f"이듬해 적용분을 더해야 한다")
        return 1
    print(f"    검산 통과: MIN 끝해 {last} ({MIN[last]}%)")

    govnote = ("결정한 정부로 나누면 "
               + ", ".join(f"{s}~{e}년 적용분이 {n}" for s, e, n in GOV)
               + "입니다. 최저임금은 전해 여름에 정해 이듬해에 "
                 "적용합니다.")
    yearnote = ("연도는 적용 연도입니다. 2017년 7월에 정한 16.4%는 "
                "2018년 적용분이라 2018년 자리에 있습니다. 결정 연도로 "
                "적은 자료와 섞으면 한 칸이 어긋납니다.")
    oldnote = ("2007년 전에는 9월부터 이듬해 8월까지 적용했고, 이 차트는 "
               "그 적용분을 끝나는 해에 적었습니다. 2003년 9월부터 "
               "2004년 8월까지 적용된 10.3%가 2004년 자리에 있습니다. "
               "2005년 9월부터 2006년 12월까지는 16개월이었고 2007년 "
               "1월부터 역년과 맞았습니다.")
    provnote = ((f"{prov[0]}년 물가는 1월부터 {prov[1]}월까지의 평균을 "
                 f"한 해 전 같은 기간과 견준 잠정치입니다. 연간 확정치는 "
                 f"12월 소비자물가가 나온 뒤에 들어갑니다.")
                if prov else "")
    src = ("최저임금위원회 연도별 최저임금 결정현황과 한국은행 "
           "소비자물가지수. 최저임금은 적용 연도 기준. 단위: %.")

    def build(cid, y0):
        ys = [str(y) for y in range(int(y0), int(last) + 1)]
        return ys, [MIN.get(y) for y in ys], [cpi.get(y) for y in ys]

    y79, m79, c79 = build("c0079", "1993")
    y86, m86, c86 = build("c0861", "2004")

    it79 = {
        "id": "c0079", "title": "최저임금 인상률과 소비자 물가 상승률",
        "labels": y79, "series": [m79, c79],
        "seriesNames": ["최저임금 인상률.", "소비자 물가 상승률."],
        "seriesColors": [BLUE, GREY],
        "unit": "%", "vizType": "column",
        "source": src, "sourceUrl": URL,
        "notes": [n for n in [
            f"{last}년 적용분은 {MIN[last]}%입니다.",
            yearnote, oldnote, govnote, provnote,
            "1994년 이전은 비워 뒀습니다. 적용 연도로 맞출 수 있는 "
            "자료를 아직 확인하지 못했습니다.",
            "물가는 소비자물가지수 총지수의 전년 대비 등락률입니다.",
        ] if n],
        "revised": ymd,
    }
    it86 = {
        "id": "c0861", "title": "물가와 최저임금",
        "labels": y86, "series": [c86, m86],
        "seriesNames": ["소비자 물가 상승률.", "최저임금 인상률."],
        "seriesColors": [GREY, BLUE],
        "unit": "%", "vizType": "column",
        "source": src, "sourceUrl": URL,
        "notes": [n for n in [
            f"{last}년 적용분은 {MIN[last]}%입니다.",
            yearnote, govnote, provnote,
            "2004년부터 담았습니다. 더 긴 구간은 최저임금 인상률과 "
            "소비자 물가 상승률 차트에 있습니다.",
            "물가는 소비자물가지수 총지수의 전년 대비 등락률입니다.",
        ] if n],
        "revised": ymd,
    }

    # ---- 실질 인상률 ---------------------------------------------
    yr = [y for y in y86 if MIN.get(y) is not None and cpi.get(y) is not None]
    real = [round(MIN[y] - cpi[y], 1) for y in yr]
    neg = [y for y, v in zip(yr, real) if v < 0]
    it_real = {
        "slide": S_REAL, "category": "노동",
        "title": "실질 최저임금 인상률",
        "labels": yr, "series": [real],
        "seriesNames": ["최저임금 인상률 빼기 물가 상승률"],
        "signColors": {"plus": BLUE, "minus": RED},
        "unit": "%포인트", "vizType": "column",
        "source": src + " 최저임금 인상률에서 소비자물가 상승률을 뺀 값.",
        "sourceUrl": URL,
        "notes": [n for n in [
            f"{yr[-1]}년은 {real[-1]:+.1f}%포인트입니다. 최저임금이 "
            f"{MIN[yr[-1]]}% 오르는 동안 물가가 {cpi[yr[-1]]}% "
            f"올랐습니다.",
            ("물가보다 덜 오른 해는 "
             + ", ".join(f"{y}년" for y in neg)
             + f"으로 {len(neg)}해입니다. 그해에는 최저임금으로 살 수 "
               f"있는 것이 줄었습니다."
             if neg else "모든 해에 물가보다 많이 올랐습니다."),
            govnote, yearnote, provnote,
            "물가를 뺀 값일 뿐 실제 구매력 변화와 같지 않습니다. "
            "최저임금을 받는 가구가 쓰는 품목의 물가는 총지수와 "
            "다를 수 있습니다.",
            "인상률의 뺄셈입니다. 최저임금 수준 자체가 높아졌는지는 "
            "금액을 따로 봐야 합니다.",
        ] if n],
        "updated": ymd,
    }

    for it in (it79, it86, it_real):
        nm = it.get("id") or it["slide"]
        print(f"\n  {nm} {it['title']} {len(it['labels'])}점 "
              f"{it['labels'][0]}~{it['labels'][-1]}")
        for s, n2 in zip(it["series"], it["seriesNames"]):
            tail = [f"{y} {v}" for y, v in zip(it["labels"], s)][-6:]
            print(f"    {n2}: " + ", ".join(tail))

    if not a.apply:
        print("\n  (--apply 를 붙이면 overrides.json 과 manual.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    for it in (it79, it86):
        ov.setdefault(it["id"], {}).update(it)
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx2 = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    prev = idx2.get(S_REAL)
    if prev:
        keep = {k: prev[k] for k in ("id",) if k in prev}
        prev.clear()
        prev.update(it_real)
        prev.update(keep)
    else:
        doc["items"].append(it_real)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> overrides.json 과 manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

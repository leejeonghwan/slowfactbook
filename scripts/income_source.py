#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가구 소득의 항목별 구성과 증감률(m-0090, m-0091).

  KOSIS_API_KEY=... python3 scripts/income_source.py          # 미리보기
  KOSIS_API_KEY=... python3 scripts/income_source.py --apply

무엇을 담나.
  m-0090 가구 월평균 소득을 근로, 사업, 재산, 이전, 비경상 다섯 칸으로
         쪼개 쌓는다. 전체가 얼마나 늘었는지와 그 안에서 무엇이 늘고
         줄었는지를 한 화면에서 본다.
  m-0091 다섯 칸 가운데 경상소득 네 칸의 전년 같은 분기 대비 증감률.
         전체 소득이 늘어도 항목마다 방향이 다른 것이 드러난다.

출처.
  국가데이터처 가계동향조사, KOSIS 101/DT_1L9U103. 전국 1인 이상 가구,
  전체 평균, 명목 소득이다. 2019년 1분기부터다.

2019년에서 끊는 까닭.
  2019년에 조사 방식이 바뀌어 그 앞뒤를 한 선으로 이으면 안 된다.
  household_income.py 가 같은 이유로 두 구간을 다른 계열로 둔다. 여기는
  구성비를 보는 그림이라 아예 새 조사 구간만 쓴다.

검산.
  다섯 칸의 합이 표가 적은 '소득'과 1원도 다르지 않아야 한다. 경상소득
  네 칸의 합이 '경상소득'과 같아야 한다. 분기마다 둘 다 본다. 항목
  코드가 바뀌면 이 검산이 먼저 걸린다.
"""
import argparse
import datetime
import json
import os
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

ORG, TBL = "101", "DT_1L9U103"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
# (칸 이름, 가계수지항목 코드, 색). 아래부터 쌓인다.
BANDS = [
    ("근로소득", "B4", "#2a5ca8"),
    ("사업소득", "B5", "#c87d3f"),
    ("재산소득", "B6", "#7a9a4a"),
    ("이전소득", "B7", "#e0a63c"),
    ("비경상소득", "B8", "#9a9a9a"),
]
FLOW = [b for b in BANDS if b[0] != "비경상소득"]     # 경상소득 네 칸


def pull(key):
    codes = ["A", "B2"] + [c for _, c, _ in BANDS]
    q = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": TBL,
         "itmId": "T110+", "objL1": "Q0+",
         "objL2": "+".join(codes) + "+",
         "format": "json", "jsonVD": "Y", "prdSe": "Q",
         "startPrdDe": "2019", "endPrdDe": "20994"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=200).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS {TBL}: {str(d)[:200]}")
    out = {}
    for r in d:
        if r.get("DT") in ("", None):
            continue
        out.setdefault(r["C2_NM"].strip(), {})[r["PRD_DE"]] = float(r["DT"])
    return out


def label(p):
    return f"{p[:4]}-Q{int(p[4:])}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    t = pull(key)
    need = ["소득", "경상소득"] + [n for n, _, _ in BANDS]
    miss = [n for n in need if n not in t]
    if miss:
        print(f"  표에서 찾지 못한 항목 {miss} (받은 것 {sorted(t)[:10]})")
        return 1
    ps = sorted(set.intersection(*[set(t[n]) for n in need]))
    print(f"    가계동향조사: {label(ps[0])}~{label(ps[-1])} {len(ps)}분기")

    # ---- 검산 1. 다섯 칸의 합이 '소득'과 같은가 -------------------
    off = [(label(p), round(sum(t[n][p] for n, _, _ in BANDS)), round(t["소득"][p]))
           for p in ps if abs(sum(t[n][p] for n, _, _ in BANDS) - t["소득"][p]) > 1]
    if off:
        print(f"  검산 실패: 다섯 칸의 합이 소득과 다른 분기 {off[:3]}")
        return 1
    print(f"    검산 통과: {len(ps)}분기 모두 다섯 칸의 합이 '소득'과 "
          f"1원도 다르지 않다")

    # ---- 검산 2. 네 칸의 합이 '경상소득'과 같은가 -----------------
    off = [(label(p), round(sum(t[n][p] for n, _, _ in FLOW)),
            round(t["경상소득"][p]))
           for p in ps
           if abs(sum(t[n][p] for n, _, _ in FLOW) - t["경상소득"][p]) > 1]
    if off:
        print(f"  검산 실패: 네 칸의 합이 경상소득과 다른 분기 {off[:3]}")
        return 1
    print(f"    검산 통과: {len(ps)}분기 모두 근로와 사업과 재산과 이전의 "
          f"합이 '경상소득'과 같다")

    out = []
    last = ps[-1]
    man = lambda v: round(v / 10000, 1)       # 원 -> 만 원   # noqa

    # ---- m-0090 항목별 구성 --------------------------------------
    ser = [[man(t[n][p]) for p in ps] for n, _, _ in BANDS]
    names = [n for n, _, _ in BANDS]
    idx = {n: i for i, n in enumerate(names)}
    tot = [man(t["소득"][p]) for p in ps]
    out.append({
        "slide": "m-0090", "category": "젠더와 격차",
        "title": "가구 소득의 항목별 구성",
        "labels": [label(p) for p in ps], "series": ser,
        "seriesNames": [n + "." for n in names],
        "seriesColors": [c for _, _, c in BANDS],
        "unit": "만 원", "vizType": "area", "yMin": 0,
        "source": (f"국가데이터처 가계동향조사, 전국 1인 이상 가구 전체 "
                   f"평균의 월평균 명목 소득. {label(ps[0])}~{label(last)}. "
                   f"단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"{label(last)} 가구당 월평균 소득은 {tot[-1]:,.1f}만 원입니다. "
            + ", ".join(f"{n} {ser[idx[n]][-1]:,.1f}만 원" for n in names[:4])
            + f", 비경상소득 {ser[idx['비경상소득']][-1]:,.1f}만 원입니다.",
            f"근로소득이 전체의 {ser[idx['근로소득']][-1] / tot[-1] * 100:.0f}%"
            f"입니다. {label(ps[0])}에는 "
            f"{ser[idx['근로소득']][0] / tot[0] * 100:.0f}% 였습니다.",
            f"{label(ps[0])}부터 {label(last)}까지 전체 소득은 "
            f"{tot[0]:,.1f}만 원에서 {tot[-1]:,.1f}만 원으로 "
            f"{(tot[-1] / tot[0] - 1) * 100:.0f}% 늘었습니다. 같은 기간 "
            f"사업소득은 {ser[idx['사업소득']][0]:,.1f}만 원에서 "
            f"{ser[idx['사업소득']][-1]:,.1f}만 원입니다.",
            "쌓아 그린 그림이라 띠의 높이를 다 더하면 그 분기의 월평균 "
            "소득이 됩니다. 다섯 칸의 합이 표가 적은 '소득'과 1원도 다르지 "
            "않은 것을 분기마다 확인했습니다.",
            "물가를 빼지 않은 명목 금액입니다. 실질 소득은 따로 그린 "
            "차트를 봅니다.",
            "2019년에 조사 방식이 바뀌어 그 앞 구간과 한 선으로 이으면 "
            "안 됩니다. 그래서 새 조사가 시작된 2019년 1분기부터만 "
            "그렸습니다.",
            "분기마다 들쭉날쭉한 것은 상여금과 명절의 자리 때문입니다. "
            "추석이 9월이냐 10월이냐에 따라 3분기 근로소득이 달라집니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0091 전년 동기 대비 증감률 ----------------------------
    yoy_p = [p for p in ps if str(int(p[:4]) - 1) + p[4:] in set(ps)]
    rate = []
    for n, _, _ in FLOW:
        rate.append([round((t[n][p] / t[n][str(int(p[:4]) - 1) + p[4:]] - 1) * 100, 1)
                     for p in yoy_p])
    fn = [n for n, _, _ in FLOW]
    fi = {n: i for i, n in enumerate(fn)}
    inc = [n for n in fn if rate[fi[n]][-1] > 0]
    dec = [n for n in fn if rate[fi[n]][-1] < 0]
    out.append({
        "slide": "m-0091", "category": "젠더와 격차",
        "title": "소득 항목별 전년 동기 대비 증감률",
        "labels": [label(p) for p in yoy_p], "series": rate,
        "seriesNames": [n + "." for n in fn],
        "seriesColors": [col for _, _, col in FLOW],
        "unit": "%", "vizType": "line",
        "source": (f"국가데이터처 가계동향조사, 전국 1인 이상 가구 전체 "
                   f"평균의 월평균 명목 소득. 전년 같은 분기와 견준 "
                   f"증감률. {label(yoy_p[0])}~{label(last)}. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{label(last)}에는 "
            + (", ".join(f"{n} {rate[fi[n]][-1]:+.1f}%" for n in fn))
            + "입니다."
            + (f" {'와 '.join(inc)}만 늘고 나머지는 줄었습니다."
               if len(inc) == 1 else ""),
            f"전체 소득은 같은 분기에 "
            f"{(t['소득'][last] / t['소득'][str(int(last[:4]) - 1) + last[4:]] - 1) * 100:+.1f}% "
            f"입니다. 전체가 늘어도 항목마다 방향이 다릅니다.",
            "0선 위가 늘어난 것이고 아래가 줄어든 것입니다. 네 계열이라 "
            "막대 대신 선으로 그렸습니다.",
            "명목 금액끼리 견준 값이라 물가 상승분이 빠져 있지 않습니다. "
            "물가가 오른 만큼은 늘어도 늘어난 것이 아닙니다.",
            "2020년과 2021년의 큰 움직임에는 코로나 시기의 재난지원금이 "
            "들어 있습니다. 이전소득 쪽에서 특히 큽니다.",
            "분기마다 들쭉날쭉한 것은 상여금과 명절의 자리 때문입니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점 "
              f"({it['labels'][0]}~{it['labels'][-1]})")
        for n, s in zip(it["seriesNames"], it["series"]):
            print(f"    {n:12s} {s[0]:>8,.1f} -> {s[-1]:>8,.1f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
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
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

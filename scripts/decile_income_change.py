#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""소득 10분위별 분기 소득, 그리고 가처분소득과 공적이전소득 증감률.

  python3 scripts/decile_income_change.py            # 미리보기
  python3 scripts/decile_income_change.py --apply

표는 DT_1L9U104 소득10분위별 가구당 가계수지(전국, 1인이상, 명목).
  itmId  T110 전체가구
  objL1  D01 1분위 … D10 10분위, D00 전체 평균
  objL2  A 소득, Y1 처분가능소득, B2 경상소득, B7 이전소득,
         B701 공적이전소득

무엇을 그리는가.
  가장 최근 분기를 한 해 전 같은 분기와 견준 증감률이다. 분기 소득은
  계절을 많이 타므로 전 분기와 견주면 안 되고 같은 분기끼리 견뎌야
  한다.

왜 두 장인가.
  가처분소득만 보면 왜 그렇게 됐는지 알 수 없다. 공적이전소득을 함께
  두면 정부가 준 돈이 얼마나 줄었는지가 보인다. 2026년 3분기가 그
  경우다. 한 해 전 3분기에는 전 국민 소비쿠폰이 들어갔고 올해는
  하위 70%만 받는 지원금이었다. 그래서 공적이전 감소율이 상위
  분위에서 훨씬 크다.

명목이다.
  이 표의 실질 판(DT_1L9U122)은 5분위까지만 있다. 10분위를 보려면
  명목을 쓸 수밖에 없다. 물가 상승분이 빠지지 않았으므로 실질 기준
  증감률은 이보다 2%포인트쯤 더 나쁘다.
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

ORG, TBL = "101", "DT_1L9U104"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
D = [f"D{i:02d}" for i in range(1, 11)] + ["D00"]
NAME = [f"{i}분위" for i in range(1, 11)] + ["전체 평균"]
KEY = [f"{i}분위" for i in range(1, 11)] + ["전체  평균"]   # 표의 이름
UP, DN = "#2a5ca8", "#c0322f"

S_DSP, S_PUB = "manual-decile-dsp-chg", "manual-decile-pub-chg"
S_LVL = "manual-decile-income-q"
# 1분위 파랑에서 10분위 주황으로. 5분위 차트(c2438)의 색을 열로 늘렸다.
SHADE10 = ["#2a5ca8", "#416fb4", "#5b8bc9", "#7ba3d2", "#9b9b9b",
           "#b5a98a", "#d0b178", "#e0a765", "#e8945a", "#e8820c"]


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


def kosis(key, tries=3):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": TBL, "itmId": "T110+",
         "objL1": "+".join(D) + "+", "objL2": "A+Y1+B2+B7+B701+",
         "prdSe": "Q", "startPrdDe": "201901", "endPrdDe": "209904"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=120))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')} "
                                   f"{d.get('errMsg')}")
            out = {}
            for x in d:
                v = x.get("DT")
                if v in (None, "", "-"):
                    continue
                out.setdefault(x["C2_NM"].strip(), {}).setdefault(
                    x["C1_NM"], {})[x["PRD_DE"]] = float(v)
            if len(out) < 4:
                raise RuntimeError(f"항목이 {len(out)}개뿐이다")
            return out
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"{TBL} 를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    tab = kosis(key)
    DSP, PUB, INC, LVL = ("처분가능소득", "공적이전소득", "경상소득",
                          "소득")
    for nm in (DSP, PUB, INC, LVL):
        if nm not in tab:
            print(f"  검산 실패: '{nm}' 이 없다 {list(tab)}")
            return 1

    # ---- 검산 1. 열한 칸이 모두 있는가 ---------------------------
    miss = [k for k in KEY if k not in tab[DSP]]
    if miss:
        print(f"  검산 실패: 빠진 분위가 있다 {miss} "
              f"(표에는 {list(tab[DSP])})")
        return 1
    print(f"    검산 통과: 분위 {len(KEY)}칸이 모두 있다")

    qs = sorted(set.intersection(*[set(tab[nm][k]) for nm in (DSP, PUB)
                                   for k in KEY]))
    now = qs[-1]
    y, qn = int(now[:4]), now[4:]
    ago = f"{y - 1}{qn}"
    if ago not in qs:
        print(f"  검산 실패: 한 해 전 같은 분기({ago})가 없다")
        return 1
    print(f"    {TBL} 끝 분기 {now}, 견주는 분기 {ago}")

    def chg(item):
        return [round((tab[item][k][now] / tab[item][k][ago] - 1) * 100, 1)
                for k in KEY]

    c_dsp, c_pub, c_inc = chg(DSP), chg(PUB), chg(INC)

    # ---- 검산 2. 전체 평균이 분위들 사이에 있는가 ----------------
    tot = c_dsp[-1]
    if not min(c_dsp[:10]) - 0.5 <= tot <= max(c_dsp[:10]) + 0.5:
        print(f"  검산 실패: 전체 평균 {tot}이 분위 범위 "
              f"[{min(c_dsp[:10])}, {max(c_dsp[:10])}] 밖이다")
        return 1
    print(f"    검산 통과: 전체 평균 {tot}%가 분위 범위 안")

    # ---- 검산 3. 값이 상식 범위인가 ------------------------------
    out = [(n, v) for n, v in zip(NAME, c_dsp + c_pub) if abs(v) > 60]
    if out:
        print(f"  검산 실패: 터무니없는 증감률 {out}")
        return 1
    print("    검산 통과: 모든 증감률이 ±60% 안")

    # ---- 검산 4. 분기 소득이 비어 있지 않은가 --------------------
    tiny = [k for k in KEY if tab[DSP][k][now] < 10000]
    if tiny:
        print(f"  검산 실패: 소득이 비정상으로 작다 {tiny}")
        return 1
    print(f"    검산 통과: {now} 1분위 월 "
          f"{tab[DSP][KEY[0]][now] / 10000:,.1f}만 원, 10분위 "
          f"{tab[DSP][KEY[9]][now] / 10000:,.1f}만 원")

    lab = f"{now[:4]}년 {int(now[4:])}분기"
    lab0 = f"{int(now[:4]) - 1}년 {int(now[4:])}분기"
    plus = [NAME[i] for i in range(10) if c_dsp[i] > 0]
    worst = NAME[c_dsp[:10].index(min(c_dsp[:10]))]
    common = [
        f"{lab}를 {lab0}와 견준 값입니다. 분기 소득은 계절을 많이 타서 "
        f"전 분기와 견주면 안 되고 같은 분기끼리 견줘야 합니다.",
        "명목입니다. 물가를 빼지 않았습니다. 이 표의 실질 판은 "
        "5분위까지만 있어서 10분위를 보려면 명목을 쓸 수밖에 없습니다. "
        "실질 기준은 이보다 2%포인트쯤 더 나쁩니다.",
        "전국 1인 이상 가구입니다. 가구당 월평균이고 가구원 수를 "
        "맞추지 않은 값이라 균등화 소득과 다릅니다.",
    ]

    # ---- 분기 소득 수준 한 장 ------------------------------------
    qlabs = [f"{q[:4]}-Q{int(q[4:])}" for q in qs]
    lvl = [[round(tab[LVL][k][q] / 10000, 1) for q in qs] for k in KEY[:10]]
    it_lvl = {
        "slide": S_LVL, "category": "젠더와 격차",
        "title": "소득 10분위별 가구 월평균 소득",
        "labels": qlabs,
        "series": lvl,
        "seriesNames": NAME[:10],
        "seriesColors": SHADE10,
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 가계동향조사 소득10분위별 가구당 "
                   f"가계수지(KOSIS {ORG}/{TBL}). 전국 1인 이상 가구의 "
                   f"월평균 명목 소득, {qlabs[0]}~{qlabs[-1]}. "
                   f"단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"{lab} 1분위는 월 {lvl[0][-1]:,}만 원이고 10분위는 "
            f"{lvl[9][-1]:,}만 원입니다. {lvl[9][-1] / lvl[0][-1]:.1f}"
            f"배입니다.",
            f"{qlabs[0]}에는 {lvl[0][0]:,}만 원과 {lvl[9][0]:,}만 "
            f"원으로 {lvl[9][0] / lvl[0][0]:.1f}배였습니다.",
            "분기마다 톱니처럼 오르내립니다. 상여금이 들어오는 분기와 "
            "그렇지 않은 분기가 다르기 때문입니다. 추세를 보려면 같은 "
            "분기끼리 견줘야 합니다.",
            "명목입니다. 물가를 빼지 않았습니다. 이 표의 실질 판은 "
            "5분위까지만 있습니다.",
            "소득 5분위별 차트와 숫자를 섞으면 안 됩니다. 다섯으로 "
            "나눈 1분위와 열로 나눈 1분위는 다른 집단입니다.",
            "경상소득에 비경상소득을 더한 소득 전체입니다. 가구당 "
            "월평균이고 가구원 수를 맞추지 않았습니다.",
        ],
        "updated": ymd,
    }

    it_dsp = {
        "slide": S_DSP, "category": "젠더와 격차",
        "title": "소득 10분위별 가처분소득 증감률",
        "labels": NAME, "series": [c_dsp],
        "seriesNames": [f"{lab0} 대비"],
        "signColors": {"plus": UP, "minus": DN},
        "unit": "%", "vizType": "column",
        "source": (f"국가데이터처 가계동향조사 소득10분위별 가구당 "
                   f"가계수지(KOSIS {ORG}/{TBL}, 명목). 가구당 월평균 "
                   f"처분가능소득, {lab}와 {lab0} 비교. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            (f"{lab}에 늘어난 분위는 " + ", ".join(plus) + "뿐입니다."
             if plus else f"{lab}에는 모든 분위가 줄었습니다."),
            f"가장 많이 줄어든 곳은 {worst} {min(c_dsp[:10])}%이고 "
            f"전체 평균은 {tot}%입니다.",
            f"같은 기간 경상소득은 1분위 {c_inc[0]}%, 10분위 "
            f"{c_inc[9]}%, 전체 {c_inc[-1]}%였습니다. 경상소득보다 "
            f"가처분소득이 더 나쁜 분위는 비소비지출이 늘어난 곳입니다.",
            "가처분소득은 경상소득에서 세금과 사회보험료 같은 "
            "비소비지출을 뺀 돈입니다.",
            "왜 이렇게 됐는지는 공적이전소득 차트를 함께 봐야 "
            "합니다.",
        ] + common,
        "updated": ymd,
    }

    it_pub = {
        "slide": S_PUB, "category": "젠더와 격차",
        "title": "소득 10분위별 공적이전소득 증감률",
        "labels": NAME, "series": [c_pub],
        "seriesNames": [f"{lab0} 대비"],
        "signColors": {"plus": UP, "minus": DN},
        "unit": "%", "vizType": "column",
        "source": (f"국가데이터처 가계동향조사 소득10분위별 가구당 "
                   f"가계수지(KOSIS {ORG}/{TBL}, 명목). 가구당 월평균 "
                   f"공적이전소득, {lab}와 {lab0} 비교. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{lab} 전체 평균이 {c_pub[-1]}%입니다. 1분위는 "
            f"{c_pub[0]}%이고 10분위는 {c_pub[9]}%입니다.",
            "상위 분위의 감소율이 더 큽니다. 한 해 전에는 전 국민이 "
            "받은 소비쿠폰이 들어 있었고 올해 지원금은 하위 70%만 "
            "받았기 때문입니다. 작년에 받고 올해 못 받은 쪽이 상위 "
            "분위입니다.",
            f"감소율은 작아도 타격은 아래쪽이 큽니다. {lab} 1분위의 "
            f"월평균 경상소득 "
            f"{tab[INC][KEY[0]][now] / 10000:,.1f}만 원 가운데 "
            f"공적이전이 {tab[PUB][KEY[0]][now] / 10000:,.1f}만 원"
            f"입니다. 10분위는 "
            f"{tab[INC][KEY[9]][now] / 10000:,.1f}만 원 가운데 "
            f"{tab[PUB][KEY[9]][now] / 10000:,.1f}만 원입니다.",
            "공적이전소득은 정부가 가계에 준 돈입니다. 연금과 각종 "
            "수당, 일회성 지원금이 모두 들어갑니다. 지원금만 따로 "
            "떼어낸 값이 아닙니다.",
        ] + common,
        "updated": ymd,
    }

    print(f"\n  {it_lvl['slide']} {it_lvl['title']} "
          f"{len(qlabs)}점 {qlabs[0]}~{qlabs[-1]}")
    print(f"    1분위 {lvl[0][-1]:,} / 10분위 {lvl[9][-1]:,}")
    for it in (it_dsp, it_pub):
        print(f"\n  {it['slide']} {it['title']}")
        print("    " + ", ".join(f"{n} {v}" for n, v in
                                 zip(NAME, it["series"][0])))

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    sys.path.insert(0, HERE)
    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in (it_lvl, it_dsp, it_pub):
        prev = idx.get(it["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear()
            prev.update(it)
            prev.update(keep)
        else:
            doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

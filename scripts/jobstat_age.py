#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""연령대별 일자리 증감(일자리행정통계, 연간).

  KOSIS_API_KEY=... python3 scripts/jobstat_age.py            # 미리보기
  KOSIS_API_KEY=... python3 scripts/jobstat_age.py --apply

국가데이터처 일자리행정통계, KOSIS 표 DT_1EP_3007(연령대별 일자리).
원표는 다섯 살 단위 열두 칸이다. 차트는 열 살 단위로 묶는다.

분기마다 나오는 임금근로 일자리동향(jobs_quarterly.py)과는 다른 조사다.
이쪽은 해마다 한 번 나오고 자영업자까지 넣어 센다.

더한 값이 표의 총계와 맞는지, 보도자료에 적힌 값과 맞는지를 모두 본다.
어긋나면 아무것도 쓰지 않고 멈춘다.
"""
import argparse, datetime, json, os, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

TBL = "DT_1EP_3007"
URL = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1EP_3007"
TITLE = "연령대별 일자리 증감"
# 열 살 단위로 묶는 규칙. 원표의 다섯 살 칸 코드를 적어 둔다.
BANDS = [("19세 이하", ["10"]), ("20대", ["20", "30"]), ("30대", ["40", "50"]),
         ("40대", ["60", "70"]), ("50대", ["80", "90"]),
         ("60대", ["100", "110"]), ("70세 이상", ["120"])]
# 2025년 보도자료(2026-12-11 공표)에 적힌 값. 양식이 바뀌면 걸리라고 둔다.
PUB_LEVEL = {"30대": 541, "40대": 595, "50대": 645, "60대": 423}
PUB_DIFF = {"20대": -13, "40대": -8, "60대": 14, "70세 이상": 19}
PUB_TOTAL, PUB_TOTAL_DIFF = 2695, 24


def pull(key):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": "101", "tblId": TBL, "prdSe": "Y",
         "startPrdDe": "2010", "endPrdDe": "2099",
         "itmId": "T00+", "objL1": "ALL", "objL2": "00+"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=150).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit("KOSIS: " + str(d)[:140])
    out = {}
    for x in d:
        if x.get("DT") in (None, ""):
            continue
        out.setdefault(x["C1"], {})[x["PRD_DE"]] = float(x["DT"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")

    raw = pull(key)
    yrs = sorted(raw["00"])
    if len(yrs) < 5:
        raise SystemExit(f"받은 해가 {len(yrs)}개뿐입니다 — 쓰지 않습니다.")
    last, prev = yrs[-1], yrs[-2]
    print(f"KOSIS {TBL} 연령대별 일자리 — {yrs[0]} ~ {last} ({len(yrs)}해)")

    def band(nm_codes, y):
        return sum(raw[c][y] for c in nm_codes)

    # 검산 1. 열 살 단위로 더한 값이 표의 총계와 맞아야 한다.
    for y in yrs:
        s = sum(band(cs, y) for _, cs in BANDS)
        if abs(s - raw["00"][y]) > 0.3:
            raise SystemExit(f"{y}년 구간 합 {s:.1f} 이 총계 {raw['00'][y]:.1f} 과 어긋납니다.")
    print(f"  구간 합과 총계 대조 — {len(yrs)}해 모두 일치")

    lv = {nm: band(cs, last) for nm, cs in BANDS}
    df = {nm: band(cs, last) - band(cs, prev) for nm, cs in BANDS}

    # 검산 2. 보도자료에 적힌 값과 맞아야 한다(만 개 단위 반올림).
    bad = []
    for nm, v in PUB_LEVEL.items():
        if abs(lv[nm] - v) > 0.6:
            bad.append((nm, "수준", round(lv[nm], 1), v))
    for nm, v in PUB_DIFF.items():
        if abs(df[nm] - v) > 0.6:
            bad.append((nm, "증감", round(df[nm], 1), v))
    if abs(raw["00"][last] - PUB_TOTAL) > 1 or \
       abs(raw["00"][last] - raw["00"][prev] - PUB_TOTAL_DIFF) > 1:
        bad.append(("총계", "수준/증감", round(raw["00"][last], 1), PUB_TOTAL))
    if bad:
        print("  보도자료 값과 어긋납니다 — 아무것도 쓰지 않습니다.")
        for b in bad:
            print("   ", b)
        return 1
    print(f"  {last}년 보도자료 공표값 대조 — 일치 "
          f"({len(PUB_LEVEL)}개 수준, {len(PUB_DIFF)}개 증감, 총계)")

    names = [nm for nm, _ in BANDS]
    print(f"\n  {last}년 일자리 {raw['00'][last]:,.1f}만 개 "
          f"(전년대비 {raw['00'][last]-raw['00'][prev]:+.1f}만)")
    for nm in names:
        print(f"    {nm:8} {lv[nm]:7.1f}만  {df[nm]:+6.1f}만")

    mnp = os.path.join(DATA, "manual.json")
    mn = json.load(open(mnp, encoding="utf-8"))
    items = mn["items"]
    exist = next((it for it in items if it.get("title") == TITLE), None)

    item = {
        "title": TITLE,
        "category": "노동",
        "vizType": "column",
        "labels": names,
        "series": [[round(df[nm], 1) for nm in names]],
        "seriesNames": [f"{last}년 전년 대비 증감."],
        "signColors": {"plus": "#2a5ca8", "minus": "#c0322f"},
        "unit": "만 개",
        "source": (f"국가데이터처 일자리행정통계, 연령대별 일자리"
                   f"(KOSIS 표 {TBL}). {last}년, 전년 대비 증감. 단위: 만 개."),
        "sourceUrl": URL,
        "notes": [
            f"{last}년 일자리는 모두 {raw['00'][last]:,.0f}만 개로 전년보다 "
            f"{raw['00'][last]-raw['00'][prev]:.0f}만 개 늘었습니다. 늘어난 자리는 "
            "대부분 60대와 70세 이상입니다.",
            f"20대는 {abs(df['20대']):.1f}만 개 줄어 가장 많이 빠졌고, 40대도 "
            f"{abs(df['40대']):.1f}만 개 줄었습니다. 70세 이상은 {df['70세 이상']:.1f}만 개, "
            f"60대는 {df['60대']:.1f}만 개 늘었습니다.",
            "20대가 줄어든 데에는 일자리 사정뿐 아니라 인구가 준 것도 함께 "
            "들어 있습니다. 같은 기간 20대 인구가 빠르게 줄고 있어서, 이 차트만으로 "
            "청년 고용이 그만큼 나빠졌다고 읽기는 어렵습니다.",
            "일자리는 사람 수가 아니라 자리 수입니다. 한 사람이 두 곳에서 일하면 "
            "두 개로 셉니다. 취업자 수 통계와 숫자가 다른 것은 이 때문입니다.",
            "분기마다 나오는 임금근로 일자리동향과는 다른 조사입니다. 이쪽은 해마다 "
            "한 번 나오고 자영업자까지 넣어 셉니다.",
        ],
        "updated": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
    }

    if not args.apply:
        print(f"\n  차트: {TITLE} ({'갱신' if exist else '새로 추가'})")
        print("  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    if exist:
        # 이미 붙은 주소를 지키려고 slide 와 id 는 건드리지 않는다.
        keep = {k: exist[k] for k in ("slide", "id") if k in exist}
        exist.clear()
        exist.update({**item, **keep})
        print(f"-> manual 갱신: {keep.get('slide')} {TITLE}")
    else:
        nxt = max([int(str(it["slide"]).split("-")[-1]) for it in items
                   if str(it.get("slide", "")).startswith("m-")] or [0]) + 1
        item["slide"] = "m-%04d" % nxt
        items.append(item)
        print(f"-> manual 추가: {item['slide']} {TITLE}")
    with open(mnp, "w", encoding="utf-8") as fh:
        json.dump(mn, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""외국인 주민 현황(c0844).

  KOSIS_API_KEY=... python3 scripts/foreign_residents.py          # 미리보기
  KOSIS_API_KEY=... python3 scripts/foreign_residents.py --apply

왜 어댑터인가.
  이 차트는 본래 api_map.json 에 등록해 KOSIS 로만 받았다. 그런데
  행정안전부가 10월 말에 보도자료로 먼저 내고 KOSIS 에는 한 해쯤 늦게
  올린다. 2025년 기준 수치는 2026년 10월 28일에 나왔지만 KOSIS 의
  TX_11025_A000_A 는 2026년 12월에도 2024년까지만 담고 있었다.

  api_map 에 둔 채로 보도자료 값을 손으로 끼워 넣으면 다음 갱신 때
  KOSIS 값으로 덮여 사라진다. 그래서 KOSIS 를 바탕으로 깔고, KOSIS 가
  아직 담지 않은 해만 보도자료의 증감으로 메우는 어댑터로 옮겼다.
  KOSIS 가 그 해를 담는 순간 보도자료 쪽은 저절로 쓰이지 않는다.

보도자료에서 무엇을 가져오나.
  행안부는 체류 자격별 인원을 보도자료 본문에 적지 않고 전년 대비
  증감만 적는다. 그래서 KOSIS 의 지난해 값에 증감을 더해 올해 값을
  구한다. '기타외국인'은 증감조차 적지 않으므로, 보도자료가 밝힌
  '한국 국적이 없는 외국인주민' 총수에서 나머지 넷을 빼서 구한다.

검산.
  보도자료에는 그 총수와 전년 대비 증가분이 함께 적혀 있다. 둘을 빼면
  지난해 총수가 나오는데, 그 값이 KOSIS 다섯 칸의 합과 한 명도
  어긋나지 않아야 한다. 어긋나면 분류가 바뀐 것이므로 멈춘다.
  이 검산이 통과하면 올해 다섯 칸의 합도 보도자료 총수와 정확히 맞는다.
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
CID = "c0844"

ORG, TBL = "110", "TX_11025_A000_A"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
# (이름, KOSIS 분류 코드, 색)
BANDS = [
    ("외국인근로자", "15110AA0ADAA", "#2a5ca8"),
    ("결혼이민자", "15110AA0ADAK", "#7a9a4a"),
    ("유학생", "15110AA0ADAC", "#e0a63c"),
    ("외국국적동포", "15110AA0ADAL", "#c87d3f"),
    ("기타외국인", "15110AA0ADAD", "#9a9a9a"),
]

# 행안부 보도자료. KOSIS 가 그 해를 담으면 쓰이지 않는다.
#   total  = 한국 국적이 없는 외국인주민 총수
#   gain   = 그 총수의 전년 대비 증가분
#   delta  = 체류 자격별 전년 대비 증감('기타외국인'은 잔차로 구한다)
PRESS = {
    2025: {
        "date": "2026-10-28",
        "title": "2025 지방자치단체 외국인 주민 현황",
        "total": 2109057,
        "gain": 66313,
        "delta": {"외국인근로자": 11409, "결혼이민자": 2178,
                  "유학생": 41092, "외국국적동포": -4381},
    },
}


def kosis(key):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": TBL, "prdSe": "Y",
         "startPrdDe": "2015", "endPrdDe": "2035",
         "itmId": "16110AAA0+", "objL1": "1110100A00+", "objL3": "A001A+",
         "objL2": "+".join(c for _, c, _ in BANDS) + "+"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=200).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS: {str(d)[:200]}")
    out = {}
    for r in d:
        if r.get("DT") in ("", None):
            continue
        out.setdefault(int(r["PRD_DE"]), {})[r["C2_NM"]] = float(r["DT"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    data = kosis(key)
    names = [n for n, _, _ in BANDS]
    yrs = sorted(y for y in data if all(n in data[y] for n in names))
    if not yrs:
        print("  KOSIS 에서 다섯 칸이 다 있는 해를 찾지 못했다")
        return 1
    print(f"    KOSIS: {yrs[0]}~{yrs[-1]}년 {len(yrs)}해")

    added = []
    for year, p in sorted(PRESS.items()):
        if year in data:
            print(f"    {year}년은 KOSIS 가 이미 담고 있다 — 보도자료를 쓰지 않는다")
            continue
        if year - 1 not in data:
            print(f"  검산 실패: {year - 1}년이 KOSIS 에 없어 증감을 더할 수 없다")
            return 1
        prev = data[year - 1]
        # ---- 검산. 보도자료의 지난해 총수와 KOSIS 합이 같은가 ----
        want = p["total"] - p["gain"]
        got = sum(prev[n] for n in names)
        if abs(want - got) > 0.5:
            print(f"  검산 실패: 보도자료가 말하는 {year - 1}년 총수 "
                  f"{want:,.0f} 과 KOSIS 다섯 칸의 합 {got:,.0f} 이 다르다")
            return 1
        print(f"    검산 통과: 보도자료의 {year - 1}년 총수 {want:,.0f} 이 "
              f"KOSIS 다섯 칸의 합과 한 명도 다르지 않다")
        row = {}
        for n in names[:-1]:
            row[n] = prev[n] + p["delta"][n]
        row[names[-1]] = p["total"] - sum(row.values())
        if row[names[-1]] <= 0:
            print(f"  검산 실패: 잔차로 구한 기타외국인이 "
                  f"{row[names[-1]]:,.0f} 이다")
            return 1
        tot = sum(row.values())
        if abs(tot - p["total"]) > 0.5:
            print(f"  검산 실패: {year}년 다섯 칸의 합 {tot:,.0f} 이 "
                  f"보도자료 총수 {p['total']:,.0f} 과 다르다")
            return 1
        print(f"    검산 통과: {year}년 다섯 칸의 합이 보도자료 총수 "
              f"{p['total']:,.0f} 과 같다")
        data[year] = row
        added.append(year)

    yrs = sorted(y for y in data if all(n in data[y] for n in names))
    labels = [str(y) for y in yrs]
    ser = [[round(data[y][n]) for y in yrs] for n in names]
    tot = [sum(data[y][n] for n in names) for y in yrs]
    hi = max(range(len(names)), key=lambda i: ser[i][-1])
    grow = max(range(len(names)),
               key=lambda i: ser[i][-1] / ser[i][0] if ser[i][0] else 0)
    last = yrs[-1]

    it = {
        "id": CID, "category": "인구",
        "title": "외국인 주민 현황",
        "labels": labels, "series": ser,
        "seriesNames": names,
        "seriesColors": [c for _, _, c in BANDS],
        "unit": "명", "vizType": "stacked_bar", "yMin": 0,
        "source": ("행정안전부 지방자치단체 외국인주민 현황. 외국인주민은 "
                   "한국 국적이 없는 사람과 한국 국적을 취득한 사람, 그 "
                   "자녀를 합한 수다. 해마다 11월 1일 기준. 한국 국적이 "
                   "없는 사람을 체류 자격으로 나눈 것이다. "
                   f"{yrs[0]}~{last}년. 단위: 명."),
        "sourceUrl": URL,
        "notes": [
            f"{last}년 한국 국적이 없는 외국인주민은 {sum(tot[-1:]):,.0f}명 "
            f"입니다. {yrs[0]}년 {tot[0]:,.0f}명에서 "
            f"{tot[-1] / tot[0]:.2f}배가 됐습니다.",
            f"가장 많은 칸은 {names[hi]}으로 {ser[hi][-1]:,.0f}명입니다. "
            f"가장 빨리 늘어난 칸은 {names[grow]}으로 {yrs[0]}년 "
            f"{ser[grow][0]:,.0f}명에서 {ser[grow][-1]:,.0f}명이 됐습니다.",
            "외국인주민 전체는 한국 국적 취득자와 그 자녀까지 더한 수라 "
            "이 그림의 합보다 큽니다. 2025년 기준으로 전체는 266만 "
            "2967명이고 총인구의 5.1%입니다.",
            "11월 1일에 등록된 사람을 셉니다. 석 달 미만 단기 체류자는 "
            "빠지고, 등록하지 않은 사람도 빠집니다.",
        ] + ([
            f"{', '.join(str(y) for y in added)}년 값은 행정안전부 "
            f"보도자료에서 가져왔습니다. KOSIS 에는 아직 올라오지 "
            f"않았습니다. 보도자료가 체류 자격별 인원 대신 전년 대비 "
            f"증감만 적기 때문에 지난해 값에 증감을 더해 구했고, "
            f"기타외국인은 보도자료가 밝힌 총수에서 나머지 넷을 빼서 "
            f"구했습니다. 다섯 칸의 합이 보도자료 총수와 맞는 것을 "
            f"확인했습니다. KOSIS 가 이 해를 담으면 그쪽 값으로 "
            f"바뀝니다."] if added else []),
        "updated": ymd,
    }

    print(f"\n  {CID} {it['title']} {len(labels)}점 ({labels[0]}~{labels[-1]})")
    for n, s in zip(names, ser):
        print(f"    {n:10s} {s[0]:>9,.0f} -> {s[-1]:>9,.0f}")
    print(f"    {'합계':10s} {tot[0]:>9,.0f} -> {tot[-1]:>9,.0f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 overrides.json 에 쓰고 api_map 에서 뺍니다)")
        return 0

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    cur = ov.get(CID) or {}
    body = {k: v for k, v in it.items() if k != "id"}
    ov[CID] = {**cur, **body}
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))

    # 주인을 하나로 만든다. api_map 에 남겨 두면 refresh_api 가 KOSIS
    # 값으로 되돌려 보도자료로 메운 해가 사라진다.
    amp = os.path.join(DATA, "api_map.json")
    am = json.load(open(amp, encoding="utf-8"))
    if CID in am:
        am.pop(CID)
        with open(amp, "w", encoding="utf-8") as fh:
            json.dump(am, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        json.load(open(amp, encoding="utf-8"))
        print(f"-> data/api_map.json 에서 {CID} 를 뺐습니다(주인을 하나로).")
    print(f"-> data/overrides.json 에 {CID} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

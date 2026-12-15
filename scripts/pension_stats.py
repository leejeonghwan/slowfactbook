#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""연금통계 — 노인이 실제로 받는 연금(신규 두 장).

  KOSIS_API_KEY=... python3 scripts/pension_stats.py            # 미리보기
  KOSIS_API_KEY=... python3 scripts/pension_stats.py --apply

국가데이터처 「연금통계」. 국민연금, 기초연금, 직역연금, 퇴직연금, 개인연금,
주택연금, 농지연금을 한 사람 단위로 묶어 '노인이 실제로 손에 쥐는 연금'을
보는 통계다. 연금별로 따로 나오는 통계와는 보는 각도가 다르다.

  DT_1PEN_001  연금 수급자 — 수급률과 월평균 수급금액
  DT_1PEN_002  월평균 수급금액별 연금 수급자 — 금액 구간 분포
  DT_1PEN_006  연금종류별 연금수급자 — 종류별 월평균 수급금액

모두 65세 이상, 남녀 합계만 쓴다. 원자료 단위는 수급자가 천명, 금액이
천원이라 각각 만 명과 만원으로 바꾼다.

한 사람이 여러 연금을 함께 받는 일이 흔해서(2024년 39.3%), 종류별
수급자를 더하면 전체보다 커진다. 더해서 검산할 수 없는 자리다.
"""
import argparse, datetime, json, os, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

URL = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1PEN_002"
URL6 = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1PEN_006"
T_DIST = "연금 수급액 분포"
T_KIND = "연금 종류별 월평균 수급금액"
AGE = "65세 이상 인구"

BANDS = [("25만원 미만", "25만 원 미만.", "#c0322f"),
         ("25~50만원", "25~50만 원.", "#e08a5c"),
         ("50~100만원", "50~100만 원.", "#e0c05c"),
         ("100~200만원", "100~200만 원.", "#7aa3d4"),
         ("200만원 이상", "200만 원 이상.", "#2a5ca8")]
KINDS = [("전체", "전체.", "#333333"),
         ("직역연금", "직역연금.", "#c0322f"),
         ("주택연금", "주택연금.", "#c87d3f"),
         ("농지연금", "농지연금.", "#9a9a9a"),
         ("퇴직연금", "퇴직연금.", "#e0a63c"),
         ("개인연금", "개인연금.", "#8a6fb0"),
         ("국민연금", "국민연금.", "#2a5ca8"),
         ("기초ㆍ장애인연금", "기초연금과 장애인연금.", "#4f8a4a")]
# 2024년 공표값. 양식이 바뀌면 걸리라고 둔다.
PUB_AMT = {"전체": 73.7, "직역연금": 278.3, "국민연금": 49.1, "기초ㆍ장애인연금": 30.0}
PUB_TOT, PUB_RATE = 912.211, 91.2


def kos(tbl, **kw):
    k = os.environ.get("KOSIS_API_KEY")
    if not k:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
    q = {"method": "getList", "apiKey": k, "format": "json", "jsonVD": "Y",
         "orgId": "101", "tblId": tbl, "prdSe": "Y", "startPrdDe": "2010",
         "endPrdDe": "2099", "itmId": "ALL"}
    q.update(kw)
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=180).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS {tbl}: {str(d)[:140]}")
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    # 총괄
    tot = {}
    for x in kos("DT_1PEN_001", objL1="ALL", objL2="ALL"):
        v = x.get("DT")
        if v in (None, "", "-") or str(x.get("C1_NM")) != "총계" \
                or str(x.get("C2_NM")) != AGE:
            continue
        tot.setdefault(str(x.get("ITM_NM")), {})[x["PRD_DE"]] = float(v)
    # 금액 구간
    dist = {}
    for x in kos("DT_1PEN_002", objL1="ALL", objL2="ALL", objL3="ALL"):
        v = x.get("DT")
        if v in (None, "", "-") or x.get("ITM_ID") != "T1" \
                or str(x.get("C1_NM")) != "총계" or str(x.get("C2_NM")) != AGE:
            continue
        dist.setdefault(str(x.get("C3_NM")), {})[x["PRD_DE"]] = float(v)
    # 종류별 금액
    amt = {}
    for x in kos("DT_1PEN_006", objL1="ALL", objL2="ALL", objL3="ALL"):
        v = x.get("DT")
        if v in (None, "", "-") or x.get("ITM_ID") != "T7" \
                or str(x.get("C2_NM")) != AGE:
            continue
        amt.setdefault(str(x.get("C3_NM")), {})[x["PRD_DE"]] = float(v)

    yrs = sorted(tot["연금수급자"])
    last = yrs[-1]
    print(f"연금통계 {yrs[0]} ~ {last} ({len(yrs)}해)")

    # 검산 1. 금액 구간을 더하면 수급자 총계와 맞아야 한다.
    for y in yrs:
        s = sum(dist.get(b, {}).get(y, 0.0) for b, _, _ in BANDS)
        t = dist.get("총계", {}).get(y)
        if t is None or abs(s - t) > max(1.0, t * 0.002):
            raise SystemExit(f"{y}년 구간 합 {s:.1f} 이 총계 {t} 와 어긋납니다.")
        if abs(t - tot["연금수급자"][y]) > max(1.0, t * 0.002):
            raise SystemExit(f"{y}년 구간표 총계가 수급자 표와 어긋납니다.")
    print(f"  금액 구간 합 = 수급자 총계 — {len(yrs)}해 모두 일치")

    # 검산 2. 공표된 2024년 값과 맞아야 한다.
    bad = []
    for nm, v in PUB_AMT.items():
        got = amt.get(nm, {}).get("2024")
        if got is None or abs(got / 10 - v) > 0.15:
            bad.append((nm, round(got / 10, 1) if got else None, v))
    if abs(tot["연금수급자"]["2024"] / 10 - PUB_TOT) > 0.2 \
            or abs(tot["수급률"]["2024"] - PUB_RATE) > 0.15:
        bad.append(("총계/수급률", tot["연금수급자"]["2024"], tot["수급률"]["2024"]))
    if bad:
        print("  공표값과 어긋납니다 — 아무것도 쓰지 않습니다.")
        for b in bad:
            print("   ", b)
        return 1
    print(f"  2024년 공표값 대조 — 금액 {len(PUB_AMT)}개와 총계, 수급률 일치")

    t_last = dist["총계"][last]
    under50 = sum(dist[b][last] for b in ("25만원 미만", "25~50만원"))
    print(f"\n  {last}년 65세 이상 {tot['전체'][last]/10:,.0f}만 명 가운데 "
          f"{tot['연금수급자'][last]/10:,.0f}만 명이 연금을 받습니다"
          f"(수급률 {tot['수급률'][last]}%).")
    print(f"  월평균 {tot['월평균 수급금액'][last]/10:.1f}만 원, "
          f"50만 원 미만이 {under50/t_last*100:.1f}%입니다.")
    for b, nm, _ in BANDS:
        print(f"    {nm:16} {dist[b][yrs[0]]/10:7.1f}만 명 -> "
              f"{dist[b][last]/10:7.1f}만 명 ({dist[b][last]/t_last*100:4.1f}%)")
    print()
    for kk, nm, _ in KINDS:
        a = amt.get(kk, {})
        print(f"    {nm:20} {a.get(yrs[0], 0)/10:7.1f} -> {a.get(last, 0)/10:7.1f}만 원")

    dist_item = {
        "title": T_DIST, "category": "복지", "vizType": "stacked_bar",
        "labels": yrs,
        "series": [[round(dist[b][y] / 10, 2) for y in yrs] for b, _, _ in BANDS],
        "seriesNames": [nm for _, nm, _ in BANDS],
        "seriesColors": [c for _, _, c in BANDS], "unit": "만 명",
        "source": ("국가데이터처 연금통계, 월평균 수급금액별 연금 수급자"
                   f"(KOSIS 표 DT_1PEN_002). 65세 이상. {yrs[0]}~{last}. "
                   "단위: 만 명."),
        "sourceUrl": URL,
        "notes": [
            f"{last}년에 65세 이상 {tot['전체'][last]/10:,.0f}만 명 가운데 "
            f"{tot['연금수급자'][last]/10:,.0f}만 명이 연금을 받습니다. "
            f"수급률 {tot['수급률'][last]}%입니다.",
            f"받는 사람의 {under50/t_last*100:.1f}%가 월 50만 원 미만입니다. "
            f"{yrs[0]}년에는 "
            f"{sum(dist[b][yrs[0]] for b in ('25만원 미만','25~50만원'))/dist['총계'][yrs[0]]*100:.1f}%"
            "였습니다.",
            "25만 원 미만이 크게 줄고 25~50만 원이 늘어난 것은 기초연금이 올라 "
            "그 칸으로 옮겨 간 영향이 큽니다. 전체가 위로 올라갔다기보다 "
            "바닥이 조금 올라온 모양입니다.",
            "국민연금, 기초연금, 직역연금, 퇴직연금, 개인연금, 주택연금, "
            "농지연금을 한 사람 단위로 더한 금액입니다. 연금별로 따로 보는 "
            "통계와는 숫자가 다릅니다.",
            "일시금으로 받은 퇴직금은 들어 있지 않습니다. 연금으로 나눠 받는 "
            "돈만 셉니다.",
        ],
    }
    kind_item = {
        "title": T_KIND, "category": "복지", "vizType": "line", "labels": yrs,
        "series": [[round(amt.get(kk, {}).get(y, 0) / 10, 1) if y in amt.get(kk, {})
                    else None for y in yrs] for kk, _, _ in KINDS],
        "seriesNames": [nm for _, nm, _ in KINDS],
        "seriesColors": [c for _, _, c in KINDS], "unit": "만 원",
        "source": ("국가데이터처 연금통계, 연금종류별 월평균 수급금액"
                   f"(KOSIS 표 DT_1PEN_006). 65세 이상. {yrs[0]}~{last}. "
                   "단위: 만 원."),
        "sourceUrl": URL6,
        "notes": [
            f"{last}년에 직역연금이 월 {amt['직역연금'][last]/10:.0f}만 원, "
            f"국민연금이 {amt['국민연금'][last]/10:.0f}만 원, 기초연금과 "
            f"장애인연금이 {amt['기초ㆍ장애인연금'][last]/10:.0f}만 원입니다. "
            f"직역연금이 국민연금의 "
            f"{amt['직역연금'][last]/amt['국민연금'][last]:.1f}배입니다.",
            "직역연금은 공무원연금, 군인연금, 사학연금, 별정우체국연금입니다. "
            f"{last}년 수급자가 65세 이상 가운데 59만 명으로 국민연금 521만 명보다 "
            "훨씬 적습니다.",
            "퇴직연금 평균이 크게 내려온 것은 받는 사람이 늘어서입니다. 연금으로 "
            "나눠 받는 사람이 아직 5만 명 안팎이고 초기에는 고액 수령자에 "
            "몰려 있었습니다.",
            "한 사람이 여러 연금을 함께 받는 일이 흔합니다. "
            f"{last}년에 65세 이상 수급자의 {tot['동시수급률'][last]}%가 둘 "
            f"이상을 받고, 그 사람들의 월평균은 "
            f"{tot['동시수급자 월평균 수급금액'][last]/10:.0f}만 원입니다.",
            "'전체'는 종류를 가리지 않고 한 사람이 받는 금액을 모두 더한 "
            "평균입니다. 종류별 값을 더한 것이 아닙니다.",
        ],
    }

    mnp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mnp, encoding="utf-8"))
    items = doc["items"]
    print()
    for it in (dist_item, kind_item):
        ex = next((x for x in items if x.get("title") == it["title"]), None)
        print(f"  {it['title']:24} {yrs[0]}~{last} ({len(yrs)}칸) "
              f"{'갱신' if ex else '새로 추가'}")

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    stamp = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    nxt = max([int(str(x["slide"]).split("-")[-1]) for x in items
               if str(x.get("slide", "")).startswith("m-")] or [0])
    for it in (dist_item, kind_item):
        it["updated"] = stamp
        ex = next((x for x in items if x.get("title") == it["title"]), None)
        if ex:
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            ex.clear()
            ex.update({**it, **keep})
            print(f"   갱신: {keep.get('slide')} {it['title']}")
        else:
            nxt += 1
            it["slide"] = "m-%04d" % nxt
            items.append(it)
            print(f"   추가: {it['slide']} {it['title']}")
    with open(mnp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("-> data/manual.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

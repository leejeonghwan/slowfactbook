#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""퇴직연금 적립금과 운용 방법(신규 두 장).

  KOSIS_API_KEY=... python3 scripts/retirement_pension.py            # 미리보기
  KOSIS_API_KEY=... python3 scripts/retirement_pension.py --apply

국가데이터처 「퇴직연금통계」, KOSIS 표 DT_1RP013(제도유형별 운용방법별
적립금액). 2015년부터 해마다 한 번 나온다. 원자료 단위는 백만원이라
조원으로 바꿔 담는다.

두 장을 만든다.
  적립금: 제도유형별(확정급여형, 확정기여형, 개인형IRP, 그 밖)
  운용방법: 원리금보장과 실적배당의 비중

'계' 행이 따로 있어서 더한 값과 맞는지 보는 검산이 공짜로 된다.
"""
import argparse, datetime, json, os, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

TBL = "DT_1RP013"
URL = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1RP013"
T_SUM = "퇴직연금 적립금"
T_MIX = "퇴직연금 운용 방법"
# 제도유형. 차트에 담을 순서와 색.
PLANS = [("확정급여형 퇴직연금", "확정급여형(DB).", "#2a5ca8"),
         ("확정기여형 퇴직연금", "확정기여형(DC).", "#4f8a4a"),
         ("개인형IRP", "개인형IRP.", "#e0a63c"),
         ("IRP특례", "IRP특례.", "#9a9a9a"),
         ("중소기업퇴직연금기금", "중소기업퇴직연금기금.", "#8a6fb0")]
WAYS = [("원리금보장", "원리금보장형.", "#2a5ca8"),
        ("실적배당", "실적배당형.", "#c87d3f"),
        ("대기성", "대기성 자금.", "#9a9a9a")]
# 2025년 공표값(2026년 12월 15일 발표). 양식이 바뀌면 걸리라고 둔다.
PUB = {"계": 501.0, "확정급여형 퇴직연금": 228.5, "확정기여형 퇴직연금": 138.4,
       "개인형IRP": 131.1}
PUB_SHARE = {"원리금보장": 66.9, "실적배당": 24.6}


def pull():
    k = os.environ.get("KOSIS_API_KEY")
    if not k:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
    q = {"method": "getList", "apiKey": k, "format": "json", "jsonVD": "Y",
         "orgId": "101", "tblId": TBL, "prdSe": "Y", "startPrdDe": "2010",
         "endPrdDe": "2099", "itmId": "ALL", "objL1": "ALL", "objL2": "ALL"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=150).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit("KOSIS: " + str(d)[:140])
    out = {}
    for x in d:
        v = x.get("DT")
        if v in (None, "", "-"):
            continue
        out[(str(x["C1_NM"]), str(x["C2_NM"]), x["PRD_DE"])] = float(v) / 1e6
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    m = pull()
    yrs = sorted({k[2] for k in m if k[0] == "계" and k[1] == "계"})
    last = yrs[-1]
    print(f"퇴직연금 적립금 {yrs[0]} ~ {last} ({len(yrs)}해)")

    # 검산 1. 제도유형을 더하면 '계' 와 맞아야 한다.
    for y in yrs:
        s = sum(m.get((p, "계", y), 0.0) for p, _, _ in PLANS)
        t = m[("계", "계", y)]
        if abs(s - t) > max(0.5, t * 0.002):
            raise SystemExit(f"{y}년 제도유형 합 {s:.1f} 이 계 {t:.1f} 와 어긋납니다.")
    print(f"  제도유형 합 = 계 — {len(yrs)}해 모두 일치")

    # 검산 2. 운용방법을 더하면 '계' 와 맞아야 한다('기타' 까지 넣는다).
    for y in yrs:
        s = sum(m.get(("계", w, y), 0.0)
                for w in ("원리금보장", "실적배당", "대기성", "기타"))
        t = m[("계", "계", y)]
        if abs(s - t) > max(0.5, t * 0.002):
            raise SystemExit(f"{y}년 운용방법 합 {s:.1f} 이 계 {t:.1f} 와 어긋납니다.")
    print(f"  운용방법 합 = 계 — {len(yrs)}해 모두 일치")

    # 검산 3. 공표된 2025년 값과 맞아야 한다.
    bad = []
    for nm, v in PUB.items():
        got = m.get((nm, "계", "2025"))
        if got is None or abs(got - v) > 0.6:
            bad.append((nm, got, v))
    tot25 = m.get(("계", "계", "2025"))
    for w, v in PUB_SHARE.items():
        got = m.get(("계", w, "2025"))
        if got is None or abs(got / tot25 * 100 - v) > 0.2:
            bad.append((w, round(got / tot25 * 100, 1) if got else None, v))
    if bad:
        print("  공표값과 어긋납니다 — 아무것도 쓰지 않습니다.")
        for b in bad:
            print("   ", b)
        return 1
    print(f"  2025년 공표값 대조 — 적립금 {len(PUB)}개, 비중 {len(PUB_SHARE)}개 일치")

    prev = str(int(last) - 1)
    print(f"\n  {last}년 적립금 {m[('계','계',last)]:,.1f}조 원 "
          f"(전년 {m[('계','계',prev)]:,.1f}조, "
          f"{(m[('계','계',last)]/m[('계','계',prev)]-1)*100:+.1f}%)")
    for p, nm, _ in PLANS:
        a, b = m.get((p, "계", prev)), m.get((p, "계", last))
        if a and b:
            print(f"    {nm:20} {a:7.1f} -> {b:7.1f}  {(b/a-1)*100:+6.1f}%")
    for w, nm, _ in WAYS:
        print(f"    {nm:20} {m.get(('계',w,prev),0)/m[('계','계',prev)]*100:5.1f}% -> "
              f"{m.get(('계',w,last),0)/m[('계','계',last)]*100:5.1f}%")

    sum_item = {
        "title": T_SUM, "category": "노동", "vizType": "stacked_bar",
        "labels": yrs,
        "series": [[round(m.get((p, "계", y), 0.0), 2) for y in yrs]
                   for p, _, _ in PLANS],
        "seriesNames": [nm for _, nm, _ in PLANS],
        "seriesColors": [c for _, _, c in PLANS], "unit": "조 원",
        "source": (f"국가데이터처 퇴직연금통계, 제도유형별 적립금액"
                   f"(KOSIS 표 {TBL}). {yrs[0]}~{last}. 단위: 조 원."),
        "sourceUrl": URL,
        "notes": [
            f"{last}년에 처음으로 500조 원을 넘었습니다. "
            f"{m[('계','계',last)]:,.0f}조 원으로 전년보다 "
            f"{(m[('계','계',last)]/m[('계','계',prev)]-1)*100:.1f}% 늘었습니다.",
            "늘어난 쪽이 갈립니다. 회사가 운용하고 받을 금액이 정해진 확정급여형은 "
            f"{(m[('확정급여형 퇴직연금','계',last)]/m[('확정급여형 퇴직연금','계',prev)]-1)*100:.1f}% "
            "느는 데 그쳤고, 본인이 운용하는 확정기여형은 "
            f"{(m[('확정기여형 퇴직연금','계',last)]/m[('확정기여형 퇴직연금','계',prev)]-1)*100:.1f}%, "
            "개인형IRP는 "
            f"{(m[('개인형IRP','계',last)]/m[('개인형IRP','계',prev)]-1)*100:.1f}% 늘었습니다.",
            "적립금이 느는 데는 새로 쌓이는 돈과 굴려서 번 돈이 함께 들어 있습니다. "
            "둘을 가르려면 수익률을 따로 봐야 합니다.",
            "중소기업퇴직연금기금은 2022년에 생겨 그 전에는 값이 없습니다.",
        ],
    }
    mix_item = {
        "title": T_MIX, "category": "노동", "vizType": "line", "labels": yrs,
        "series": [[round(m.get(("계", w, y), 0.0) / m[("계", "계", y)] * 100, 2)
                    for y in yrs] for w, _, _ in WAYS],
        "seriesNames": [nm for _, nm, _ in WAYS],
        "seriesColors": [c for _, _, c in WAYS], "unit": "%",
        "source": (f"국가데이터처 퇴직연금통계, 운용방법별 적립금액"
                   f"(KOSIS 표 {TBL}). 전체 적립금에서 차지하는 비중. "
                   f"{yrs[0]}~{last}. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            "원리금보장형은 정기예금처럼 원금이 보장되는 상품이고, 실적배당형은 "
            "펀드처럼 운용 성과에 따라 금액이 달라지는 상품입니다.",
            f"{last}년에 원리금보장형이 "
            f"{m[('계','원리금보장',last)]/m[('계','계',last)]*100:.1f}%로 "
            f"전년 {m[('계','원리금보장',prev)]/m[('계','계',prev)]*100:.1f}%에서 "
            "내려왔고, 실적배당형은 "
            f"{m[('계','실적배당',prev)]/m[('계','계',prev)]*100:.1f}%에서 "
            f"{m[('계','실적배당',last)]/m[('계','계',last)]*100:.1f}%로 올랐습니다.",
            "대기성 자금은 운용할 상품을 정하지 않고 예치해 둔 돈입니다. "
            "한 해 8% 안팎으로 거의 움직이지 않습니다.",
            "기타가 0.3% 안팎 있어서 세 계열을 더해도 100이 되지 않습니다.",
            "비중이 옮겨 간 것이 수익으로 이어졌는지는 이 차트로 알 수 없습니다. "
            "주가가 오른 해에는 실적배당형 금액이 저절로 커지기 때문입니다.",
        ],
    }

    mnp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mnp, encoding="utf-8"))
    items = doc["items"]
    print()
    for it in (sum_item, mix_item):
        ex = next((x for x in items if x.get("title") == it["title"]), None)
        print(f"  {it['title']:20} {yrs[0]}~{last} ({len(yrs)}칸) "
              f"{'갱신' if ex else '새로 추가'}")

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    stamp = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    nxt = max([int(str(x["slide"]).split("-")[-1]) for x in items
               if str(x.get("slide", "")).startswith("m-")] or [0])
    for it in (sum_item, mix_item):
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

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""외환보유액 구성(c2090).

  ECOS_API_KEY=... python3 scripts/fx_reserves.py            # 미리보기
  ECOS_API_KEY=... python3 scripts/fx_reserves.py --apply

한국은행 ECOS 「외환보유액」(732Y001)의 네 칸을 그대로 쓴다.
  01 금, 02 특별인출권, 03 IMF포지션, 04 외환, 99 합계

연간 값은 그해 12월 말 잔액이다. 2025년 연간과 2025년 12월 월별이 한
달러도 다르지 않은 것을 확인했다. 그래서 해가 끝나기 전에는 그해를 넣지
않는다. 대신 가장 최근 달의 값을 비고에 적어 둔다.

원자료 단위는 천달러다. 차트는 억 달러여서 10만으로 나눈다.
"""
import argparse, datetime, json, os, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

CID = "c2090"
TBL = "732Y001"
URL = "https://ecos.bok.or.kr/opensearch"
ITEMS = [("01", "금", "#c9a227"),
         ("02", "특별인출권", "#4f8a4a"),
         ("03", "IMF포지션", "#8a6fb0"),
         ("04", "외환", "#2a5ca8")]
TOTAL = "99"


def ecos(cycle, s, e, item):
    k = os.environ.get("ECOS_API_KEY")
    if not k:
        raise SystemExit("ECOS_API_KEY 가 필요합니다(.env).")
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{k}/json/kr/1/3000/"
         f"{TBL}/{cycle}/{s}/{e}/{item}/")
    d = json.loads(urllib.request.urlopen(u, timeout=120).read().decode("utf-8"))
    rows = d.get("StatisticSearch", {}).get("row")
    if not rows:
        raise SystemExit(f"ECOS 응답이 비었습니다({item}): {str(d)[:140]}")
    return {r["TIME"]: float(r["DATA_VALUE"]) for r in rows
            if r.get("DATA_VALUE") not in (None, "")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    now = datetime.datetime.now(KST)

    year = {code: ecos("A", "1960", str(now.year), code) for code, _, _ in ITEMS}
    tot = ecos("A", "1960", str(now.year), TOTAL)
    yrs = sorted(tot)

    # 해가 끝나기 전에는 그해를 넣지 않는다. 연간은 12월 말 잔액이다.
    if yrs and int(yrs[-1]) >= now.year:
        yrs = [y for y in yrs if int(y) < now.year]
    last = yrs[-1]
    print(f"ECOS 외환보유액 {yrs[0]} ~ {last} ({len(yrs)}해)")

    # 검산 1. 네 칸의 합이 '합계' 와 맞아야 한다.
    bad = []
    for y in yrs:
        s = sum(year[c].get(y, 0.0) for c, _, _ in ITEMS)
        if abs(s - tot[y]) > max(1000, tot[y] * 0.0005):
            bad.append((y, round(s / 1e5, 2), round(tot[y] / 1e5, 2)))
    if bad:
        raise SystemExit(f"네 칸의 합이 합계와 어긋납니다: {bad[:5]}")
    print(f"  금+특별인출권+IMF포지션+외환 = 합계 — {len(yrs)}해 모두 일치")

    ser = [[round(year[c][y] / 1e5, 5) if y in year[c] else None for y in yrs]
           for c, _, _ in ITEMS]

    # 검산 2. 차트에 이미 있는 값과 겹치는 구간이 맞아야 한다.
    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = {i["id"]: i for i in
            json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))["items"]
            if i.get("id")}
    cur = {**full.get(CID, {}), **(ov.get(CID) or {})}
    oldL = [str(x) for x in (cur.get("labels") or [])]
    old = cur.get("series") or []
    if len(old) == len(ITEMS):
        bad, n = [], 0
        for i in range(len(ITEMS)):
            for j, y in enumerate(oldL):
                if j >= len(old[i]) or old[i][j] is None or y not in yrs:
                    continue
                v = ser[i][yrs.index(y)]
                n += 1
                if v is None or abs(old[i][j] - v) > 0.01:
                    bad.append((ITEMS[i][1], y, old[i][j], v))
        if bad:
            print(f"  차트와 겹치는 구간이 어긋난다 ({len(bad)}곳) — 쓰지 않는다")
            for b in bad[:8]:
                print("   ", b)
            return 1
        print(f"  차트와 겹치는 {n}개 값이 모두 일치")

    # 올해 진행 상황은 비고에만 적는다.
    mtot = ecos("M", f"{now.year}01", f"{now.year}12", TOTAL)
    mgold = ecos("M", f"{now.year}01", f"{now.year}12", "01")
    mlast = max(mtot) if mtot else None

    print(f"\n  {last}년 합계 {tot[last]/1e5:,.1f}억 달러 "
          + " / ".join(f"{nm} {year[c][last]/1e5:,.1f}" for c, nm, _ in ITEMS))
    if mlast:
        print(f"  {mlast[:4]}-{mlast[4:]} 합계 {mtot[mlast]/1e5:,.1f}억 달러 "
              f"(금 {mgold.get(mlast, 0)/1e5:,.1f})")
    print(f"  c2090 {oldL[0] if oldL else '-'}~{oldL[-1] if oldL else '-'} "
          f"({len(oldL)}칸) -> {yrs[0]}~{last} ({len(yrs)}칸)")

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    share = {nm: year[c][last] / tot[last] * 100 for c, nm, _ in ITEMS}
    notes = [
        "그해 12월 말 잔액입니다. 달마다 나오는 숫자를 연말 한 번만 끊어 "
        "담았습니다.",
        f"{last}년 합계가 {tot[last]/1e5:,.0f}억 달러이고 그 가운데 외환이 "
        f"{share['외환']:.1f}%, 금이 {share['금']:.1f}%입니다.",
        "금은 2013년 이후 한 번도 사고팔지 않아 수량이 그대로입니다. 장부에 "
        "매입가로 적혀 있어서 금값이 올라도 금액이 움직이지 않습니다. 선이 "
        "평평한 것은 이 때문이고, 시가로 보면 훨씬 큽니다.",
        "특별인출권(SDR)은 IMF 가 회원국에 나눠 준 청구권이고, IMF포지션은 "
        "IMF 에 낸 출자금 가운데 언제든 찾아 쓸 수 있는 몫입니다.",
    ]
    if mlast:
        notes.insert(1, f"{mlast[:4]}년 {int(mlast[4:])}월 말에는 "
                        f"{mtot[mlast]/1e5:,.0f}억 달러입니다. 해가 끝나야 그해 "
                        "값이 확정되므로 차트에는 아직 넣지 않았습니다.")

    o = ov.setdefault(CID, {})
    o.update({
        "id": CID, "title": "외환보유액 구성", "labels": yrs, "series": ser,
        "seriesNames": [nm for _, nm, _ in ITEMS],
        "seriesColors": [col for _, _, col in ITEMS],
        "unit": "억 달러", "vizType": "line",
        "source": (f"한국은행 ECOS 외환보유액(표 {TBL}). 각 해 12월 말 잔액. "
                   f"{yrs[0]}~{last}. 단위: 억 달러."),
        "sourceUrl": URL, "notes": notes,
        "updated": now.strftime("%Y-%m-%d %H:%M")})
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"-> data/overrides.json 에 {CID} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

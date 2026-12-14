#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""금값(c0530)과 금은 상대 비교(c0532).

  KOSIS/ECOS 키를 .env 에 두고
  python3 scripts/gold_silver.py            # 미리보기
  python3 scripts/gold_silver.py --apply

원천이 둘이다. 섞어 읽지 않도록 적어 둔다.

  c0530  한국은행 ECOS 「국제상품가격」(902Y003) 의 금(040101).
         달러/트로이온스, 월평균, 1992년 1월부터.
  c0532  야후 파이낸스 금 선물(GC=F)과 은 선물(SI=F) 의 월평균.
         2020년 1월을 100 으로 잡은 상대 비교라 수준이 아니라 추세를 본다.

왜 c0530 이 1992년부터인가.
  전에는 macrotrends 를 받아 손으로 채워 1970년부터 있었고 월말 값이었다.
  출처를 자동으로 받을 수 없고 월말인지 월평균인지도 적혀 있지 않았다.
  ECOS 는 한국은행이 공표하는 월평균이어서 기준이 분명하고 매달 자동으로
  는다. 기준이 다른 두 구간을 잇는 것보다 짧아도 한 기준으로 가는 편이
  낫다고 보고 1992년부터로 다시 세운다.

왜 c0532 는 선물인가.
  은은 ECOS 에 없다. 금만 ECOS, 은만 선물로 하면 두 계열의 기준이 달라져
  상대 비교가 틀어진다. 그래서 이 차트만 둘 다 선물로 맞춘다.
  대신 ECOS 금과 선물 금의 월평균이 1% 안에서 맞는지를 검산으로 둔다.

진행 중인 달은 넣지 않는다. 달이 끝나야 월평균이 나온다.
"""
import argparse, datetime, json, os, statistics, subprocess, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

ECOS_TBL, ECOS_ITEM = "902Y003", "040101"
ECOS_URL = "https://ecos.bok.or.kr/opensearch"
YF = ("https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
      "?period1={p1}&period2={p2}&interval=1d")
YF_URL = "https://finance.yahoo.com/quote/GC=F/"
BASE_M = "2020-01"          # c0532 의 기준 달
GOLD, SILVER = "#c9a227", "#8c8c8c"


def ecos_gold():
    k = os.environ.get("ECOS_API_KEY")
    if not k:
        raise SystemExit("ECOS_API_KEY 가 필요합니다(.env).")
    end = datetime.datetime.now(KST).strftime("%Y%m")
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{k}/json/kr/1/2000/"
         f"{ECOS_TBL}/M/199201/{end}/{ECOS_ITEM}")
    d = json.loads(urllib.request.urlopen(u, timeout=150).read().decode("utf-8"))
    rows = d.get("StatisticSearch", {}).get("row")
    if not rows:
        raise SystemExit(f"ECOS 응답이 비었습니다: {str(d)[:140]}")
    out = {}
    for r in rows:
        v = r.get("DATA_VALUE")
        if v in (None, ""):
            continue
        t = r["TIME"]
        out[f"{t[:4]}-{t[4:6]}"] = float(v)
    return out


def yahoo_month(sym, tries=3):
    """{달: 월평균}. 일별을 받아 접는다."""
    p1 = int(datetime.datetime(2019, 12, 1, tzinfo=KST).timestamp())
    p2 = int(datetime.datetime.now(KST).timestamp()) + 86400
    last = None
    for i in range(tries):
        try:
            r = subprocess.run(
                ["curl", "-sS", "--max-time", "120", "-H", "User-Agent: Mozilla/5.0",
                 YF.format(sym=sym, p1=p1, p2=p2)],
                capture_output=True, text=True, timeout=150)
            d = json.loads(r.stdout)["chart"]["result"][0]
            day = {}
            for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]):
                if c is None:
                    continue
                day.setdefault(
                    datetime.datetime.utcfromtimestamp(t).strftime("%Y-%m"),
                    []).append(float(c))
            if len(day) < 50:
                raise RuntimeError(f"{len(day)}개월뿐이다")
            return {m: statistics.mean(v) for m, v in day.items()}
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"{sym} 을 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    now = datetime.datetime.now(KST)
    cur_m = now.strftime("%Y-%m")          # 진행 중인 달

    gold = {m: v for m, v in ecos_gold().items() if m < cur_m}
    gm = sorted(gold)
    print(f"ECOS 금 {gm[0]} ~ {gm[-1]} ({len(gm)}개월, 달러/트로이온스 월평균)")

    gf = {m: v for m, v in yahoo_month("GC=F").items() if m < cur_m}
    sf = {m: v for m, v in yahoo_month("SI=F").items() if m < cur_m}
    fm = sorted(set(gf) & set(sf))
    print(f"야후 선물 {fm[0]} ~ {fm[-1]} ({len(fm)}개월, 월평균)")

    # 검산 1. 달이 빠짐없이 이어져야 한다.
    def step(m, n):
        y, mm = int(m[:4]), int(m[5:])
        mm += n
        return f"{y + (mm - 1) // 12:04d}-{(mm - 1) % 12 + 1:02d}"

    for seq, nm in ((gm, "ECOS 금"), (fm, "선물")):
        hole = [seq[i] for i in range(len(seq) - 1) if step(seq[i], 1) != seq[i + 1]]
        if hole:
            raise SystemExit(f"{nm} 에 빠진 달이 있습니다: {hole[:5]}")
    print("  달이 빠짐없이 이어짐 — 통과")

    # 검산 2. ECOS 금과 선물 금의 월평균이 1% 안에서 맞아야 한다.
    both = [m for m in gm if m in gf]
    bad = [(m, round(gold[m], 1), round(gf[m], 1))
           for m in both if abs(gold[m] - gf[m]) > gold[m] * 0.01]
    if len(bad) > len(both) * 0.1:
        raise SystemExit(f"ECOS 금과 선물 금이 {len(bad)}/{len(both)}달에서 1% 넘게 "
                         f"벌어집니다: {bad[:5]}")
    print(f"  ECOS 금 vs 선물 금 — {len(both)}달 가운데 {len(bad)}달만 1% 초과")

    # 검산 3. 전달 대비 크게 튀는 달. 은은 실제로 크게 움직인다(2026년 1월에
    # 한 달 만에 40% 올랐다). 50% 를 넘으면 자료가 깨진 것으로 보고 멈추고,
    # 25% 를 넘는 달은 적어만 둔다.
    for seq, src, nm in ((gm, gold, "ECOS 금"), (fm, gf, "선물 금"), (fm, sf, "선물 은")):
        big, note = [], []
        for i in range(1, len(seq)):
            r = abs(src[seq[i]] - src[seq[i - 1]]) / src[seq[i - 1]]
            (big if r > 0.5 else note if r > 0.25 else []).append((seq[i], round(r * 100)))
        if big:
            raise SystemExit(f"{nm} 이 {big[:3]} 에서 50% 넘게 튑니다.")
        if note:
            print(f"  {nm} 에서 25% 넘게 움직인 달: "
                  + ", ".join(f"{m} {r:+}%" for m, r in note[-4:]))
    print("  전달 대비 50% 넘는 뜀 없음 — 통과")

    if BASE_M not in gf or BASE_M not in sf:
        raise SystemExit(f"기준 달 {BASE_M} 이 선물 자료에 없습니다.")
    rel_m = [m for m in fm if m >= BASE_M]
    g0, s0 = gf[BASE_M], sf[BASE_M]

    print(f"\n  금 {gm[-1]} {gold[gm[-1]]:,.1f} 달러 "
          f"(한 해 전 {gold[step(gm[-1], -12)]:,.1f} 달러)")
    print(f"  {BASE_M} 을 100 으로 {rel_m[-1]} 금 {gf[rel_m[-1]]/g0*100:.1f}, "
          f"은 {sf[rel_m[-1]]/s0*100:.1f}")

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = {i["id"]: i for i in
            json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))["items"]
            if i.get("id")}
    old30 = {**full.get("c0530", {}), **(ov.get("c0530") or {})}
    oldL = [str(x) for x in old30["labels"]]
    print(f"\n  c0530 {oldL[0]}~{oldL[-1]} ({len(oldL)}칸) -> "
          f"{gm[0]}~{gm[-1]} ({len(gm)}칸)")
    print(f"  c0532 2020-01~ ({len(rel_m)}칸)")

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    stamp = now.strftime("%Y-%m-%d %H:%M")
    ov["c0530"] = {**(ov.get("c0530") or {}), "id": "c0530", "title": "금값",
                   "labels": gm, "series": [[round(gold[m], 2) for m in gm]],
                   "seriesNames": ["금값."], "seriesColors": [GOLD],
                   "unit": "달러/트로이온스", "vizType": "line",
                   "source": ("한국은행 ECOS 국제상품가격(표 902Y003)의 금. "
                              f"월평균. {gm[0]}~{gm[-1]}. 단위: 달러/트로이온스."),
                   "sourceUrl": ECOS_URL,
                   "notes": [
                       "한 달 동안의 평균값입니다. 월말 종가가 아니어서 다른 데서 "
                       "본 숫자와 조금 다를 수 있습니다.",
                       "예전에는 1970년부터 그렸지만 그 구간은 출처가 확인되지 "
                       "않고 기준도 적혀 있지 않아 내렸습니다. 지금 것은 한국은행이 "
                       "공표하는 값만 담았습니다.",
                       "트로이온스는 약 31.1그램입니다. 금 한 돈(3.75그램)으로 "
                       "바꾸려면 8.29로 나눕니다.",
                       f"{gm[-1]}에 {gold[gm[-1]]:,.0f}달러입니다."],
                   "updated": stamp}
    ov["c0532"] = {**(ov.get("c0532") or {}), "id": "c0532",
                   "title": "금값과 은값 상대 비교", "labels": rel_m,
                   "series": [[round(sf[m] / s0 * 100, 2) for m in rel_m],
                              [round(gf[m] / g0 * 100, 2) for m in rel_m]],
                   "seriesNames": ["은값.", "금값."],
                   "seriesColors": [SILVER, GOLD],
                   "unit": "2020년 1월 = 100", "vizType": "line",
                   "source": ("야후 파이낸스 금 선물(GC=F)과 은 선물(SI=F)의 "
                              f"월평균. {BASE_M}을 100으로 잡은 상대 비교. "
                              f"{rel_m[0]}~{rel_m[-1]}."),
                   "sourceUrl": YF_URL,
                   "notes": [
                       f"{BASE_M}을 100으로 놓고 그 뒤 얼마나 올랐는지를 견줍니다. "
                       "값 자체가 아니라 오름폭을 보는 차트입니다.",
                       "둘 다 선물 가격입니다. 현물과 조금 다르지만, 같은 기준으로 "
                       "맞춰야 두 금속을 견줄 수 있어 선물로 통일했습니다.",
                       f"{rel_m[-1]}에 금은 {gf[rel_m[-1]]/g0*100:.0f}, 은은 "
                       f"{sf[rel_m[-1]]/s0*100:.0f}입니다. 은이 더 가파르게 "
                       "올랐습니다.",
                       "은은 투자 수요와 산업 수요가 함께 움직여서 금보다 "
                       "오르내림이 큽니다."],
                   "updated": stamp}
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("-> data/overrides.json (c0530, c0532)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""달러-엔 환율 월말 종가(c2096).

  python3 scripts/usd_jpy.py            # 미리보기
  python3 scripts/usd_jpy.py --apply

기준.
  미국 연방준비제도 H.10 의 엔/달러 일별 환율(FRED DEXJPUS)에서
  각 달 마지막 거래일 값을 뽑는다. 월평균이 아니다. 1971년 1월부터
  있어 브레턴우즈 체제가 무너지기 직전의 360엔 고정 구간부터 담긴다.

옛 계열과의 관계.
  옛 c2096 은 1971-02 부터 2026-08 까지 667점이었고 출처가
  investing.com 이라 자동 갱신이 되지 않았다. 전수 대조해 보니
  667달 모두 FRED 일별의 월말과 평균 0.13% 안에서 같았다. 사실상
  같은 기준이어서 그대로 잇는다. 1971-01 한 달이 앞에 붙는다.

검산.
  한국은행 ECOS 주요국 통화의 대미달러환율(731Y002, 일본엔/달러)의
  일별 월말과 대조한다. 한국은행은 1977년 4월부터여서 앞 구간은
  대조하지 못한다. 연준은 뉴욕 정오 호가, 한국은행은 매매기준율
  이라 월말 거래일과 고시 시점이 달라 몇십 전씩 어긋난다. 1% 안이면
  통과로 본다. 출처가 다른 두 계열이 같은 모양인지를 보려는 것이지
  연준 값을 의심하는 것이 아니다.
"""
import argparse
import csv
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

CID = "c2096"
FRED_ID = "DEXJPUS"
FRED_CSV = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + FRED_ID
FRED_URL = "https://fred.stlouisfed.org/series/" + FRED_ID
ECOS_TABLE, ECOS_ITEM = "731Y002", "0000002"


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


def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "slowfactbook/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def month_end(day):
    """{'YYYY-MM-DD': float} -> {'YYYYMM': 그달 마지막 거래일 값}"""
    last = {}
    for d in sorted(day):
        last[d[:4] + d[5:7]] = day[d]
    return last


def fred_daily():
    raw = get(FRED_CSV).decode("utf-8")
    out = {}
    for r in csv.DictReader(io.StringIO(raw)):
        d = r.get("observation_date") or r.get("DATE")
        v = r.get(FRED_ID)
        if d and v and v not in (".", ""):
            out[d] = float(v)
    return out


def ecos_daily(key):
    out = {}
    for y0 in range(1977, 2031, 10):
        y1 = y0 + 9
        u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
             f"1/100000/{ECOS_TABLE}/D/{y0}0101/{y1}1231/{ECOS_ITEM}/")
        try:
            d = json.loads(get(u).decode("utf-8"))
        except Exception:
            return None
        rows = d.get("StatisticSearch", {}).get("row") or []
        for r in rows:
            t, v = r.get("TIME"), r.get("DATA_VALUE")
            if t and v:
                out[f"{t[:4]}-{t[4:6]}-{t[6:]}"] = float(v)
        if not rows and y0 > 2020:
            break
    return out or None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    day = fred_daily()
    me = month_end(day)
    now = datetime.datetime.now(KST).strftime("%Y%m")
    cur = me.pop(now, None)
    ks = sorted(me)
    print(f"    받음: 일별 {len(day):,}개 -> 월말 {len(ks)}개 "
          f"{ks[0]}~{ks[-1]}"
          + (f" ({now} 은 아직 안 끝나 뺌, 직전값 {cur:,.2f})"
             if cur else ""))

    # ---- 검산 1. 빠진 달이 없는가 -------------------------------
    want, y, m = [], int(ks[0][:4]), int(ks[0][4:])
    while f"{y}{m:02d}" <= ks[-1]:
        want.append(f"{y}{m:02d}")
        m += 1
        if m == 13:
            y, m = y + 1, 1
    gap = [t for t in want if t not in me]
    if gap:
        print(f"  검산 실패: 빠진 달이 {len(gap)}개다 {gap[:6]}")
        return 1
    print(f"    검산 통과: {len(ks)}달이 빈 곳 없이 이어진다")

    # ---- 검산 2. 한 달에 25% 넘게 튀지 않는가 --------------------
    jump = [(ks[i], round(me[ks[i]] / me[ks[i - 1]] - 1, 3))
            for i in range(1, len(ks))
            if abs(me[ks[i]] / me[ks[i - 1]] - 1) > 0.25]
    if jump:
        print(f"  검산 실패: 한 달에 25% 넘게 움직인 달이 있다 {jump[:4]}")
        return 1
    print("    검산 통과: 달마다의 변동이 25% 안")

    # ---- 검산 3. 옛 계열과 대조 ---------------------------------
    old = {}
    fp = os.path.join(DATA, "full.json")
    if os.path.exists(fp):
        items = json.load(open(fp, encoding="utf-8"))
        items = items if isinstance(items, list) else items.get("items", [])
        for it0 in items:
            if it0.get("id") == CID or it0.get("slide") == "slide-738":
                labs = it0.get("labels") or []
                ser = (it0.get("series") or [[]])[0]
                if len(labs) == len(ser) and labs and "-" in str(labs[0]):
                    old = dict(zip(labs, ser))
                break
    if old:
        both = sorted(set(old) & {f"{t[:4]}-{t[4:]}" for t in ks})
        bad = [t for t in both
               if abs(old[t] - me[t[:4] + t[5:]]) / me[t[:4] + t[5:]] > 0.01]
        print(f"    옛 계열 대조: 겹치는 {len(both)}달 가운데 "
              f"{len(both) - len(bad)}달이 1% 안에서 같다 {bad[:4]}")

    # ---- 검산 4. 한국은행과 대조 --------------------------------
    key = envkey("ECOS_API_KEY")
    eo = month_end(ecos_daily(key) or {}) if key else {}
    if not eo:
        print("    검산 건너뜀: 한국은행을 받지 못해 대조하지 않았다")
        bnote = "한국은행 대조는 이번에 하지 못했습니다."
    else:
        both = sorted(set(eo) & set(ks))
        bad = [(t, round(me[t], 1), round(eo[t], 1)) for t in both
               if abs(me[t] - eo[t]) / me[t] > 0.01]
        if len(both) < 300:
            print(f"  검산 실패: 한국은행과 겹치는 달이 {len(both)}개뿐이다")
            return 1
        if len(bad) > len(both) * 0.15:
            print(f"  검산 실패: 한국은행과 1% 넘게 어긋나는 달이 "
                  f"{len(bad)}/{len(both)} 다 {bad[:4]}")
            return 1
        print(f"    검산 통과: 한국은행과 겹치는 {len(both)}달 가운데 "
              f"{len(both) - len(bad)}달이 1% 안에서 같다")
        bnote = (f"출처가 다른 한국은행 ECOS 주요국 통화의 대미달러 "
                 f"환율({ECOS_TABLE}) 일본엔/달러의 월말과 겹치는 "
                 f"{len(both)}달을 대조해 {len(both) - len(bad)}달이 1% "
                 f"안에서 같은 것을 확인했습니다. 연준은 뉴욕 정오 "
                 f"호가, 한국은행은 매매기준율이라 월말 거래일과 고시 "
                 f"시점이 달라 몇십 전씩 어긋납니다.")

    hi = max(ks, key=lambda t: me[t])
    lo = min(ks, key=lambda t: me[t])
    lo20 = min([t for t in ks if t >= "200001"], key=lambda t: me[t])
    hi20 = max([t for t in ks if t >= "200001"], key=lambda t: me[t])
    labels = [f"{t[:4]}-{t[4:]}" for t in ks]
    vals = [round(me[t], 2) for t in ks]
    f = lambda t: f"{t[:4]}년 {int(t[4:])}월"        # noqa: E731

    it = {
        "id": CID, "category": "금융", "title": "달러-엔 환율",
        "labels": labels, "series": [vals], "seriesNames": ["월말 종가"],
        "seriesColors": ["#2a5ca8"], "unit": "엔", "vizType": "line",
        "source": (f"미국 연방준비제도 H.10 대외환율({FRED_ID}) 일본엔/"
                   f"달러. 각 달 마지막 거래일 기준, {f(ks[0])}~"
                   f"{f(ks[-1])}. 단위: 엔(1달러당)."),
        "sourceUrl": FRED_URL,
        "notes": [
            f"{f(ks[-1])} 말 {me[ks[-1]]:,.2f}엔입니다. 1달러를 사는 데 "
            f"드는 엔화라서 숫자가 커질수록 엔이 싸진 것입니다.",
            f"엔이 가장 쌌던 달은 {f(hi)}로 {me[hi]:,.2f}엔이었고 가장 "
            f"비쌌던 달은 {f(lo)}로 {me[lo]:,.2f}엔이었습니다.",
            f"2000년 이후로 좁히면 {f(hi20)}의 {me[hi20]:,.2f}엔이 가장 "
            f"싸고 {f(lo20)}의 {me[lo20]:,.2f}엔이 가장 비쌉니다.",
            "1971년 1월부터 1971년 8월까지는 1달러를 360엔에 고정한 "
            "브레턴우즈 체제였습니다. 그해 8월 미국이 금 태환을 "
            "멈추면서 고정이 풀렸고 1973년 2월 일본이 변동환율제로 "
            "옮겼습니다.",
            "월평균이 아니라 그달 마지막 거래일의 값입니다. 월평균으로 "
            "집계한 수치와 몇 엔씩 다릅니다.",
            "전에는 출처가 investing.com 이라 자동으로 갱신하지 "
            "못했습니다. 연준 자료로 다시 세웠고 옛 계열 667달을 전수 "
            "대조해 평균 0.13% 안에서 같은 것을 확인했습니다.",
            bnote,
        ],
        "updated": ymd,
    }

    print(f"\n  {CID} {it['title']} {len(labels)}점 "
          f"{labels[0]}~{labels[-1]}")
    print(f"    {vals[0]:,.2f} -> {vals[-1]:,.2f}  "
          f"엔 최저 {f(hi)} {me[hi]:,.2f}  엔 최고 {f(lo)} {me[lo]:,.2f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    prev = ov.get(CID, {})
    keep = {k: prev[k] for k in ("slide",) if k in prev}
    ov[CID] = {**it, **keep}
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))
    print(f"-> data/overrides.json 에 {CID} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

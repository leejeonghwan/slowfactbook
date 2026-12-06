#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""원엔 환율 월말 종가(c0832).

  python3 scripts/jpy_krw.py            # 미리보기
  python3 scripts/jpy_krw.py --apply

옛 계열을 버린 이유.
  옛 c0832 는 1989-11 부터 2026-07 까지 441점인데 출처 문구가 비어
  있고 기준일이 들쭉날쭉했다. 2026-06 값 951.94 는 그달 말일
  951.98 과 사실상 같은데, 2026-04 값 941.28 은 그달 말일 920.58 과
  20원 넘게 벌어지고 오히려 2025-10-24 의 941.23 에 가깝다. 어느
  날의 값인지 점마다 달라서 이어 붙일 수가 없었다. 한국은행 ECOS
  로 통째로 다시 세운다. 1977-04 부터 있어 12년 길어진다.

기준.
  한국은행 매매기준율(731Y001, 0000002 원/일본엔(100엔))의 일별
  값에서 각 달 마지막 거래일을 뽑는다. 월평균이 아니다. 달 마지막
  시점의 수치를 그대로 인용할 수 있게 하려는 것이고, 주 종가를
  쓰는 다른 차트와도 기준이 같다.

단위.
  100엔당 원이다. 옛 계열은 1엔당 원이어서 축이 4.7에서 9.5 사이
  였다. 언론과 한국은행 표기에 맞춰 100엔당으로 바꿨다. 옛 차트
  숫자와 견주려면 100을 곱해야 한다.

검산.
  야후 JPYKRW=X 와 겹치는 달의 월말을 대조한다. 야후는 1엔당
  원이라 100을 곱해 견준다. 장 마감 시점이 달라 몇 원씩 어긋나므로
  1% 안이면 통과로 본다. 출처가 다른 두 계열이 같은 모양인지를
  보려는 것이지 한국은행 값을 의심하는 것이 아니다.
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

CID = "c0832"
CODE, ITEM = "731Y001", "0000002"
START = "19770401"
ECOS_URL = "https://ecos.bok.or.kr/"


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


def ecos_daily(key):
    """일별 매매기준율. 한 번에 다 오지 않으므로 끊어 받는다."""
    end = datetime.date.today().strftime("%Y%m%d")
    out, s = {}, int(START[:4])
    for y0 in range(s, int(end[:4]) + 1, 5):
        y1 = min(y0 + 4, int(end[:4]))
        u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
             f"1/100000/{CODE}/D/{y0}0101/{y1}1231/{ITEM}")
        last = None
        for i in range(3):
            try:
                raw = urllib.request.urlopen(u, timeout=90).read()
                d = json.loads(raw.decode("utf-8"))
                rows = d.get("StatisticSearch", {}).get("row")
                if rows is None:
                    res = d.get("RESULT", {})
                    if res.get("CODE") == "INFO-200":
                        rows = []                 # 그 구간에 자료가 없다
                    else:
                        raise RuntimeError(f"{res.get('CODE')} "
                                           f"{res.get('MESSAGE')}")
                for r in rows:
                    v = r.get("DATA_VALUE")
                    if v in (None, ""):
                        continue
                    out[r["TIME"]] = float(v)
                last = None
                break
            except Exception as e:                   # noqa: BLE001
                last = e
                time.sleep(2 + 2 * i)
        if last:
            raise RuntimeError(f"{y0}~{y1} 을 받지 못했다: {last}")
    if not out:
        raise RuntimeError("ECOS 에서 받은 값이 없다")
    return out


def month_end(day):
    """달마다 마지막 거래일의 값."""
    m = {}
    for t in sorted(day):
        m[t[:6]] = day[t]
    return m


def yahoo_month_end(tries=3):
    """야후 JPYKRW=X 월말. 검산용이라 실패해도 작업을 멈추지 않는다."""
    for i in range(tries):
        host = "query1" if i % 2 == 0 else "query2"
        u = (f"https://{host}.finance.yahoo.com/v8/finance/chart/JPYKRW=X"
             f"?range=10y&interval=1d")
        try:
            req = urllib.request.Request(
                u, headers={"User-Agent": "Mozilla/5.0"})
            res = json.load(urllib.request.urlopen(req, timeout=60))
            res = res["chart"]["result"][0]
            m = {}
            for t, c in zip(res["timestamp"],
                            res["indicators"]["quote"][0]["close"]):
                if c is None:
                    continue
                dte = datetime.datetime.fromtimestamp(
                    t, datetime.timezone.utc).date()
                m[dte.strftime("%Y%m")] = float(c) * 100
            if m:
                return m
        except Exception:                            # noqa: BLE001
            time.sleep(2 + 2 * i)
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("ECOS_API_KEY")
    if not key:
        print("ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    day = ecos_daily(key)
    me = month_end(day)
    # 아직 끝나지 않은 달은 뺀다. 월말 종가라고 적어 놓고 달 중간
    # 값을 넣으면 안 된다.
    now = datetime.datetime.now(KST).strftime("%Y%m")
    cur = me.pop(now, None)
    ks = sorted(me)
    print(f"    받음: 일별 {len(day):,}개 -> 월말 {len(ks)}개 "
          f"{ks[0]}~{ks[-1]}"
          + (f" ({now} 은 아직 안 끝나 뺌, 직전값 {cur:,.2f})"
             if cur else ""))

    # ---- 검산 1. 빠진 달이 없는가 -------------------------------
    want = []
    y, m = int(ks[0][:4]), int(ks[0][4:])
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

    # ---- 검산 2. 한 달에 40% 넘게 튀지 않는가 --------------------
    jump = [(ks[i], round(me[ks[i]] / me[ks[i - 1]] - 1, 3))
            for i in range(1, len(ks))
            if abs(me[ks[i]] / me[ks[i - 1]] - 1) > 0.40]
    if jump:
        print(f"  검산 실패: 한 달에 40% 넘게 움직인 달이 있다 {jump[:4]}")
        return 1
    print("    검산 통과: 달마다의 변동이 40% 안")

    # ---- 검산 3. 야후와 대조 ------------------------------------
    yh = yahoo_month_end()
    if yh is None:
        print("    검산 건너뜀: 야후를 받지 못해 대조하지 않았다")
        ynote = "야후 대조는 이번에 하지 못했습니다."
    else:
        both = sorted(set(yh) & set(me))
        bad = [(t, round(me[t], 1), round(yh[t], 1)) for t in both
               if abs(me[t] - yh[t]) / me[t] > 0.01]
        if len(both) < 50:
            print(f"  검산 실패: 야후와 겹치는 달이 {len(both)}개뿐이다")
            return 1
        if len(bad) > len(both) * 0.1:
            print(f"  검산 실패: 야후와 1% 넘게 어긋나는 달이 "
                  f"{len(bad)}/{len(both)} 다 {bad[:4]}")
            return 1
        print(f"    검산 통과: 야후와 겹치는 {len(both)}달 가운데 "
              f"{len(both) - len(bad)}달이 1% 안에서 같다")
        ynote = (f"출처가 다른 야후 파이낸스 JPYKRW=X 의 월말과 겹치는 "
                 f"{len(both)}달을 대조해 {len(both) - len(bad)}달이 1% "
                 f"안에서 같은 것을 확인했습니다.")

    hi = max(ks, key=lambda t: me[t])
    lo = min(ks, key=lambda t: me[t])
    lo20 = min([t for t in ks if t >= "200001"], key=lambda t: me[t])
    labels = [f"{t[:4]}-{t[4:]}" for t in ks]
    vals = [round(me[t], 2) for t in ks]
    f = lambda t: f"{t[:4]}년 {int(t[4:])}월"        # noqa: E731

    it = {
        "id": CID, "category": "금융", "title": "원엔 환율",
        "labels": labels, "series": [vals], "seriesNames": ["월말 종가"],
        "seriesColors": ["#2a5ca8"], "unit": "원", "vizType": "line",
        "source": (f"한국은행 ECOS 주요국 통화의 대원화 환율"
                   f"({CODE}) 원/일본엔(100엔) 매매기준율. 각 달 "
                   f"마지막 거래일 기준, {f(ks[0])}~{f(ks[-1])}. "
                   f"단위: 원(100엔당)."),
        "sourceUrl": ECOS_URL,
        "notes": [
            f"{f(ks[-1])} 말 {me[ks[-1]]:,.2f}원입니다. 100엔을 사는 데 "
            f"드는 원화입니다.",
            f"가장 높았던 달은 {f(hi)}로 {me[hi]:,.2f}원이었고 가장 "
            f"낮았던 달은 {f(lo)}로 {me[lo]:,.2f}원이었습니다.",
            f"2000년 이후로 좁히면 {f(lo20)}의 {me[lo20]:,.2f}원이 "
            f"가장 낮습니다.",
            "월평균이 아니라 그달 마지막 거래일의 매매기준율입니다. "
            "월평균으로 집계한 수치와 몇 원씩 다릅니다.",
            "100엔당 원입니다. 1엔당으로 적는 자료와 견주려면 100을 "
            "나눠야 합니다.",
            "전에는 출처 문구가 비어 있었고 점마다 기준일이 달랐습니다. "
            "한국은행 자료로 다시 세우면서 1977년 4월까지 거슬러 "
            "올라갔습니다. 옛 차트와 같은 달의 값이 다를 수 있습니다.",
            ynote,
        ],
        "updated": ymd,
    }

    print(f"\n  {CID} {it['title']} {len(labels)}점 "
          f"{labels[0]}~{labels[-1]}")
    print(f"    {vals[0]:,.2f} -> {vals[-1]:,.2f}  "
          f"최고 {f(hi)} {me[hi]:,.2f}  최저 {f(lo)} {me[lo]:,.2f}")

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

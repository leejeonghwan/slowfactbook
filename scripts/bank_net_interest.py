#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""4대 은행 분기 순이자이익(c1839).

  python3 scripts/bank_net_interest.py            # 미리보기
  python3 scripts/bank_net_interest.py --apply

옛 계열을 버린 이유.
  옛 c1839 는 2008년 1분기부터 2024년 4분기까지 68분기였는데 출처
  문구가 비어 있었고, 제목이 '이자이익'인데 값은 이자수익이었다.
  2024년 국민은행 합계가 21.9조로 그해 순이자이익 9.6조의 두 배가
  넘는다. 이자수익은 조달비용을 빼기 전 금액이라 금리가 오르면 함께
  부풀어 은행이 번 돈을 과장한다.

  출처도 특정하지 못했다. 우리은행은 DART 개별재무제표 이자수익과
  소수점까지 같고 하나은행도 0.04% 안인데, 국민은행은 개별보다
  1.5% 크고 신한은행은 2.8% 작다. 연결과도 맞지 않는다. 네 은행의
  기준이 섞여 있어 그대로 이어 붙일 수 없었다.

대신 DART 개별재무제표의 순이자이익으로 다시 세운다. 대가는 시계열이
짧아지는 것이다. 열린 재무정보 API 가 2023년부터만 분기 자료를 주어
2022년 이전은 가져올 수 없다. 더 거슬러 올라가려면 금융감독원
금융통계정보시스템(FISIS)의 인증키가 필요하다.

분기 값을 뽑는 법.
  분기보고서와 반기보고서의 thstrm_amount 는 그 분기 석 달치다.
  누적이 아니다. 4분기만 사업보고서에 석 달치가 따로 없어 연간에서
  3분기까지 누적(thstrm_add_amount)을 뺀다. 검산 2가 네 분기 합이
  연간과 맞는지 본다.

계정 이름.
  은행마다 '순이자이익'과 '순이자손익'으로 갈린다. 둘 다 받는다.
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

CID = "c1839"
API = "https://opendart.fss.or.kr/api/fnlttSinglAcntAll.json"
SITE = "https://opendart.fss.or.kr/"
BANKS = [("국민은행", "00386937", "#2a5ca8"),
         ("신한은행", "00c0", "#1b8ac0"),
         ("우리은행", "00254045", "#e0a765"),
         ("하나은행", "00158909", "#6e6e6e")]
BANKS[1] = ("신한은행", "00149293", "#1b8ac0")
NAMES = {"순이자이익", "순이자손익"}
RPT = [("Q1", "11013"), ("Q2", "11012"), ("Q3", "11014")]
FY = "11011"
FIRST = 2023                     # 열린 재무정보가 주는 첫 해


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


def fetch(key, cc, year, rpt, tries=3):
    q = {"crtfc_key": key, "corp_code": cc, "bsns_year": str(year),
         "reprt_code": rpt, "fs_div": "OFS"}
    u = API + "?" + urllib.parse.urlencode(q)
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=60))
            if d.get("status") == "000":
                return d["list"]
            if d.get("status") == "013":
                return None            # 그 해 자료가 없다
            raise RuntimeError(f"{d.get('status')} {d.get('message')}")
        except Exception as e:                       # noqa: BLE001
            if i == tries - 1:
                raise RuntimeError(f"{cc} {year} {rpt}: {e}")
            time.sleep(2 + 2 * i)
    return None


def num(rows, field):
    if not rows:
        return None
    for r in rows:
        if (r.get("account_nm") or "").replace(" ", "") in NAMES:
            v = (r.get(field) or "").replace(",", "")
            if v.lstrip("-").isdigit():
                return int(v) / 1e9          # 십억 원
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("DART_API_KEY")
    if not key:
        print("DART_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    now = datetime.datetime.now(KST)

    data, yearly = {}, {}
    for nm, cc, _ in BANKS:
        data[nm], yearly[nm] = {}, {}
        for y in range(FIRST, now.year + 1):
            for lab, rc in RPT:
                v = num(fetch(key, cc, y, rc), "thstrm_amount")
                if v is not None:
                    data[nm][f"{y}-{lab}"] = v
            fy = fetch(key, cc, y, FY)
            tot = num(fy, "thstrm_amount")
            q3 = fetch(key, cc, y, "11014")
            cum = num(q3, "thstrm_add_amount")
            if tot is not None:
                yearly[nm][str(y)] = tot
                if cum is not None:
                    data[nm][f"{y}-Q4"] = tot - cum

    have = sorted(set().union(*[set(v) for v in data.values()]))
    if len(have) < 8:
        print(f"  검산 실패: 받은 분기가 {len(have)}개뿐이다")
        return 1

    # ---- 검산 1. 네 은행이 같은 분기를 갖고 있는가 ----------------
    both = [q for q in have if all(q in data[nm] for nm, _, _ in BANKS)]
    if len(both) < len(have) - 1:
        gap = [q for q in have if q not in both]
        print(f"  검산 실패: 은행마다 분기가 다르다 {gap[:4]}")
        return 1
    qs = both
    print(f"    받음: {len(qs)}분기 {qs[0]}~{qs[-1]}")

    # ---- 검산 2. 네 분기 합이 연간과 맞는가 ----------------------
    bad = []
    for nm, _, _ in BANKS:
        for y, tot in yearly[nm].items():
            four = [data[nm].get(f"{y}-{l}") for l in ("Q1", "Q2", "Q3", "Q4")]
            if any(v is None for v in four):
                continue
            if abs(sum(four) - tot) > max(1.0, abs(tot) * 0.002):
                bad.append((nm, y, round(sum(four), 1), round(tot, 1)))
    if bad:
        print(f"  검산 실패: 네 분기 합이 연간과 다르다 {bad[:3]}")
        return 1
    print("    검산 통과: 해마다 네 분기 합이 연간과 맞다")

    # ---- 검산 3. 순이자이익이 이자수익보다 작은가 ----------------
    # 옛 계열이 이자수익이었던 탓에 같은 실수를 되풀이하지 않도록
    # 규모를 본다. 순이자이익은 이자수익의 절반 안팎이어야 한다.
    chk = []
    for nm, cc, _ in BANKS:
        rows = fetch(key, cc, max(int(y) for y in yearly[nm]), FY)
        inc = None
        for r in (rows or []):
            if (r.get("account_nm") or "").replace(" ", "") == "이자수익":
                v = (r.get("thstrm_amount") or "").replace(",", "")
                if v.lstrip("-").isdigit():
                    inc = int(v) / 1e9
                break
        tot = yearly[nm][str(max(int(y) for y in yearly[nm]))]
        if inc and not (0.3 < tot / inc < 0.75):
            chk.append((nm, round(tot / inc, 3)))
    if chk:
        print(f"  검산 실패: 순이자이익이 이자수익 대비 이상하다 {chk}")
        return 1
    print("    검산 통과: 순이자이익이 이자수익의 절반 안팎")

    series = [[round(data[nm][q], 1) for q in qs] for nm, _, _ in BANKS]
    last = qs[-1]
    tot_last = sum(s[-1] for s in series)
    tot_first = sum(s[0] for s in series)
    top = max(zip([b[0] for b in BANKS], [s[-1] for s in series]),
              key=lambda x: x[1])

    it = {
        "id": CID, "category": "금융", "title": "4대 은행 순이자이익",
        "labels": qs, "series": series,
        "seriesNames": [b[0] for b in BANKS],
        "seriesColors": [b[2] for b in BANKS],
        "unit": "십억 원", "vizType": "line",
        "source": (f"금융감독원 전자공시(DART) 열린 재무정보, 4대 "
                   f"은행 개별재무제표의 순이자이익. 분기별, "
                   f"{qs[0]}~{qs[-1]}. 단위: 십억 원."),
        "sourceUrl": SITE,
        "notes": [
            f"{last} 네 은행을 더하면 {tot_last:,.0f}십억 원입니다. "
            f"가장 많은 곳은 {top[0]} {top[1]:,.0f}십억 원입니다.",
            f"{qs[0]}에는 넷을 더해 {tot_first:,.0f}십억 원이었습니다.",
            "이자수익에서 이자비용을 뺀 순이자이익입니다. 전에 이 "
            "차트는 제목이 이자이익인데 값은 이자수익이었습니다. "
            "이자수익은 조달비용을 빼기 전이라 금리가 오르면 함께 "
            "부풀고 은행이 번 돈을 두 배 넘게 과장합니다.",
            "은행 개별재무제표입니다. 지주 연결 기준과 다릅니다. "
            "카드와 증권 등 계열사가 빠집니다.",
            "분기별 석 달치입니다. 누적이 아닙니다. 4분기는 연간에서 "
            "3분기까지 누적을 뺀 값이고, 네 분기를 더하면 연간과 "
            "맞는지 해마다 확인합니다.",
            f"{FIRST}년 이전은 들어 있지 않습니다. 열린 재무정보가 "
            f"그 앞 분기를 주지 않습니다. 옛 계열에는 2008년부터 "
            f"있었지만 출처와 기준을 확인할 수 없어 가져오지 "
            f"않았습니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {CID} {it['title']} {len(qs)}분기 {qs[0]}~{qs[-1]}")
    for nm, s in zip(it["seriesNames"], series):
        print(f"    {nm}: {s[0]:,.0f} -> {s[-1]:,.0f}")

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

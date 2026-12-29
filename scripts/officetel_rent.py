#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한국부동산원 오피스텔 월세(m-0023 m-0024 m-0025).

  python3 scripts/officetel_rent.py            # 미리보기
  python3 scripts/officetel_rent.py --apply

무엇을 담나.
  m-0023  서울 오피스텔 평균 월세와 보증금 추이
  m-0024  권역별 오피스텔 월세, 가장 최근 달
  m-0025  원룸(전용 40제곱미터 이하) 월세 추이, 지역 비교

출처.
  한국부동산원 오피스텔 가격동향조사의 월세가격(KOSIS 표
  DT_08002_06_006A). 항목은 평균월세보증금(T001)과 평균월세가격
  (T002)이고 축은 지역별(A)과 규모별(B)이다. 원자료 단위는 천원
  이라 10으로 나눠 만원으로 적는다.

아파트가 아니라 오피스텔인 이유.
  부동산원이 평균 월세를 금액으로 공표하는 것은 오피스텔 가격동향
  조사다. 주택가격동향조사는 월세를 지수로만 낸다. 금액을 보려면
  오피스텔을 봐야 한다. 오피스텔은 서울 1인 가구의 주된 임차
  유형이지만 다세대와 단독 원룸은 빠져 있다. 비고에 밝힌다.

2024년 1월 단절.
  서울 평균 월세보증금이 2023년 12월 1,583만원에서 2024년 1월
  2,282만원으로 44% 뛴다. 월세도 79.8만원에서 88.9만원으로 11.4%
  뛴다. 한 달 사이에 실제로 그만큼 오른 것으로 보기 어렵고 조사
  표본이 바뀐 결과로 보인다. 다만 부동산원 공표 자료에서 오피스텔
  표본 개편 시점을 확인하지 못했으므로 원인을 단정하지 않고 단절이
  있다는 사실만 적는다. 개편 전후를 이어서 증감률을 내면 안 된다.

검산.
  규모가 작을수록 월세가 싼지, 권역 값이 서울 전체 주변에 모이는지,
  전월 대비 3% 넘게 움직인 달이 2024년 1월 말고 또 있는지를 본다.
"""
import argparse
import collections
import datetime
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

ORG, TBL = "408", "DT_08002_06_006A"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
BREAK = "202401"          # 단절이 난 달

AREA = {                  # 지역 코드 -> 이름
    "0001": "전국", "0002": "수도권", "00020001": "서울",
    "000200010001": "도심권", "000200010002": "동북권",
    "000200010003": "서북권", "000200010004": "서남권",
    "000200010005": "동남권", "00020002": "인천", "00020003": "경기",
    "0003": "지방",
}
SIZE = {"0001": "전체", "0002": "40㎡이하"}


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


def fetch(key):
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do"
         "?method=getList&apiKey=" + key
         + "&itmId=T001+T002+"
         + "&objL1=" + "+".join(AREA) + "+"
         + "&objL2=" + "+".join(SIZE) + "+"
         + "&format=json&jsonVD=Y&prdSe=M&startPrdDe=202001&endPrdDe="
         + datetime.datetime.now(KST).strftime("%Y%m")
         + f"&orgId={ORG}&tblId={TBL}")
    req = urllib.request.Request(u, headers={"User-Agent": "slowfactbook/1.0"})
    with urllib.request.urlopen(req, timeout=150) as r:
        d = json.loads(r.read().decode("utf-8"))
    if isinstance(d, dict):
        raise RuntimeError(f"KOSIS 가 데이터를 주지 않았다 {d}")
    out = collections.defaultdict(dict)
    for r in d:
        v = r.get("DT")
        if v in (None, "", "-"):
            continue
        out[(r["ITM_ID"], r["C1"], r["C2"])][r["PRD_DE"]] = float(v) / 10
    return out


def ym(t):
    return f"{t[:4]}년 {int(t[4:])}월"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    S = fetch(key)
    ts = sorted({t for v in S.values() for t in v})
    last = ts[-1]
    print(f"    받음: {len(S)}계열 {len(ts)}달 {ts[0]}~{last}")

    g = lambda i, ar, sz, t=None: S[(i, ar, sz)].get(t or last)  # noqa: E731

    # ---- 검산 1. 규모가 작을수록 싼가 ---------------------------
    big = g("T002", "00020001", "0001")
    sml = g("T002", "00020001", "0002")
    if not (big and sml and sml < big):
        print(f"  검산 실패: 40㎡이하({sml})가 전체({big})보다 싸지 않다")
        return 1
    print(f"    검산 통과: 서울 40㎡이하 {sml:,.1f}만원 < 전체 "
          f"{big:,.1f}만원")

    # ---- 검산 2. 권역이 서울 전체 주변에 모이는가 ---------------
    kw = [k for k in AREA if k.startswith("000200010")]
    vs = [g("T002", k, "0001") for k in kw]
    if any(v is None for v in vs):
        print(f"  검산 실패: 권역 값이 비어 있다 {list(zip(kw, vs))}")
        return 1
    if not min(vs) <= big <= max(vs):
        print(f"  검산 실패: 서울 전체 {big:,.1f} 가 권역 범위 "
              f"{min(vs):,.1f}~{max(vs):,.1f} 밖이다")
        return 1
    print(f"    검산 통과: 권역 {min(vs):,.1f}~{max(vs):,.1f}만원 안에 "
          f"서울 전체 {big:,.1f}만원이 든다")

    # ---- 검산 3. 단절이 2024년 1월 말고 또 있는가 ---------------
    jump = []
    for i in ("T001", "T002"):
        v = S[(i, "00020001", "0001")]
        for n in range(1, len(ts)):
            p, c = v.get(ts[n - 1]), v.get(ts[n])
            if p and c and abs(c / p - 1) > 0.03:
                jump.append((i, ts[n], round(p, 1), round(c, 1)))
    other = [j for j in jump if j[1] != BREAK]
    for i, t, p, c in jump:
        print(f"    단절 후보: {i} {t} {p:,.1f} -> {c:,.1f} "
              f"({c / p - 1:+.1%})")
    if other:
        print(f"  검산 실패: {BREAK} 말고도 3% 넘게 튄 달이 있다 {other}")
        return 1
    print(f"    검산 통과: 3% 넘게 튄 달은 {BREAK} 뿐이다")

    f0 = f"{ts[0][:4]}년 {int(ts[0][4:])}월"
    f1 = ym(last)
    labels = [f"{t[:4]}-{t[4:]}" for t in ts]
    brk = (f"2024년 1월에 보증금이 한 달 사이 1,583만 원에서 2,282만 "
           f"원으로 44% 뛰었습니다. 실제로 그만큼 오른 것으로 보기 "
           f"어렵고 조사 표본이 바뀐 결과로 보입니다. 부동산원 공표 "
           f"자료에서 오피스텔 표본 개편 시점을 확인하지 못해 원인을 "
           f"단정하지는 않습니다. 2023년 12월 이전과 2024년 1월 "
           f"이후를 이어서 증감률을 내면 안 됩니다.")
    scope = ("부동산원이 월세를 금액으로 공표하는 것은 오피스텔 가격동향 "
             "조사입니다. 주택가격동향조사는 월세를 지수로만 냅니다. "
             "다세대와 단독 원룸은 빠져 있어 서울 원룸 시세 전체로 "
             "읽으면 안 됩니다.")

    out = []

    # ---- m-0023 서울 월세와 보증금 ------------------------------
    rent = [round(S[("T002", "00020001", "0001")].get(t), 1)
            if S[("T002", "00020001", "0001")].get(t) else None for t in ts]
    dep = [round(S[("T001", "00020001", "0001")].get(t))
           if S[("T001", "00020001", "0001")].get(t) else None for t in ts]
    r0 = next(v for v in rent if v)
    out.append({
        "slide": "m-0023", "category": "부동산",
        "title": "서울 오피스텔 월세와 보증금",
        "labels": labels, "series": [rent, dep],
        "seriesNames": ["월세(왼쪽).", "보증금(오른쪽)."],
        "seriesColors": ["#2a5ca8", "#c87d3f"],
        "unit": "만 원", "vizType": "combo",
        "seriesKinds": ["line", "line"], "seriesAxes": [0, 1],
        "source": (f"한국부동산원 오피스텔 가격동향조사 월세가격"
                   f"(KOSIS 표 {TBL}). 서울 전체 규모, 평균월세가격과 "
                   f"평균월세보증금. {f0}~{f1}. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"{f1} 서울 오피스텔 평균 월세는 {rent[-1]:,.1f}만 원, "
            f"보증금은 {dep[-1]:,}만 원입니다.",
            f"조사가 시작된 {f0}에는 월세가 {r0:,.1f}만 원이었습니다.",
            brk,
            "보증금을 뺀 순수 월세입니다. 보증금을 월세로 환산해 더한 "
            "값이 아닙니다. 보증금이 클수록 같은 월세라도 세입자가 "
            "묶어 두는 돈이 많습니다.",
            "축이 둘입니다. 월세는 왼쪽, 보증금은 오른쪽을 읽어야 "
            "합니다.",
            scope,
        ],
        "updated": ymd,
    })

    # ---- m-0024 권역별 ------------------------------------------
    order = ["000200010005", "000200010001", "000200010003",
             "000200010004", "000200010002", "00020002", "00020003",
             "0003"]
    order.sort(key=lambda k: -g("T002", k, "0001"))
    nm = {"000200010001": "서울 도심권", "000200010002": "서울 동북권",
          "000200010003": "서울 서북권", "000200010004": "서울 서남권",
          "000200010005": "서울 동남권", "00020002": "인천",
          "00020003": "경기", "0003": "지방"}
    bars = [round(g("T002", k, "0001"), 1) for k in order]
    out.append({
        "slide": "m-0024", "category": "부동산",
        "title": "권역별 오피스텔 월세",
        "labels": [nm[k] for k in order], "series": [bars],
        "seriesNames": [f"{f1} 평균 월세."],
        "seriesColors": ["#2a5ca8"],
        "unit": "만 원", "vizType": "bar",
        "source": (f"한국부동산원 오피스텔 가격동향조사 월세가격"
                   f"(KOSIS 표 {TBL}). 전체 규모 평균월세가격, "
                   f"{f1}. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"{f1} 기준으로 {nm[order[0]]}이 {bars[0]:,.1f}만 원으로 "
            f"가장 비싸고 {nm[order[-1]]}이 {bars[-1]:,.1f}만 원으로 "
            f"가장 쌉니다. 차이는 {bars[0] - bars[-1]:,.1f}만 원입니다.",
            f"서울 전체 평균은 {big:,.1f}만 원, 경기는 "
            f"{g('T002', '00020003', '0001'):,.1f}만 원, 인천은 "
            f"{g('T002', '00020002', '0001'):,.1f}만 원입니다.",
            "보증금은 따로입니다. 월세가 싼 권역이라고 보증금까지 싼 "
            "것은 아닙니다.",
            "권역은 부동산원 구분입니다. 도심권은 종로와 중구와 용산, "
            "동남권은 강남과 서초와 송파와 강동입니다.",
            scope,
        ],
        "updated": ymd,
    })

    # ---- m-0025 원룸 --------------------------------------------
    reg = [("00020001", "서울", "#2a5ca8"),
           ("00020002", "인천", "#4f8a4a"),
           ("00020003", "경기", "#c87d3f"),
           ("0003", "지방", "#9a9a9a")]
    ser, nms, cls = [], [], []
    for code, name, color in reg:
        v = S[("T002", code, "0002")]
        ser.append([round(v[t], 1) if t in v else None for t in ts])
        nms.append(name + ".")
        cls.append(color)
    sdep = S[("T001", "00020001", "0002")].get(last)
    out.append({
        "slide": "m-0025", "category": "부동산",
        "title": "원룸 월세",
        "labels": labels, "series": ser,
        "seriesNames": nms, "seriesColors": cls,
        "unit": "만 원", "vizType": "line",
        "source": (f"한국부동산원 오피스텔 가격동향조사 월세가격"
                   f"(KOSIS 표 {TBL}). 전용면적 40제곱미터 이하 "
                   f"평균월세가격. {f0}~{f1}. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"{f1} 서울 원룸 오피스텔 평균 월세는 {ser[0][-1]:,.1f}만 "
            f"원입니다. 보증금은 {sdep:,.0f}만 원입니다.",
            f"경기는 {ser[2][-1]:,.1f}만 원, 인천은 {ser[1][-1]:,.1f}만 "
            f"원, 지방은 {ser[3][-1]:,.1f}만 원입니다.",
            "전용면적 40제곱미터 이하를 원룸으로 봤습니다. 부동산원은 "
            "원룸이라는 구분을 따로 두지 않습니다. 40제곱미터는 12평 "
            "남짓이라 분리형 원룸과 작은 투룸까지 섞여 있습니다.",
            brk,
            scope,
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} "
              f"{len(it['labels'])}점 {it['vizType']}")
        for n, s in zip(it["seriesNames"], it["series"]):
            vv = [x for x in s if x is not None]
            print(f"    {n:18s} {vv[0]:,.1f} -> {vv[-1]:,.1f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    for it in out:
        hit = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
        if hit:
            ex = items[hit[0]]
            # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
            # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
            # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
            same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
            if not same and ex.get("title") != it.get("title"):
                print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                      "골라라" % (it["slide"], ex.get("title")))
                return 1
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            items[hit[0]] = {**it, **keep}
        else:
            items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KB부동산 주간 아파트 매매가격 변동률과 매수우위지수.

  python3 scripts/kb_weekly.py            # 미리보기
  python3 scripts/kb_weekly.py --apply

부동산원 주간 차트(apt_seoul_weekly.py, apt_price_weekly.py)와 짝을 이루는 KB 판.
두 기관의 주간 통계는 표본과 조사 방식이 달라 같은 주에도 숫자가 다르다.
기사에서 "부동산원에 이어 KB에서도"라고 쓸 때 나란히 놓고 보려고 만든다.

어디서 받나. 키는 필요 없고 Referer 만 있으면 된다(kbapi_update.py 와 같다).
  bfmstat/weekMnthlyHuseTrnd/priceIndex   주간 매매가격지수. 시도와 KB 권역.
      dataList 는 날짜리스트보다 하나 길다. 마지막 값은 지수가 아니라 끝 주의
      변동률(%)이다. 지수 열에서 잘라 내고 쓴다.
  bfmstat/wthrchat/husePrcIndx            지도 화면 창구. 자치구 끝 주 변동률.
  bfmstat/weekMnthlyHuseTrnd/maktTrnd     메뉴코드 01 매수우위지수, 주간(02).

변동률은 지수에서 직접 계산해 소수 둘째 자리로 반올림한다. KB 발표 변동률과
끝 주를 대조해 0.01%포인트 넘게 어긋나면 아무것도 쓰지 않는다.
"""
import argparse, datetime, json, os, subprocess, sys, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
REF = "https://data.kbland.kr/"
BASE = "https://data-api.kbland.kr/bfmstat/"
URL = "https://data.kbland.kr/kbstats/wmh?tIdx=HT01&tsIdx=weekAptSalePriceInx"
BLUE, RED = "#2a5ca8", "#c0322f"
SRC = "KB부동산 데이터허브 주간 아파트 매매가격지수"


def get(path, q):
    url = BASE + path + "?" + urllib.parse.urlencode(q)
    body = subprocess.run(["curl", "-sS", "--max-time", "120", "-A", UA, "-H", f"Referer: {REF}", url],
                          capture_output=True, text=True, timeout=180).stdout
    return json.loads(body)["dataBody"]["data"]


def lab(d):
    return f"{d[2:4]}.{d[4:6]}.{d[6:8]}"


def kday(d):
    return f"{int(d[:4])}년 {int(d[4:6])}월 {int(d[6:8])}일"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    d = get("weekMnthlyHuseTrnd/priceIndex",
            {"매물종별구분": "01", "매매전세코드": "01", "월간주간구분코드": "02", "기간": "99"})
    D = d["날짜리스트"]
    R = {x["지역명"]: x["dataList"] for x in d["데이터리스트"]}
    for k in ("서울", "강남11개구", "강북14개구"):
        if k not in R or len(R[k]) != len(D) + 1:
            print(f"  {k}: 응답 모양이 예상과 다르다. 쓰지 않는다."); return 0

    def rates(nm):
        s, out = R[nm][:len(D)], []
        for i in range(1, len(D)):
            out.append(None if not s[i] or not s[i - 1] else round((s[i] / s[i - 1] - 1) * 100, 2))
        return out
    rt = {k: rates(k) for k in ("서울", "강남11개구", "강북14개구")}
    for k in rt:
        pub = round(R[k][-1], 2)
        if rt[k][-1] is None or abs(rt[k][-1] - pub) > 0.011:
            print(f"  {k}: 계산 {rt[k][-1]} 과 발표 {pub} 가 어긋난다. 쓰지 않는다."); return 0
    last = D[-1]
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    # 1. 서울 주간 변동률(최근 2년, 부동산원 차트와 같은 출발점)
    i0 = next(i for i, x in enumerate(D) if x >= "20241209")
    labs = [lab(x) for x in D[i0:]]
    ser = rt["서울"][i0 - 1:]
    # 연속 상승 세기
    n, stop = 0, None
    for x, v in zip(reversed(D[1:-1]), reversed(rt["서울"][:-1])):
        if v is not None and v > 0:
            n += 1
        else:
            stop = (x, v); break
    up = sum(1 for v in ser if v and v > 0); dn = sum(1 for v in ser if v is not None and v < 0)
    it1 = {
        "slide": "manual-kb-seoul-weekly", "category": "부동산",
        "title": "서울 아파트값 주간 변동률(KB)",
        "labels": labs, "series": [ser], "seriesNames": ["전주 대비"],
        "signColors": {"plus": BLUE, "minus": RED}, "unit": "%", "vizType": "column",
        "source": f"{SRC}의 전주 대비 변동률. 서울, {labs[0]}~{labs[-1]}. 단위: %.",
        "sourceUrl": URL,
        "notes": [
            f"끝 주({kday(last)}) 값은 {ser[-1]:+.2f}%입니다.",
            (f"{kday(stop[0])} 보합({stop[1]:.2f}%) 뒤 {n}주 연속 올랐습니다."
             if stop and ser[-1] < 0 else f"직전까지 {n}주 연속 올랐습니다."),
            "오른 주는 파랑, 내린 주는 빨강입니다.",
            "한국부동산원 주간 통계와는 표본과 조사 방식이 달라 같은 주에도 숫자가 다릅니다. "
            "'서울 아파트값 주간 변동률'(부동산원)과 나란히 보면 됩니다.",
            "설 연휴 주에는 조사를 쉬어 두 주치가 한 칸에 담깁니다.",
        ],
        "updated": ymd,
    }

    # 2. 강남11개구와 강북14개구 주간 변동률(2021년부터, 선)
    j0 = next(i for i, x in enumerate(D) if x >= "20210104")
    it2 = {
        "slide": "manual-kb-zone-weekly", "category": "부동산",
        "title": "강남11개구와 강북14개구 주간 변동률(KB)",
        "labels": [lab(x) for x in D[j0:]],
        "series": [rt["강남11개구"][j0 - 1:], rt["강북14개구"][j0 - 1:]],
        "seriesNames": ["강남11개구.", "강북14개구."],
        "unit": "%", "vizType": "line",
        "source": f"{SRC}의 전주 대비 변동률. KB 권역 구분, {lab(D[j0])}~{lab(last)}. 단위: %.",
        "sourceUrl": URL,
        "notes": [
            f"끝 주({kday(last)}) 강남11개구 {rt['강남11개구'][-1]:+.2f}%, 강북14개구 {rt['강북14개구'][-1]:+.2f}%입니다.",
            "KB의 강남11개구는 강남, 서초, 송파, 강동, 동작, 관악, 영등포, 양천, 강서, 구로, 금천구입니다. "
            "부동산원의 강남지역과 범위는 같지만 표본이 다릅니다.",
            "두 권역이 언제 갈라지는지 보려고 선으로 겹쳤습니다.",
        ],
        "updated": ymd,
    }

    # 3. 자치구별 끝 주 변동률
    m = get("wthrchat/husePrcIndx", {"월간주간구분코드": "02", "조회시작일자": last, "조회종료일자": last,
                                     "매물종별구분": "01", "매매전세코드": "01", "레벨": "2",
                                     "법정동코드": "1100000000", "면적크기코드": "00", "단위구분코드": "01"})
    rows = [r for r in m["depth1"] if str(r.get("통계기준년월일시", ""))[:8] == last and r.get("변동률") is not None]
    it3 = None
    if len(rows) == 25:
        rows.sort(key=lambda r: r["변동률"])
        g = [(r["지역명"], round(r["변동률"], 2)) for r in rows]
        neg = [k for k, v in g if v < 0]
        it3 = {
            "slide": "manual-kb-gu-weekly", "category": "부동산",
            "title": "서울 자치구별 아파트값 주간 변동률(KB)",
            "labels": [k for k, _ in g], "series": [[v for _, v in g]], "seriesNames": [kday(last)],
            "signColors": {"plus": BLUE, "minus": RED}, "unit": "%", "vizType": "bar",
            "source": f"{SRC}. 자치구별 전주 대비 변동률, {kday(last)} 기준. 단위: %.",
            "sourceUrl": URL,
            "notes": [
                f"{kday(last)} 기준입니다. 내린 곳이 {len(neg)}곳이고 가장 많이 내린 곳은 {g[0][0]} {g[0][1]:+.2f}%, "
                f"가장 많이 오른 곳은 {g[-1][0]} {g[-1][1]:+.2f}%입니다.",
                "내린 곳은 " + ", ".join(neg) + "입니다." if neg else "내린 곳이 없습니다.",
                "한 주치 숫자라 다음 주에 뒤집힐 수 있습니다.",
            ],
            "updated": ymd,
        }
    else:
        print(f"  자치구 응답이 {len(rows)}곳이다. 자치구 차트는 건너뛴다.")

    # 4. 매수우위지수
    t = get("weekMnthlyHuseTrnd/maktTrnd", {"메뉴코드": "01", "월간주간구분코드": "02"})
    T = {}
    for r in t["데이터리스트"]:
        if r["지역명"] in ("서울", "강남11개구", "강북14개구"):
            T[r["지역명"]] = {str(x["기준날짜"])[:8]: x.get("매수우위지수") for x in r["dataList"] if isinstance(x, dict)}
    ds = sorted(x for x in T.get("서울", {}) if x >= "20210104")
    it4 = None
    if ds and ds[-1] == last:
        S = [[None if T[k].get(x) is None else round(T[k][x], 1) for x in ds] for k in ("서울", "강남11개구", "강북14개구")]
        it4 = {
            "slide": "manual-kb-buyer-index", "category": "부동산",
            "title": "서울 아파트 매수우위지수(KB)",
            "labels": [lab(x) for x in ds], "series": S,
            "seriesNames": ["서울.", "강남11개구.", "강북14개구."],
            "unit": "", "vizType": "line",
            "source": (f"KB부동산 데이터허브 주간 매수우위지수. {lab(ds[0])}~{lab(ds[-1])}. "
                       "100을 넘으면 매수자가 많고 밑돌면 매도자가 많다는 뜻."),
            "sourceUrl": URL,
            "notes": [
                f"끝 주({kday(last)}) 서울 {S[0][-1]}, 강남11개구 {S[1][-1]}, 강북14개구 {S[2][-1]}입니다.",
                "중개업소에 매수자와 매도자 가운데 어느 쪽이 많은지 물어 만든 지수입니다. "
                "100에서 '매도자 많음' 비중을 빼고 '매수자 많음' 비중을 더합니다.",
            ],
            "updated": ymd,
        }
    else:
        print("  매수우위지수 끝 주가 가격지수와 다르다. 건너뛴다.")

    items = [it1, it2] + [x for x in (it3, it4) if x]
    for it in items:
        print(f"  {it['slide']}: {len(it['labels'])}칸 {it['labels'][0]}~{it['labels'][-1]}")
        print("    " + it["notes"][0])
    print(f"  최근 2년 오른 주 {up}, 내린 주 {dn}. 연속 상승 {n}주(멈춘 주 {stop}).")
    if not a.apply:
        print("\n  (--apply 를 붙이면 manual.json 에 씁니다)"); return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in items:
        pv = idx.get(it["slide"])
        if pv:
            keep = {k: pv[k] for k in ("id",) if k in pv}
            pv.clear(); pv.update(it); pv.update(keep)
        else:
            doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1); fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> manual.json 에 {len(items)}개 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

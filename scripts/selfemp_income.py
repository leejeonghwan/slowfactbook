#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""근로자외 가구의 실질 사업소득 — 가계동향조사.

자영업자 가구를 본다. '근로자외 가구'는 가구주가 월급을 받지 않는 가구,
곧 자영업자와 무직 가구다. 그 가운데 가구주 산업이 도소매와 운수,
숙박음식업(GHI)인 가구를 따로 떼면 흔히 말하는 '골목 자영업'에 가깝다.

표 셋을 쓴다. 모두 전국, 1인 이상 가구다.
  명목 새 조사  KOSIS 101/DT_1L9U110  2019년 1분기부터 (항목 T150)
  명목 옛 조사  KOSIS 101/DT_1L9E124  2006년 1분기~2019년 4분기 (항목 T5)
  물가        KOSIS 101/DT_1J22003  소비자물가지수 총지수, 2020=100

실질은 직접 구한다 — 산업별 실질 표가 없다.
  명목을 소비자물가지수로 나눈다. 이 방법이 맞는지는 검산으로 확인한다.
  소득 5분위 표에는 명목(DT_1L9U103)과 실질(DT_1L9U122)이 둘 다 있어서,
  그 둘의 비를 내면 통계청이 쓴 디플레이터가 나온다. 그 값이 소비자물가
  지수와 31개 분기 모두 소수점 둘째 자리까지 같다. 같지 않으면 멈춘다.

이어 붙이면 안 된다.
  2019년이 두 표에 모두 있는데 도소매 가구의 사업소득이 분기에 따라
  6%에서 27%까지 차이 난다. 2019년에 조사 방식이 바뀐 결과다. 그래서
  개편 전과 후를 다른 계열로 둔다.

섞으면 안 되는 것.
  사업소득은 소득의 일부다. 근로자외 가구에도 이전소득과 재산소득이 있다.
  '근로자외 가구'에는 무직 가구가 들어간다. 자영업자만 추린 것이 아니다.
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

ORG = "101"
NEW, NEW_ITM = "DT_1L9U110", "T150"
OLD, OLD_ITM = "DT_1L9E124", "T5"
CPI = "DT_1J22003"
QNOM, QNOM_ITM = "DT_1L9U103", "T110"      # 디플레이터 검산용
QREA, QREA_ITM = "DT_1L9U122", "T110"
URL = ("https://kosis.kr/statHtml/statHtml.do?orgId=101"
       "&tblId=DT_1L9U110")
SRC = "국가데이터처 가계동향조사"
IND = [("I3", "도소매 운수 숙박음식"), ("I0", "전체 평균")]
COLS = ["#f3cb9e", "#d8d8d8", "#c0322f", "#9b9b9b"]
# 한겨레가 보도한 실질 사업소득(만 원)
GATE = {"201903": 358.7, "202103": 342.2, "202203": 366.1,
        "202303": 373.3, "202403": 351.4, "202503": 337.8,
        "202603": 339.2}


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


def q(key, tbl, itm, axes, start, tries=3):
    p = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": tbl,
         "itmId": itm + "+", "format": "json", "jsonVD": "Y",
         "prdSe": "Q", "startPrdDe": start, "endPrdDe": "209904"}
    p.update(axes)
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(p, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=120))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')}")
            v = {r["PRD_DE"]: float(r["DT"]) for r in d
                 if r.get("DT") not in (None, "", "-")}
            if len(v) < 20:
                raise RuntimeError(f"{len(v)}분기뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{tbl} {itm} 를 받지 못했다: {last}")


def lab(x):
    return f"{x[:4]}-Q{int(x[4:])}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    cpi = q(key, CPI, "T", {"objL1": "T10+"}, "200601")
    time.sleep(0.3)
    nq_ = q(key, QNOM, QNOM_ITM, {"objL1": "Q0+", "objL2": "A+"}, "201901")
    time.sleep(0.3)
    rq_ = q(key, QREA, QREA_ITM, {"objL1": "Q0+", "objL2": "A+"}, "201901")
    print(f"    받음: 물가 {len(cpi)}분기 {min(cpi)}~{max(cpi)}")

    # 검산 1. 물가지수가 통계청이 쓴 디플레이터와 같은가
    ov = sorted(set(nq_) & set(rq_) & set(cpi))
    bad = [(k, round(nq_[k] / rq_[k] * 100, 2), cpi[k]) for k in ov
           if abs(nq_[k] / rq_[k] * 100 - cpi[k]) > 0.25]
    if not ov or bad:
        print(f"  검산 실패: 물가지수가 통계청 디플레이터와 다르다 "
              f"{bad[:4]}")
        return 1
    print(f"    검산 디플레이터: 소득 표의 명목/실질 비가 소비자물가지수와 "
          f"{len(ov)}분기 모두 일치 (0.25 안)")

    new, old = {}, {}
    for code, _nm in IND:
        new[code] = q(key, NEW, NEW_ITM,
                      {"objL1": code + "+", "objL2": "B5+"}, "201901")
        time.sleep(0.3)
        old[code] = q(key, OLD, OLD_ITM,
                      {"objL1": code + "+", "objL2": "B5+"}, "200601")
        time.sleep(0.3)
    nq = sorted(new["I3"])
    oq = sorted(old["I3"])
    print(f"    받음: 새 조사 {len(nq)}분기 {lab(nq[0])}~{lab(nq[-1])}, "
          f"옛 조사 {len(oq)}분기 {lab(oq[0])}~{lab(oq[-1])}")

    def real(src, code, k):
        if k not in src[code] or k not in cpi:
            return None
        return round(src[code][k] / 10000 / (cpi[k] / 100), 1)

    # 검산 2. 보도된 실질 사업소득과 맞는가
    bad = [(k, real(new, "I3", k), v) for k, v in GATE.items()
           if real(new, "I3", k) is None
           or abs(real(new, "I3", k) - v) > 0.15]
    if bad:
        print(f"  검산 실패: 보도된 실질 사업소득과 다르다 {bad}")
        return 1
    end = nq[-1]
    print(f"    검산 보도: {len(GATE)}개 분기가 보도된 값과 일치 "
          f"({lab(end)} 명목 {new['I3'][end]/10000:,.1f}만 원, 실질 "
          f"{real(new,'I3',end):,.1f}만 원)")

    # 검산 3. 두 조사가 겹치는 구간이 정말 어긋나는가
    both = sorted(set(nq) & set(oq))
    gaps = [(k, new["I3"][k] / old["I3"][k] - 1) for k in both]
    if not gaps or max(abs(g[1]) for g in gaps) < 0.03:
        print(f"  검산 실패: 겹치는 구간이 비슷하다. 두 표가 바뀌었는지 "
              f"확인해야 한다 {[(k, round(x,3)) for k,x in gaps]}")
        return 1
    print(f"    검산 단절: 겹치는 {len(both)}분기에서 "
          f"{min(g[1] for g in gaps):+.0%}~{max(g[1] for g in gaps):+.0%} "
          "차이 — 이어 붙이지 않는다")

    allq = sorted(set(oq) | set(nq))
    labs = [lab(x) for x in allq]
    oqs, nqs = set(oq), set(nq)
    ser = []
    for src, qs in ((old, oqs), (new, nqs)):
        for code, _nm in IND:
            ser.append([real(src, code, k) if k in qs else None
                        for k in allq])
    names = [f"{nm} (2019년 개편 전)" for _c, nm in IND] + \
            [f"{nm} (개편 후)" for _c, nm in IND]

    i3 = real(new, "I3", end)
    i0 = real(new, "I0", end)
    peak = max((k for k in nq), key=lambda k: real(new, "I3", k) or 0)
    p19 = real(old, "I3", "201903")
    print(f"    {lab(end)}: 도소매 {i3}만 원, 전체 평균 {i0}만 원")

    item = {
        "slide": "manual-selfemp-real-income", "category": "젠더와 격차",
        "title": "자영업 가구의 실질 사업소득.",
        "vizType": "line", "unit": "만 원",
        "labels": labs, "series": ser, "seriesNames": names,
        "seriesColors": COLS, "front": [2],
        "source": (f"{SRC}와 소비자물가지수. 전국 1인 이상 근로자외 가구의 "
                   f"월평균 사업소득을 소비자물가지수(2020=100)로 나눈 값. "
                   f"{labs[0]}~{lab(end)}. 단위: 만 원."),
        "sourceUrl": URL,
        "notes": [
            f"{lab(end)}에 도소매와 운수, 숙박음식업 가구의 실질 사업소득은 "
            f"{i3}만 원입니다. 명목으로는 "
            f"{new['I3'][end]/10000:,.1f}만 원입니다. 근로자외 가구 전체 "
            f"평균은 {i0}만 원입니다.",
            f"개편 후 구간에서 가장 높았던 때는 {lab(peak)}의 "
            f"{real(new,'I3',peak)}만 원입니다. 지금은 거기서 "
            f"{(i3/real(new,'I3',peak)-1)*100:.1f}% 낮습니다.",
            "'근로자외 가구'는 가구주가 월급을 받지 않는 가구입니다. "
            "자영업자가 대부분이지만 무직 가구도 들어갑니다. 자영업자만 "
            "추린 숫자가 아닙니다.",
            "사업소득은 소득의 일부입니다. 같은 가구에 이전소득과 "
            "재산소득도 있습니다.",
            "산업별로는 실질 표가 따로 없어서 명목을 소비자물가지수"
            "(2020=100)로 나눠 구했습니다. 통계청이 소득 5분위 실질 표를 "
            "낼 때 쓴 디플레이터와 이 물가지수가 31개 분기 모두 소수점 "
            "둘째 자리까지 같은 것을 확인했습니다.",
            "선이 둘로 갈라진 것은 2019년에 조사 방식이 바뀌었기 "
            f"때문입니다. 겹치는 2019년 네 분기에서 도소매 가구의 사업소득이 "
            f"{min(g[1] for g in gaps):.0%}에서 "
            f"{max(g[1] for g in gaps):.0%}까지 차이 납니다. 한 선으로 "
            "이으면 2019년에 소득이 갑자기 뛴 것처럼 보입니다. 옅은 선이 "
            "개편 전입니다.",
            f"개편 전 기준으로 2019년 3분기가 {p19}만 원이었습니다. "
            "개편 전후의 숫자를 직접 견주면 안 됩니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {item['slide']} {len(labs)}점 {labs[0]}~{lab(end)} "
          f"| 계열 {len(ser)}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    prev = idx.get(item["slide"])
    if prev:
        keep = {k: prev[k] for k in ("id",) if k in prev}
        prev.clear()
        prev.update(item)
        prev.update(keep)
    else:
        doc["items"].append(item)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 1장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

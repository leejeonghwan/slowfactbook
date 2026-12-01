#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""65세 이상 고용률 — 한국 추이와 나라 비교.

  python3 scripts/elderly_jobs.py            # 미리보기
  python3 scripts/elderly_jobs.py --apply

네 장을 만든다.
  manual-elderly-emp-kr      한국 65세 이상 고용률, 2000년부터
  manual-elderly-emp-oecd    OECD 38국 비교, 가장 최근 해
  manual-elderly-emp-cmp     한국과 OECD 평균, 일본 추이
  manual-elderly-emp-age     65~69세, 70~74세, 75세 이상

어디서 가져왔는가.
  한국   국가데이터처 경제활동인구조사 연령계층별 고용률
         (KOSIS 101/DT_1DA7012S). itmId T90 이 고용률이고 연령 코드는
         602(65세 이상), 912(65~69세), 701(70~74세), 702(75세 이상)다.
         65세 이상은 2000년부터, 나머지 셋은 2014년부터 있다.
  나라   OECD SDMX. 데이터플로우 OECD.ELS.SAE,DSD_LFS@DF_LFS_INDIC.
         키는 REF_AREA.MEASURE.UNIT_MEASURE.SEX.AGE.LABOUR_FORCE_STATUS
         순서이고 EMP_RATIO, PT_POP_SUB, _T, Y_GE65 를 쓴다.
         OECD_REP 이 38개 회원국 단순평균이다.

두 원천을 맞춰 보는 이유.
  KOSIS 와 OECD 는 집계 기관이 다르다. 그런데 한국의 65세 이상 고용률은
  2025년 KOSIS 39.5, OECD 39.455 로 같다. 소수점 한 자리에서 맞는 것을
  검산으로 걸어 둔다. 어느 한쪽이 기준을 바꾸면 여기서 걸린다.

  OECD_REP 이 정말 38국 단순평균인지도 매번 다시 계산해 맞춰 본다.
  2025년은 받은 38국을 단순평균하면 14.12 로 OECD_REP 14.118 과 같다.
  OECD 는 OECD(16.477) 라는 다른 집계도 같이 내는데 그건 인구 가중이라
  섞으면 안 된다. 신문 기사에 실리는 'OECD 평균'은 OECD_REP 쪽이다.

섞으면 안 되는 것.
  c0029(연령대별 고용률)의 막내 칸은 '60세 이상'이고 c0043 은 '60~69세'다.
  65세 이상과 다른 구간이라 숫자를 옮겨 쓰면 안 된다. 기존 OECD 비교
  차트(c0148, c0149, c1681)는 남녀를 갈라 여러 연령대를 한 시점만 담은
  것이라 이 넷과 쓰임이 다르다.
"""
import argparse
import csv
import datetime
import io
import json
import os
import subprocess
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

ORG, TBL = "101", "DT_1DA7012S"
KURL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
OURL = "https://sdmx.oecd.org/public/rest/data/OECD.ELS.SAE,DSD_LFS@DF_LFS_INDIC"
OSRC = ("OECD 노동력조사(SDMX DSD_LFS@DF_LFS_INDIC, EMP_RATIO, "
        "Y_GE65, 남녀 계)")
RED, BLUE, GREY = "#c0322f", "#2a5ca8", "#6e6e6e"

AGES = {"602": "65세 이상", "912": "65~69세",
        "701": "70~74세", "702": "75세 이상"}
# OECD 38개 회원국. 표기는 팩트북의 기존 나라 비교 차트를 따른다.
MEMBERS = {
    "AUS": "오스트레일리아", "AUT": "오스트리아", "BEL": "벨기에",
    "CAN": "캐나다", "CHL": "칠레", "COL": "콜롬비아",
    "CRI": "코스타리카", "CZE": "체코", "DNK": "덴마크",
    "EST": "에스토니아", "FIN": "핀란드", "FRA": "프랑스",
    "DEU": "독일", "GRC": "그리스", "HUN": "헝가리",
    "ISL": "아이슬란드", "IRL": "아일랜드", "ISR": "이스라엘",
    "ITA": "이탈리아", "JPN": "일본", "KOR": "대한민국",
    "LVA": "라트비아", "LTU": "리투아니아", "LUX": "룩셈부르크",
    "MEX": "멕시코", "NLD": "네덜란드", "NZL": "뉴질랜드",
    "NOR": "노르웨이", "POL": "폴란드", "PRT": "포르투갈",
    "SVK": "슬로바키아", "SVN": "슬로베니아", "ESP": "스페인",
    "SWE": "스웨덴", "CHE": "스위스", "TUR": "튀르키예",
    "GBR": "영국", "USA": "미국",
}
AVG = "OECD_REP"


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


def kosis(key, age, tries=3):
    p = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": TBL,
         "itmId": "T90+", "objL1": "0+", "objL2": age + "+",
         "format": "json", "jsonVD": "Y", "prdSe": "Y",
         "startPrdDe": "1990", "endPrdDe": "2030"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(p, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')}")
            v = {r["PRD_DE"]: float(r["DT"]) for r in d
                 if r.get("DT") not in (None, "", "-")}
            if len(v) < 10:
                raise RuntimeError(f"{len(v)}해뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{TBL} 연령 {age} 를 받지 못했다: {last}")


def oecd(tries=3):
    """{지역코드: {연도: 고용률}}. urllib 이 막히는 자리라 curl 로 받는다."""
    key = ("+".join(sorted(MEMBERS) + [AVG])
           + ".EMP_RATIO.PT_POP_SUB._T.Y_GE65.")
    u = f"{OURL}/{key}?startPeriod=2000&endPeriod=2030"
    last = None
    for i in range(tries):
        try:
            r = subprocess.run(
                ["curl", "-sS", "--max-time", "90", "--max-filesize",
                 "20000000", "-H",
                 "Accept: application/vnd.sdmx.data+csv; version=1.0.0",
                 u], capture_output=True, text=True, timeout=120)
            rows = list(csv.DictReader(io.StringIO(r.stdout)))
            if len(rows) < 100:
                raise RuntimeError(f"{len(rows)}행뿐이다 "
                                   f"({r.stdout[:80]})")
            out = {}
            for x in rows:
                try:
                    out.setdefault(x["REF_AREA"], {})[x["TIME_PERIOD"]] \
                        = float(x["OBS_VALUE"])
                except (KeyError, TypeError, ValueError):
                    continue
            return out
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"OECD 를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    kr = {c: kosis(key, c) for c in AGES}
    for c, nm in AGES.items():
        ks = sorted(kr[c])
        print(f"    KOSIS {nm}: {len(ks)}해 {ks[0]}~{ks[-1]} "
              f"(끝해 {kr[c][ks[-1]]})")
    oe = oecd()
    print(f"    OECD: {len(oe)}개 지역")

    # ---- 검산 1. 연령이 높을수록 고용률이 낮아야 한다 -------------
    both = sorted(set(kr["912"]) & set(kr["701"]) & set(kr["702"]))
    bad = [y for y in both
           if not kr["912"][y] > kr["701"][y] > kr["702"][y]]
    if bad:
        print(f"  검산 실패: 연령 순서가 어긋난 해 {bad}")
        return 1
    # 65세 이상은 65~69세와 75세 이상 사이에 있어야 한다
    bad = [y for y in both
           if not kr["702"][y] < kr["602"][y] < kr["912"][y]]
    if bad:
        print(f"  검산 실패: 65세 이상이 구간 밖 {bad}")
        return 1
    print(f"    검산 통과: {len(both)}해 모두 "
          f"65~69세 > 70~74세 > 75세 이상, 65세 이상이 그 사이")

    # ---- 검산 2. KOSIS 와 OECD 의 한국 값이 맞는가 ---------------
    kyears = sorted(set(kr["602"]) & set(oe.get("KOR", {})))
    if len(kyears) < 15:
        print(f"  검산 실패: 두 원천이 겹치는 해가 {len(kyears)}해뿐이다")
        return 1
    gaps = [(y, kr["602"][y], round(oe["KOR"][y], 2))
            for y in kyears if abs(kr["602"][y] - oe["KOR"][y]) > 0.12]
    if len(gaps) > len(kyears) * 0.15:
        print(f"  검산 실패: 한국 값이 어긋난 해 {len(gaps)}/{len(kyears)}"
              f" {gaps[:6]}")
        return 1
    print(f"    검산 통과: KOSIS 와 OECD 의 한국 값이 겹치는 "
          f"{len(kyears)}해 중 {len(kyears) - len(gaps)}해 일치"
          + (f", 어긋남 {gaps}" if gaps else ""))

    # ---- 검산 3. OECD_REP 이 38국 단순평균인가 -------------------
    last = max(y for y in oe.get(AVG, {}))
    have = [c for c in MEMBERS if last in oe.get(c, {})]
    if len(have) < 38:
        print(f"  검산 실패: {last}년에 38국 중 {len(have)}국뿐이다 "
              f"(없는 나라 {[c for c in MEMBERS if c not in have]})")
        return 1
    mean = sum(oe[c][last] for c in have) / len(have)
    if abs(mean - oe[AVG][last]) > 0.05:
        print(f"  검산 실패: {last}년 단순평균 {mean:.3f} 과 "
              f"OECD_REP {oe[AVG][last]:.3f} 이 다르다")
        return 1
    print(f"    검산 통과: {last}년 38국 단순평균 {mean:.2f} == "
          f"OECD_REP {oe[AVG][last]:.2f}")

    out = []

    # ---- 1. 한국 추이 ---------------------------------------------
    ys = sorted(kr["602"])
    v0, v1 = kr["602"][ys[0]], kr["602"][ys[-1]]
    out.append({
        "slide": "manual-elderly-emp-kr", "category": "노동",
        "title": "65세 이상 고용률",
        "labels": ys, "series": [[kr["602"][y] for y in ys]],
        "seriesNames": ["65세 이상 고용률"],
        "seriesColors": [BLUE],
        "unit": "%", "vizType": "line",
        "source": (f"국가데이터처 경제활동인구조사 연령계층별 고용률"
                   f"(KOSIS {ORG}/{TBL}). 65세 이상, 연평균, "
                   f"{ys[0]}~{ys[-1]}. 단위: %."),
        "sourceUrl": KURL,
        "notes": [
            f"{ys[-1]}년 65세 이상 고용률은 {v1}% 입니다. "
            f"{ys[0]}년 {v0}% 에서 {v1 - v0:+.1f}%p 올랐습니다.",
            "고용률은 그 연령의 인구 가운데 취업자 비율입니다. 취업자는 "
            "조사 기간에 수입을 목적으로 한 시간 이상 일한 사람이라 "
            "짧은 시간 일하는 노인 일자리도 모두 들어갑니다. 그래서 "
            "고용률이 높다는 것이 일자리의 질을 말해 주지는 않습니다.",
            "올라간 이유를 하나로 돌릴 수 없습니다. 연금이 모자라 계속 "
            "일해야 하는 사정과 정부의 노인 일자리 사업, 그리고 더 "
            "건강하고 교육 수준이 높은 세대가 65세로 들어오는 효과가 "
            "겹쳐 있습니다. 이 차트로는 어느 쪽이 얼마나 작용했는지 "
            "가를 수 없습니다.",
            "65세 이상 안에서도 차이가 큽니다. 같은 해 65~69세와 "
            "75세 이상을 갈라 본 차트가 따로 있습니다.",
            "연령대별 고용률 차트(c0029)의 막내 칸은 '60세 이상'이고 "
            "여기와 구간이 다릅니다. 두 숫자를 섞어 읽으면 안 됩니다.",
        ],
        "updated": ymd,
    })

    # ---- 2. 나라 비교 ---------------------------------------------
    order = sorted(have, key=lambda c: -oe[c][last])
    labs = [MEMBERS[c] for c in order]
    vals = [round(oe[c][last], 1) for c in order]
    # OECD 평균을 제자리에 끼운다
    pos = sum(1 for c in order if oe[c][last] > oe[AVG][last])
    labs.insert(pos, "OECD 평균")
    vals.insert(pos, round(oe[AVG][last], 1))
    top = MEMBERS[order[0]]
    second = MEMBERS[order[1]]
    out.append({
        "slide": "manual-elderly-emp-oecd", "category": "노동",
        "title": "65세 이상 고용률, 나라 비교",
        "labels": labs, "series": [vals],
        "seriesNames": ["65세 이상 고용률"],
        "labelColors": {"대한민국": RED, "OECD 평균": GREY},
        "unit": "%", "vizType": "bar",
        "source": (f"{OSRC}. OECD 38개 회원국, {last}년. "
                   f"OECD 평균은 38국 단순평균(OECD_REP). 단위: %."),
        "sourceUrl": "https://data-explorer.oecd.org/",
        "notes": [
            f"{last}년 한국의 65세 이상 고용률은 "
            f"{oe['KOR'][last]:.1f}% 로 OECD 38개 회원국 가운데 "
            f"가장 높습니다. 2위 {second}"
            f"({oe[order[1]][last]:.1f}%)보다 "
            f"{oe['KOR'][last] - oe[order[1]][last]:.1f}%p 높고 "
            f"38국 평균({oe[AVG][last]:.1f}%)의 "
            f"{oe['KOR'][last] / oe[AVG][last]:.1f}배입니다.",
            f"가장 낮은 쪽은 {MEMBERS[order[-1]]}"
            f"({oe[order[-1]][last]:.1f}%)입니다. 한국과 "
            f"{oe['KOR'][last] - oe[order[-1]][last]:.1f}%p 차이입니다.",
            "고용률이 높은 것을 좋게도 나쁘게도 읽을 수 있습니다. "
            "일할 기회가 열려 있다는 뜻이기도 하고, 연금으로 생활이 "
            "되지 않아 계속 일해야 한다는 뜻이기도 합니다. 이 차트는 "
            "어느 쪽인지 말해 주지 않습니다.",
            "OECD 평균은 38개 회원국의 단순평균입니다. OECD 는 인구로 "
            "가중한 다른 평균도 함께 내는데 그 값은 더 높습니다. 두 "
            "평균을 섞으면 안 됩니다.",
            "나라마다 정년과 연금 수급 개시 나이가 다릅니다. 같은 "
            "65세라도 제도상 의미가 달라서 고용률만으로 견주는 데는 "
            "한계가 있습니다.",
        ],
        "updated": ymd,
    })

    # ---- 3. 한국과 OECD 평균, 일본 --------------------------------
    cys = sorted(set(oe["KOR"]) & set(oe["JPN"]) & set(oe[AVG]))
    out.append({
        "slide": "manual-elderly-emp-cmp", "category": "노동",
        "title": "65세 이상 고용률, 한국과 OECD 평균",
        "labels": cys,
        "series": [[round(oe["KOR"][y], 1) for y in cys],
                   [round(oe["JPN"][y], 1) for y in cys],
                   [round(oe[AVG][y], 1) for y in cys]],
        "seriesNames": ["대한민국", "일본", "OECD 평균"],
        "seriesColors": [BLUE, RED, GREY],
        "unit": "%", "vizType": "line",
        "source": (f"{OSRC}. 대한민국과 일본, OECD 38국 단순평균"
                   f"(OECD_REP), {cys[0]}~{cys[-1]}. 단위: %."),
        "sourceUrl": "https://data-explorer.oecd.org/",
        "notes": [
            f"{cys[-1]}년 한국 {oe['KOR'][cys[-1]]:.1f}%, 일본 "
            f"{oe['JPN'][cys[-1]]:.1f}%, OECD 평균 "
            f"{oe[AVG][cys[-1]]:.1f}% 입니다. "
            f"{cys[0]}년에는 한국 {oe['KOR'][cys[0]]:.1f}%, 일본 "
            f"{oe['JPN'][cys[0]]:.1f}%, 평균 "
            f"{oe[AVG][cys[0]]:.1f}% 였습니다.",
            "OECD 평균은 이 기간에 거의 움직이지 않습니다. 한국만 "
            "두드러지게 올라가는 모양입니다.",
            "일본을 함께 둔 것은 고령화가 먼저 진행된 나라여서입니다. "
            "일본도 올랐지만 한국의 기울기가 더 급합니다.",
            "OECD 평균은 38개 회원국 단순평균입니다. 회원국이 늘어난 "
            "해가 있어 평균을 내는 나라 묶음이 전 구간에서 같지는 "
            "않습니다.",
            "같은 나라 안에서도 65세 이상은 묶음이 넓습니다. 65~69세와 "
            "75세 이상의 차이가 커서 평균 하나로 읽으면 안 됩니다.",
        ],
        "updated": ymd,
    })

    # ---- 4. 연령을 나눈 고령자 고용률 -----------------------------
    ays = sorted(set(kr["912"]) & set(kr["701"]) & set(kr["702"]))
    out.append({
        "slide": "manual-elderly-emp-age", "category": "노동",
        "title": "연령을 나눈 고령자 고용률",
        "labels": ays,
        "series": [[kr["912"][y] for y in ays],
                   [kr["701"][y] for y in ays],
                   [kr["702"][y] for y in ays]],
        "seriesNames": ["65~69세", "70~74세", "75세 이상"],
        "unit": "%", "vizType": "line",
        "source": (f"국가데이터처 경제활동인구조사 연령계층별 고용률"
                   f"(KOSIS {ORG}/{TBL}). 연평균, {ays[0]}~{ays[-1]}. "
                   f"단위: %."),
        "sourceUrl": KURL,
        "notes": [
            f"{ays[-1]}년 65~69세는 {kr['912'][ays[-1]]}%, 70~74세는 "
            f"{kr['701'][ays[-1]]}%, 75세 이상은 "
            f"{kr['702'][ays[-1]]}% 입니다. 65~69세는 절반이 넘습니다.",
            f"{ays[0]}년과 견주면 65~69세가 "
            f"{kr['912'][ays[-1]] - kr['912'][ays[0]]:+.1f}%p, "
            f"70~74세가 "
            f"{kr['701'][ays[-1]] - kr['701'][ays[0]]:+.1f}%p, "
            f"75세 이상이 "
            f"{kr['702'][ays[-1]] - kr['702'][ays[0]]:+.1f}%p "
            f"움직였습니다.",
            "이 세 구간은 2014년부터만 공표됩니다. 그 앞은 65세 이상이 "
            "한 덩어리로만 있어 나눌 수 없습니다.",
            "구간을 나눠 보면 '65세 이상'이라는 한 덩어리가 사실은 "
            "아주 다른 집단을 묶은 것임이 드러납니다. 65~69세와 75세 "
            "이상의 차이가 두 배를 넘습니다.",
            "짧은 시간 일하는 일자리도 취업자로 셉니다. 나이가 많은 "
            "구간일수록 노인 일자리 사업의 비중이 커서 고용률의 뜻이 "
            "구간마다 다릅니다.",
        ],
        "updated": ymd,
    })

    print()
    for x in out:
        print(f"  {x['slide']:28s} {len(x['labels']):3d}점 "
              f"{str(x['labels'][0])}~{str(x['labels'][-1])} | "
              f"{x['title']}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for x in out:
        prev = idx.get(x["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear()
            prev.update(x)
            prev.update(keep)
        else:
            doc["items"].append(x)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

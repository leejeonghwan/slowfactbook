#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가계금융복지조사로 보는 소득과 자산 격차, 그리고 순자산 지니계수.

  python3 scripts/hfcs_gap.py            # 미리보기
  python3 scripts/hfcs_gap.py --apply

세 차트를 한 어댑터가 맡는다. 같은 조사에서 나오므로 따로 두면
한쪽만 갱신돼 어긋난다.

  소득 1분위와 10분위 소득 격차
  순자산 상위 10%와 하위 90%의 점유율
  소득 1분위와 10분위 가처분소득 격차
  소득 1분위와 10분위 자산 격차
  소득 배율과 자산 배율
  자산 배율과 순자산 배율
  순자산 지니계수

표.
  DT_1HDAAA22  소득10분위별 자산, 부채, 소득 현황 (2017년 이후)
    itmId  T01 전가구 평균
    objL1  A0100 전체
    objL2  B011 소득 1분위 … B020 소득 10분위
    objL3  C04 경상소득(전년도), C05 자산
  DT_1HDAAD04  순자산 지니계수 현황 (2017년 이후)
  DT_1HDBD04   순자산 지니계수 현황 (2012~2017년, 구 조사)

구 조사와 이어 붙이는 근거.
  지니계수는 2012년부터 보려면 구 표를 앞에 붙여야 한다. 두 표가
  2017년을 함께 담고 있고 값이 0.584로 같다. 검산 1이 그걸 본다.
  어긋나면 이어 붙이지 않고 멈춘다.

  소득과 자산은 구 표를 붙이지 않는다. 10분위 구분이 2017년 이후
  표에만 있다.

연도 라벨이 가리키는 것.
  조사 연도다. 자산은 조사 시점(해당 연도 3월) 기준이고 소득은
  그 전해 1년치다. 2025년 조사의 경상소득 1,073만 원은 2024년에
  번 돈이다. 한 차트 안에서 소득과 자산의 시점이 한 해 어긋나 있고
  이는 조사 설계가 그렇다. 두 차트를 가로로 견줄 때 조심해야 한다.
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
T_MAIN, T_GINI, T_GINI_OLD = "DT_1HDAAA22", "DT_1HDAAD04", "DT_1HDBD04"
U = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId="
TOP, BOT = "#2a5ca8", "#c0322f"

S_INC, S_AST, S_GINI = ("manual-hfcs-income-gap", "manual-hfcs-asset-gap",
                        "manual-networth-gini")
S_MULT = "manual-hfcs-multiple"
S_NETM = "manual-hfcs-net-multiple"
S_DSP, S_DSPM = "manual-hfcs-dsp-gap", "manual-hfcs-dsp-multiple"
S_SHARE = "manual-networth-share"
# 순자산 10분위별 점유율. 신 표와 구 표가 2017년을 함께 담고 값이 같다.
T_SH, T_SH_OLD = "DT_1HDAAD03", "DT_1HDBD03"
DEC = ["A011", "A012", "A013", "A014", "A015", "A016", "A017", "A018",
       "A019", "A020"]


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


def kosis(key, tbl, extra, tries=3):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": tbl, "prdSe": "Y",
         "startPrdDe": "2010", "endPrdDe": "2030", **extra}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')} {d.get('errMsg')}")
            if not d:
                raise RuntimeError("빈 응답")
            return d
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{tbl} 을 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    rows = kosis(key, T_MAIN, {"itmId": "T01", "objL1": "A0100",
                               "objL2": "B011+B020",
                               "objL3": "C04+C0401+C05+C08"})
    tab = {}
    for r in rows:
        tab.setdefault(r["C3_NM"], {}).setdefault(r["C2_NM"], {})[r["PRD_DE"]] \
            = float(r["DT"])
    inc, ast = tab.get("경상소득(전년도)", {}), tab.get("자산", {})
    net = tab.get("순자산액", {})
    dsp = tab.get("처분가능소득(전년도)", {})
    if not inc or not ast or not net or not dsp:
        print(f"  검산 실패: 표에서 소득 또는 자산을 못 찾았다 "
              f"{list(tab)}")
        return 1
    lo, hi = "소득 1분위", "소득 10분위"
    ys = sorted(set(inc[lo]) & set(inc[hi]) & set(ast[lo]) & set(ast[hi])
                & set(net[lo]) & set(net[hi])
                & set(dsp[lo]) & set(dsp[hi]))
    print(f"    {T_MAIN} {len(ys)}해 {ys[0]}~{ys[-1]}")

    g_new = {r["PRD_DE"]: float(r["DT"]) for r in
             kosis(key, T_GINI, {"itmId": "T01", "objL1": "A01"})}
    g_old = {r["PRD_DE"]: float(r["DT"]) for r in
             kosis(key, T_GINI_OLD, {"itmId": "T01", "objL1": "A01"})}
    print(f"    {T_GINI} {min(g_new)}~{max(g_new)}, "
          f"{T_GINI_OLD} {min(g_old)}~{max(g_old)}")

    # ---- 검산 1. 두 지니 표가 겹치는 해에서 같은가 ----------------
    both = sorted(set(g_new) & set(g_old))
    gaps = [(y, g_old[y], g_new[y]) for y in both
            if abs(g_old[y] - g_new[y]) > 0.0005]
    if not both or gaps:
        print(f"  검산 실패: 구 표와 신 표가 겹치는 해에서 다르다 "
              f"{gaps or '겹치는 해 없음'}. 이어 붙일 수 없다")
        return 1
    print(f"    검산 통과: 지니계수가 {both} 에서 일치해 이어 붙인다")

    gini = {**g_old, **g_new}
    gy = sorted(gini)

    # ---- 검산 2. 10분위가 늘 1분위보다 큰가 ----------------------
    bad = [(y, k) for y in ys
           for k, s in (("소득", inc), ("가처분", dsp), ("자산", ast),
                        ("순자산", net))
           if s[hi][y] <= s[lo][y]]
    if bad:
        print(f"  검산 실패: 10분위가 1분위보다 크지 않은 해가 있다 {bad}")
        return 1
    print(f"    검산 통과: {len(ys)}해 모두 10분위 > 1분위")

    # ---- 검산 3. 값이 상식 범위인가 ------------------------------
    out = [(y, v) for y, v in gini.items() if not 0.3 <= v <= 0.9]
    out += [(y, inc[hi][y]) for y in ys if not 1000 <= inc[hi][y] <= 100000]
    if out:
        print(f"  검산 실패: 터무니없는 값 {out}")
        return 1
    print(f"    검산 통과: 지니 {len(gini)}해 모두 0.3~0.9 안")

    # ---- 검산 4. 지니계수가 바닥을 찍고 오르는가 ------------------
    low = min(gy, key=lambda y: gini[y])
    if low in (gy[0], gy[-1]):
        print(f"  검산 실패: 최저가 끝점({low})이다. 글이 전제한 "
              f"U 자 모양이 아니다")
        return 1
    print(f"    검산 통과: 최저 {low}년 {gini[low]}, 끝 {gy[-1]}년 "
          f"{gini[gy[-1]]}")

    y0, y1 = ys[0], ys[-1]
    r_inc0 = inc[hi][y0] / inc[lo][y0]
    r_inc1 = inc[hi][y1] / inc[lo][y1]
    r_ast0 = ast[hi][y0] / ast[lo][y0]
    r_ast1 = ast[hi][y1] / ast[lo][y1]

    common = [
        f"{y1}년 조사 기준입니다. 자산은 조사 시점인 {y1}년 3월 "
        f"기준이고 경상소득은 그 전해인 {int(y1) - 1}년 1년치입니다. "
        f"한 조사 안에서 소득과 자산의 시점이 한 해 어긋나 있습니다.",
        "소득 10분위입니다. 가구를 소득 순으로 줄 세워 열로 나눈 것이고 "
        "다섯으로 나눈 소득 5분위 차트와 숫자를 섞으면 안 됩니다.",
        "전가구 평균입니다. 중앙값이 아닙니다. 상위 분위는 평균이 "
        "중앙값보다 훨씬 큽니다.",
        "2017년부터입니다. 10분위 구분이 그 전 조사 표에는 없습니다.",
    ]

    item_inc = {
        "slide": S_INC, "category": "젠더와 격차",
        "title": "소득 1분위와 10분위의 소득 격차",
        "labels": ys,
        "series": [[round(inc[hi][y]) for y in ys],
                   [round(inc[lo][y]) for y in ys]],
        "seriesNames": ["소득 10분위", "소득 1분위"],
        "seriesColors": [TOP, BOT],
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 소득10분위별 자산, 부채, "
                   f"소득 현황(KOSIS {ORG}/{T_MAIN}). 전가구 평균 경상소득, "
                   f"조사 연도 기준 {y0}~{y1}년. 단위: 만 원."),
        "sourceUrl": U + T_MAIN,
        "notes": [
            f"{y1}년 10분위는 {round(inc[hi][y1]):,}만 원이고 1분위는 "
            f"{round(inc[lo][y1]):,}만 원입니다. {r_inc1:.1f}배입니다. "
            f"{y0}년에는 {r_inc0:.1f}배였습니다.",
            "경상소득입니다. 근로소득과 사업소득, 재산소득, 이전소득을 "
            "더한 세전 금액이고 세금과 사회보험료를 뺀 처분가능소득과 "
            "다릅니다.",
        ] + common,
        "updated": ymd,
    }

    item_ast = {
        "slide": S_AST, "category": "젠더와 격차",
        "title": "소득 1분위와 10분위의 자산 격차",
        "labels": ys,
        "series": [[round(ast[hi][y]) for y in ys],
                   [round(ast[lo][y]) for y in ys]],
        "seriesNames": ["소득 10분위", "소득 1분위"],
        "seriesColors": [TOP, BOT],
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 소득10분위별 자산, 부채, "
                   f"소득 현황(KOSIS {ORG}/{T_MAIN}). 전가구 평균 자산, "
                   f"조사 연도 기준 {y0}~{y1}년. 단위: 만 원."),
        "sourceUrl": U + T_MAIN,
        "notes": [
            f"{y1}년 10분위는 {round(ast[hi][y1]):,}만 원이고 1분위는 "
            f"{round(ast[lo][y1]):,}만 원입니다. {r_ast1:.1f}배입니다. "
            f"{y0}년에는 {r_ast0:.1f}배였습니다.",
            "자산은 금융자산과 실물자산을 더한 값이고 부채를 빼지 "
            "않았습니다. 부채를 뺀 순자산은 더 적습니다.",
            "소득 분위로 나눈 자산입니다. 자산 순으로 나눈 자산 분위와 "
            "다릅니다. 소득이 적어도 집을 가진 고령 가구가 있어 두 "
            "구분은 같지 않습니다.",
        ] + common,
        "updated": ymd,
    }

    # ---- 배율 한 장 ----------------------------------------------
    # 금액 차트 둘은 세로 눈금이 달라 나란히 놓고 견주기 어렵다.
    # 10분위를 1분위로 나눈 배율로 바꾸면 한 축에 올릴 수 있고,
    # 소득과 자산이 반대로 움직이는 것이 한눈에 보인다.
    m_inc = [round(inc[hi][y] / inc[lo][y], 1) for y in ys]
    m_ast = [round(ast[hi][y] / ast[lo][y], 1) for y in ys]
    item_mult = {
        "slide": S_MULT, "category": "젠더와 격차",
        "title": "소득 배율과 자산 배율",
        "labels": ys,
        "series": [m_inc, m_ast],
        "seriesNames": ["소득 배율", "자산 배율"],
        "seriesColors": ["#2a5ca8", "#c0322f"],
        "unit": "배", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 소득10분위별 자산, 부채, "
                   f"소득 현황(KOSIS {ORG}/{T_MAIN}). 소득 10분위의 전가구 "
                   f"평균을 1분위로 나눈 값, 조사 연도 기준 {y0}~{y1}년. "
                   f"단위: 배."),
        "sourceUrl": U + T_MAIN,
        "notes": [
            f"{y1}년 조사에서 소득은 {m_inc[-1]}배이고 자산은 "
            f"{m_ast[-1]}배입니다. {y0}년에는 {m_inc[0]}배와 "
            f"{m_ast[0]}배였습니다.",
            f"두 선이 반대로 갑니다. 소득 배율은 {m_inc[0]}배에서 "
            f"{m_inc[-1]}배로 {m_inc[0] - m_inc[-1]:.1f}포인트 "
            f"좁혀졌는데 자산 배율은 {m_ast[0]}배에서 {m_ast[-1]}배로 "
            f"{m_ast[-1] - m_ast[0]:.1f}포인트 벌어졌습니다.",
            "소득 배율이 좁혀진 것을 분배가 나아졌다고 읽기는 "
            "어렵습니다. 1분위 소득이 늘어난 것도 있지만 10분위 소득이 "
            "천천히 늘어난 몫도 큽니다. 금액은 소득 격차 차트에 "
            "있습니다.",
            "자산은 부채를 빼기 전 금액입니다. 부채를 뺀 순자산으로 "
            "보면 격차가 더 큽니다.",
            "소득 10분위입니다. 가구를 소득 순으로 열로 나눈 것이고, "
            "자산 배율도 자산 순이 아니라 소득 순으로 나눈 분위의 "
            "자산을 견준 값입니다.",
        ] + common,
        "updated": ymd,
    }

    # ---- 자산 배율과 순자산 배율 ---------------------------------
    # 소득 차트가 세전과 세후를 겹쳐 그리듯, 자산은 부채를 빼기 전과
    # 뺀 뒤를 겹쳐 그린다. 자산에는 세금을 떼는 단계가 없으므로
    # 세전과 세후에 대응하는 것이 부채 차감 전후다.
    m_ast2 = [round(ast[hi][y] / ast[lo][y], 1) for y in ys]
    m_net = [round(net[hi][y] / net[lo][y], 1) for y in ys]
    gapn = m_net[-1] - m_ast2[-1]
    item_netm = {
        "slide": S_NETM, "category": "젠더와 격차",
        "title": "자산 배율과 순자산 배율",
        "labels": ys,
        "series": [m_ast2, m_net],
        "seriesNames": ["자산 배율(부채 빼기 전)", "순자산 배율(부채 뺀 뒤)"],
        "seriesColors": ["#c0322f", "#6e6e6e"],
        "unit": "배", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 소득10분위별 자산, 부채, "
                   f"소득 현황(KOSIS {ORG}/{T_MAIN}). 소득 10분위의 전가구 "
                   f"평균을 1분위로 나눈 값, 조사 연도 기준 {y0}~{y1}년. "
                   f"단위: 배."),
        "sourceUrl": U + T_MAIN,
        "notes": [
            f"{y1}년 조사에서 자산 배율은 {m_ast2[-1]}배이고 순자산 "
            f"배율은 {m_net[-1]}배입니다. {y0}년에는 {m_ast2[0]}배와 "
            f"{m_net[0]}배였습니다.",
            ("부채를 빼면 격차가 줄어듭니다. 상위 분위가 부채를 더 많이 "
             "쓰기 때문입니다. 소득에서 세금과 공적이전이 격차를 줄이는 "
             "것과는 성격이 다릅니다. 재분배가 아니라 빚입니다."
             if gapn < 0 else
             "부채를 빼면 격차가 커집니다. 하위 분위가 자산 대비 빚을 "
             "더 많이 지고 있다는 뜻입니다."),
            f"{y1}년 1분위는 자산 {round(ast[lo][y1]):,}만 원에 순자산 "
            f"{round(net[lo][y1]):,}만 원이고, 10분위는 "
            f"{round(ast[hi][y1]):,}만 원에 "
            f"{round(net[hi][y1]):,}만 원입니다.",
            "자산에는 세금을 떼는 단계가 없습니다. 소득 차트의 세전과 "
            "세후에 대응하는 것이 부채를 빼기 전과 뺀 뒤입니다.",
        ] + common,
        "updated": ymd,
    }

    # ---- 가처분소득 두 장 ----------------------------------------
    # 경상소득은 세금과 사회보험료를 떼기 전이다. 뗀 뒤로 보면 격차가
    # 얼마나 줄어드는지가 재분배의 크기다.
    m_dsp = [round(dsp[hi][y] / dsp[lo][y], 1) for y in ys]
    m_inc2 = [round(inc[hi][y] / inc[lo][y], 1) for y in ys]
    cut = m_inc2[-1] - m_dsp[-1]
    item_dsp = {
        "slide": S_DSP, "category": "젠더와 격차",
        "title": "소득 1분위와 10분위의 가처분소득 격차",
        "labels": ys,
        "series": [[round(dsp[hi][y]) for y in ys],
                   [round(dsp[lo][y]) for y in ys]],
        "seriesNames": ["소득 10분위", "소득 1분위"],
        "seriesColors": [TOP, BOT],
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 소득10분위별 자산, 부채, "
                   f"소득 현황(KOSIS {ORG}/{T_MAIN}). 전가구 평균 "
                   f"처분가능소득, 조사 연도 기준 {y0}~{y1}년. 단위: 만 원."),
        "sourceUrl": U + T_MAIN,
        "notes": [
            f"{y1}년 10분위는 {round(dsp[hi][y1]):,}만 원이고 1분위는 "
            f"{round(dsp[lo][y1]):,}만 원입니다. {m_dsp[-1]}배입니다. "
            f"{y0}년에는 {m_dsp[0]}배였습니다.",
            f"세금과 사회보험료를 떼기 전인 경상소득으로 보면 같은 해가 "
            f"{m_inc2[-1]}배입니다. 떼고 나면 {m_dsp[-1]}배로 "
            f"{cut:.1f}포인트 줄어듭니다.",
            f"{y1}년 비소비지출은 1분위가 "
            f"{round(inc[lo][y1] - dsp[lo][y1]):,}만 원이고 10분위가 "
            f"{round(inc[hi][y1] - dsp[hi][y1]):,}만 원입니다.",
            "처분가능소득은 경상소득에서 세금과 사회보험료 같은 "
            "비소비지출을 뺀 돈입니다. 실제로 쓸 수 있는 돈입니다.",
        ] + common,
        "updated": ymd,
    }
    item_dspm = {
        "slide": S_DSPM, "category": "젠더와 격차",
        "title": "경상소득 배율과 가처분소득 배율",
        "labels": ys,
        "series": [m_inc2, m_dsp],
        "seriesNames": ["경상소득(세전)", "가처분소득(세후)"],
        "seriesColors": ["#c0322f", "#2a5ca8"],
        "unit": "배", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 소득10분위별 자산, 부채, "
                   f"소득 현황(KOSIS {ORG}/{T_MAIN}). 소득 10분위의 전가구 "
                   f"평균을 1분위로 나눈 값, 조사 연도 기준 {y0}~{y1}년. "
                   f"단위: 배."),
        "sourceUrl": U + T_MAIN,
        "notes": [
            f"{y1}년 경상소득은 {m_inc2[-1]}배이고 가처분소득은 "
            f"{m_dsp[-1]}배입니다. 두 선의 간격 {cut:.1f}포인트가 세금과 "
            f"사회보험료가 줄인 몫입니다.",
            f"{y0}년에는 {m_inc2[0]}배와 {m_dsp[0]}배로 간격이 "
            f"{m_inc2[0] - m_dsp[0]:.1f}포인트였습니다.",
            "소득 5분위 배율 차트와 다릅니다. 그쪽은 균등화 소득으로 "
            "다섯 분위를 견주고 여기는 가구 소득으로 열 분위를 "
            "견줍니다. 숫자를 섞으면 안 됩니다.",
            "가구원 수를 맞추지 않은 가구 단위 금액입니다. 1분위에 "
            "1인 가구가 많아 균등화 기준보다 격차가 크게 나옵니다.",
        ] + common,
        "updated": ymd,
    }

    # ---- 순자산 점유율 -------------------------------------------
    # 미국 연준 자료로 흔히 그리는 '상위 1% 대 하위 90%' 의 한국판이다.
    # 가계금융복지조사는 10분위까지만 공표하므로 상위 10% 로 맞춘다.
    def shares(tbl):
        rows = kosis(key, tbl, {"itmId": "T01",
                                "objL1": "+".join(DEC) + "+"})
        out = {}
        for x in rows:
            vv = x.get("DT")
            if vv in (None, "", "-"):
                continue
            out.setdefault(x["PRD_DE"], {})[x["C1_NM"]] = float(vv)
        return out
    sh_new, sh_old = shares(T_SH), shares(T_SH_OLD)
    ov_y = sorted(set(sh_new) & set(sh_old))
    TOPQ = "순자산 10분위"
    gaps2 = [(yy, sh_old[yy].get(TOPQ), sh_new[yy].get(TOPQ)) for yy in ov_y
             if abs((sh_old[yy].get(TOPQ) or 0)
                    - (sh_new[yy].get(TOPQ) or 0)) > 0.051]
    if not ov_y or gaps2:
        print(f"  검산 실패: 점유율 구 표와 신 표가 겹치는 해에서 다르다 "
              f"{gaps2 or '겹치는 해 없음'}")
        return 1
    sh = {**sh_old, **sh_new}
    sy = sorted(sh)
    top = [round(sh[yy][TOPQ], 1) for yy in sy]
    rest = [round(sum(v for q2, v in sh[yy].items() if q2 != TOPQ), 1)
            for yy in sy]
    low5 = [round(sum(sh[yy].get(f"순자산 {i}분위", 0) for i in range(1, 6)), 1)
            for yy in sy]
    bot = min(sy, key=lambda yy: sh[yy][TOPQ])
    print(f"    검산 통과: 점유율 {sy[0]}~{sy[-1]}, 겹치는 {ov_y} 일치")
    item_share = {
        "slide": S_SHARE, "category": "젠더와 격차",
        "title": "순자산 상위 10%와 하위 90%의 점유율",
        "labels": sy,
        "series": [top, rest],
        "seriesNames": ["상위 10%", "하위 90%"],
        "seriesColors": [BOT, TOP],
        "unit": "%", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 순자산 10분위별 가구의 "
                   f"순자산 점유율(KOSIS {ORG}/{T_SH}, {min(sh_new)}년 "
                   f"이후). {min(sh_old)}~{max(sh_old)}년은 구 조사 표"
                   f"({T_SH_OLD})이고 두 표가 겹치는 {ov_y[0]}년 값이 "
                   f"같아 이어 붙였다. 조사 연도 기준. 단위: %."),
        "sourceUrl": U + T_SH,
        "notes": [
            f"{sy[-1]}년 상위 10%가 {top[-1]}%이고 나머지 90%가 "
            f"{rest[-1]}%입니다. 차이가 {rest[-1] - top[-1]:.1f}%포인트"
            f"입니다. {sy[0]}년에는 {top[0]}%와 {rest[0]}%로 차이가 "
            f"{rest[0] - top[0]:.1f}%포인트였습니다.",
            f"가장 낮았던 해는 {bot}년 {sh[bot][TOPQ]:.1f}%입니다. 거기서 "
            f"{top[-1] - sh[bot][TOPQ]:.1f}%포인트 올라왔고 {sy[0]}년 "
            f"{top[0]}%도 넘어섰습니다.",
            f"하위 50%가 가진 몫은 {sy[0]}년 {low5[0]}%에서 {sy[-1]}년 "
            f"{low5[-1]}%입니다. 상위 10%의 {top[-1] / low5[-1]:.1f}분의 "
            f"1입니다.",
            "미국 연준 자료로 흔히 그리는 상위 1%와 하위 90% 비교의 "
            "한국판입니다. 가계금융복지조사는 10분위까지만 공표해서 "
            "상위 1%는 낼 수 없습니다. 미국 수치와 직접 견주면 안 "
            "됩니다.",
            "순자산 기준입니다. 자산에서 부채를 뺀 값이고, 소득 분위가 "
            "아니라 순자산 순으로 나눈 분위입니다.",
            "두 선을 더하면 100%입니다. 한쪽이 오르면 다른 쪽은 그만큼 "
            "내려갑니다.",
        ],
        "updated": ymd,
    }

    item_gini = {
        "slide": S_GINI, "category": "젠더와 격차",
        "title": "순자산 지니계수",
        "labels": gy,
        "series": [[gini[y] for y in gy]],
        "seriesNames": ["순자산 지니계수"],
        "seriesColors": [TOP],
        "unit": "지수", "vizType": "line",
        "yMin": 0.55, "yMax": 0.65,
        "source": (f"국가데이터처 가계금융복지조사 순자산 지니계수 현황"
                   f"(KOSIS {ORG}/{T_GINI}, {min(g_new)}년 이후). "
                   f"{min(g_old)}~{max(g_old)}년은 구 조사 표"
                   f"({T_GINI_OLD})이고 두 표가 겹치는 {both[0]}년 값이 "
                   f"{g_old[both[0]]}로 같아 이어 붙였다. 단위: 지수."),
        "sourceUrl": U + T_GINI,
        "notes": [
            f"{gy[-1]}년 {gini[gy[-1]]}입니다. 가장 낮았던 {low}년 "
            f"{gini[low]}에서 {gini[gy[-1]] - gini[low]:+.3f} "
            f"올라갔습니다.",
            "세로축을 0.55에서 0.65까지만 그렸습니다. 0부터 그리면 "
            "변화가 보이지 않기 때문입니다. 눈에 보이는 기울기가 실제 "
            "변화 폭보다 가파르게 느껴질 수 있습니다.",
            "0이면 모두가 같고 1이면 한 가구가 다 가진 상태입니다. "
            "순자산 지니계수가 0.6을 넘는 것은 소득 지니계수(0.3대)보다 "
            "훨씬 높습니다. 자산은 소득보다 훨씬 불평등합니다.",
            "소득 지니계수와 섞으면 안 됩니다. 팩트북의 세전과 세후 "
            "지니계수 차트는 소득 기준이고 0.3~0.4 사이입니다.",
            f"{min(g_old)}~{max(g_old)}년은 구 조사 표에서 가져왔습니다. "
            f"두 표가 겹치는 {both[0]}년 값이 같아 이어 붙였습니다.",
            "순자산은 자산에서 부채를 뺀 값입니다.",
        ],
        "updated": ymd,
    }

    for it in (item_inc, item_dsp, item_ast, item_mult, item_netm,
               item_dspm, item_share, item_gini):
        print(f"\n  {it['slide']} {len(it['labels'])}점 "
              f"{it['labels'][0]}~{it['labels'][-1]}")
        for s, nm in zip(it["series"], it["seriesNames"]):
            print(f"    {nm}: {s[0]} -> {s[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in (item_inc, item_dsp, item_ast, item_mult, item_netm,
               item_dspm, item_share, item_gini):
        prev = idx.get(it["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear()
            prev.update(it)
            prev.update(keep)
        else:
            doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

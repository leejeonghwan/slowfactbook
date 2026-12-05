#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가계금융복지조사 총괄 세 장. 순자산 점유율, 자산과 부채, 소득원천.

  python3 scripts/hfcs_overview.py            # 미리보기
  python3 scripts/hfcs_overview.py --apply

  순자산 5분위별 점유율
  가구당 평균 자산과 부채, 순자산
  소득원천별 가구소득

표가 둘로 갈린다.
  2017년 조사부터는 DT_1HDAAA21, DT_1HDAAA10, DT_1HDAAB01 이고 그
  전은 DT_1HDBA21, DT_1HDBA10, DT_1HDBB01 이다. 축 구조가 같아서
  겹치는 2017년 값이 맞으면 이어 붙인다. 검산 1이 그걸 본다.

연도 라벨.
  조사 연도다. 자산과 부채는 조사 시점인 해당 연도 3월 기준이고
  소득은 그 전해 1년치다. 2026년 조사의 경상소득 7,586만 원은
  2025년에 번 돈이다. 부록 통계표가 소득을 '소득 연도' 로 적는 것과
  한 해 어긋나므로 섞어 인용하면 안 된다.

점유율을 왜 5분위로 두나.
  10분위 점유율은 따로 차트가 있다(순자산 상위 10%와 하위 90%).
  여기는 다섯 칸으로 나눠 아래쪽이 얼마나 얇은지를 본다. 1분위가
  0.5% 안팎이라 10분위 차트에서는 선이 바닥에 붙어 보이지 않는다.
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
U = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId="
SH, SH_OLD = "DT_1HDAAA21", "DT_1HDBA21"
AS, AS_OLD = "DT_1HDAAA10", "DT_1HDBA10"
IN, IN_OLD = "DT_1HDAAB01", "DT_1HDBB01"
S_SH, S_AS, S_IN = ("manual-hfcs-q5-share", "manual-hfcs-assets",
                    "manual-hfcs-income-source")
# 아래에서 위로 짙어진다.
SHADE = ["#c6d4ea", "#9ab4d9", "#6e94c8", "#4874b0", "#2a5ca8"]
SRC_COL = ["#2a5ca8", "#5b8bc9", "#9b9b9b", "#e0a765", "#c0322f"]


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


def kosis(key, tbl, extra, key_fn, keep=None, tries=3):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": tbl, "prdSe": "Y",
         "startPrdDe": "2010", "endPrdDe": "2035", **extra}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=120))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')} "
                                   f"{d.get('errMsg')}")
            out = {}
            for x in d:
                v = x.get("DT")
                if v in (None, "", "-"):
                    continue
                if keep and not keep(x):
                    continue
                out.setdefault(key_fn(x), {})[x["PRD_DE"]] = float(v)
            if not out:
                raise RuntimeError("빈 응답")
            return out
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{tbl} 를 받지 못했다: {last}")


def join(new, old, nm):
    """겹치는 해에서 같으면 이어 붙인다."""
    keys = sorted(set(new) & set(old))
    if not keys:
        return None, f"{nm}: 겹치는 계열이 없다"
    ys = sorted(set().union(*[set(new[k]) for k in keys])
                & set().union(*[set(old[k]) for k in keys]))
    bad = [(k, y, old[k][y], new[k][y]) for k in keys for y in ys
           if y in old[k] and y in new[k]
           and abs(old[k][y] - new[k][y]) > max(0.051, abs(new[k][y]) * 0.002)]
    if not ys or bad:
        return None, f"{nm}: 겹치는 해에서 다르다 {bad[:3] or '겹침 없음'}"
    out = {k: {**old.get(k, {}), **new.get(k, {})} for k in set(new) | set(old)}
    return out, f"{nm}: {ys} 일치, 이어 붙임"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    c1 = lambda x: x["C1_NM"]                        # noqa: E731
    c3 = lambda x: x["C3_NM"]                        # noqa: E731
    c2 = lambda x: x["C2_NM"]                        # noqa: E731
    # 자산 표는 소득분위가 2축에 붙어 있다. 전체 가구 행만 쓴다.
    whole2 = lambda x: x.get("C2_NM") == "전체"       # noqa: E731

    sh, m1 = join(
        kosis(key, SH, {"itmId": "T10",
                        "objL1": "201+202+203+204+205"}, c1),
        kosis(key, SH_OLD, {"itmId": "T10",
                            "objL1": "201+202+203+204+205"}, c1), "점유율")
    ast, m2 = join(
        kosis(key, AS, {"itmId": "T01", "objL1": "A0100", "objL2": "ALL",
                        "objL3": "C05+C06+C08"}, c3, whole2),
        kosis(key, AS_OLD, {"itmId": "T01", "objL1": "A0100",
                            "objL2": "ALL", "objL3": "C05+C06+C08"},
              c3, whole2),
        "자산")
    inc = kosis(key, IN, {"itmId": "T00", "objL1": "000",
                          "objL2": "ALL"}, c2)
    inc_old = kosis(key, IN_OLD, {"itmId": "T00", "objL1": "000",
                                  "objL2": "ALL"}, c2)
    # 소득은 2017년 조사에 값이 둘이다. 이어 붙이지 않고 끊는다.
    o17 = inc_old["경상소득"]["2017"]
    n17 = inc["경상소득"]["2017"]
    if abs(o17 - n17) < 1:
        print("  검산 실패: 소득 표 2017년이 같다. 단절 전제를 다시 봐야 한다")
        return 1
    m3 = (f"소득: 2017년 조사가 구 {o17:,.0f} 신 {n17:,.0f} 로 다르다. "
          f"신 계열만 쓴다")
    for m in (m1, m2, m3):
        print("    " + m)
    if not (sh and ast):
        print("  검산 실패: 구 표와 신 표를 이어 붙일 수 없다")
        return 1

    # ---- 검산 2. 점유율 다섯 칸의 합이 100 인가 -------------------
    Q = [f"{i}분위" for i in range(1, 6)]
    ys = sorted(set.intersection(*[set(sh[q]) for q in Q]))
    bad = [(y, round(sum(sh[q][y] for q in Q), 2)) for y in ys
           if abs(sum(sh[q][y] for q in Q) - 100) > 0.6]
    if bad:
        print(f"  검산 실패: 점유율 합이 100 이 아니다 {bad[:4]}")
        return 1
    print(f"    검산 통과: 점유율 {len(ys)}해 모두 합이 100")

    # ---- 검산 3. 자산 = 부채 + 순자산 인가 ------------------------
    ay = sorted(set(ast["자산"]) & set(ast["부채"]) & set(ast["순자산액"]))
    bad = [(y, round(ast["자산"][y] - ast["부채"][y] - ast["순자산액"][y], 1))
           for y in ay
           if abs(ast["자산"][y] - ast["부채"][y] - ast["순자산액"][y]) > 2]
    if bad:
        print(f"  검산 실패: 자산에서 부채를 뺀 값이 순자산과 다르다 "
              f"{bad[:4]}")
        return 1
    print(f"    검산 통과: {len(ay)}해 모두 자산 빼기 부채가 순자산")

    # ---- 검산 4. 소득원천 넷의 합이 경상소득인가 ------------------
    SRC = ["근로소득", "사업소득", "재산소득", "공적이전소득", "사적이전소득"]
    iy = sorted(set.intersection(*[set(inc[s]) for s in SRC + ["경상소득"]]))
    bad = [(y, round(sum(inc[s][y] for s in SRC) - inc["경상소득"][y], 1))
           for y in iy
           if abs(sum(inc[s][y] for s in SRC) - inc["경상소득"][y]) > 2]
    if bad:
        print(f"  검산 실패: 소득원천 합이 경상소득과 다르다 {bad[:4]}")
        return 1
    print(f"    검산 통과: {len(iy)}해 모두 원천 다섯의 합이 경상소득")

    y1 = ys[-1]
    yearnote = (f"연도는 조사 연도입니다. {y1}년 조사의 자산은 {y1}년 3월 "
                f"기준이고 소득은 {int(y1) - 1}년 1년치입니다. 부록 "
                f"통계표가 소득을 소득 연도로 적는 것과 한 해 "
                f"어긋납니다.")
    joinnote = ("2017년 조사 앞뒤로 표가 갈립니다. 겹치는 해의 값이 같아 "
                "이어 붙였습니다.")
    cutnote = (f"2017년 조사부터 소득 산정에 행정자료가 들어가 그 앞과 "
               f"이어지지 않습니다. 2017년 조사 경상소득은 구 기준 "
               f"{o17:,.0f}만 원, 신 기준 {n17:,.0f}만 원입니다. "
               f"이 차트는 신 기준 구간만 그렸습니다. 2012년에서 2016년 "
               f"조사 수치와 한 문장에 섞으면 안 됩니다.")

    it_sh = {
        "slide": S_SH, "category": "젠더와 격차",
        "title": "순자산 5분위별 점유율",
        "labels": ys, "series": [[round(sh[q][y], 2) for y in ys] for q in Q],
        "seriesNames": Q, "seriesColors": SHADE,
        "unit": "%", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 순자산, 가구소득의 "
                   f"분위별 평균, 점유율 및 경계값(KOSIS {ORG}/{SH}). "
                   f"순자산 기준, 조사 연도 {ys[0]}~{y1}년. 단위: %."),
        "sourceUrl": U + SH,
        "notes": [
            f"{y1}년 5분위가 {sh['5분위'][y1]:.1f}%이고 1분위가 "
            f"{sh['1분위'][y1]:.2f}%입니다. {ys[0]}년에는 "
            f"{sh['5분위'][ys[0]]:.1f}%와 {sh['1분위'][ys[0]]:.2f}%"
            f"였습니다.",
            f"1분위는 줄곧 1%를 넘지 못합니다. 가구의 5분의 1이 전체 "
            f"순자산의 0.5% 안팎을 갖고 있다는 뜻입니다.",
            "다섯 칸을 더하면 100%입니다.",
            "순자산 순으로 나눈 분위입니다. 소득 분위가 아닙니다.",
            joinnote, yearnote,
        ],
        "updated": ymd,
    }

    A3 = ["자산", "부채", "순자산액"]
    it_as = {
        "slide": S_AS, "category": "젠더와 격차",
        "title": "가구당 평균 자산과 부채",
        "labels": ay,
        "series": [[round(ast[k][y]) for y in ay] for k in A3],
        "seriesNames": ["자산", "부채", "순자산"],
        "seriesColors": ["#2a5ca8", "#c0322f", "#6e6e6e"],
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 소득5분위별 자산, 부채, "
                   f"소득 현황(KOSIS {ORG}/{AS})의 전체 가구. 조사 연도 "
                   f"{ay[0]}~{ay[-1]}년. 단위: 만 원."),
        "sourceUrl": U + AS,
        "notes": [
            f"{ay[-1]}년 자산 {round(ast['자산'][ay[-1]]):,}만 원, 부채 "
            f"{round(ast['부채'][ay[-1]]):,}만 원, 순자산 "
            f"{round(ast['순자산액'][ay[-1]]):,}만 원입니다.",
            f"{ay[0]}년에는 각각 {round(ast['자산'][ay[0]]):,}만 원, "
            f"{round(ast['부채'][ay[0]]):,}만 원, "
            f"{round(ast['순자산액'][ay[0]]):,}만 원이었습니다.",
            "전가구 평균입니다. 중앙값이 아닙니다. 자산이 많은 쪽이 "
            "평균을 끌어올려 중앙값보다 큽니다.",
            "자산에서 부채를 빼면 순자산입니다.",
            joinnote, yearnote,
        ],
        "updated": ymd,
    }

    it_in = {
        "slide": S_IN, "category": "젠더와 격차",
        "title": "소득원천별 가구소득",
        "labels": iy,
        "series": [[round(inc[s][y]) for y in iy] for s in SRC],
        "seriesNames": SRC, "seriesColors": SRC_COL,
        "unit": "만 원", "vizType": "line",
        "source": (f"국가데이터처 가계금융복지조사 가구특성별 소득원천별 "
                   f"가구소득(KOSIS {ORG}/{IN})의 전체 가구. 조사 연도 "
                   f"{iy[0]}~{iy[-1]}년, 소득은 전년도. 단위: 만 원."),
        "sourceUrl": U + IN,
        "notes": [
            f"{iy[-1]}년 조사 기준 근로소득 "
            f"{round(inc['근로소득'][iy[-1]]):,}만 원, 사업소득 "
            f"{round(inc['사업소득'][iy[-1]]):,}만 원, 재산소득 "
            f"{round(inc['재산소득'][iy[-1]]):,}만 원, 공적이전소득 "
            f"{round(inc['공적이전소득'][iy[-1]]):,}만 원입니다.",
            f"다섯을 더하면 경상소득 "
            f"{round(inc['경상소득'][iy[-1]]):,}만 원입니다.",
            f"공적이전소득은 {iy[0]}년 "
            f"{round(inc['공적이전소득'][iy[0]]):,}만 원에서 "
            f"{round(inc['공적이전소득'][iy[-1]]):,}만 원이 됐습니다. "
            f"{inc['공적이전소득'][iy[-1]] / inc['공적이전소득'][iy[0]]:.1f}"
            f"배입니다.",
            "전가구 평균입니다. 소득이 없는 원천도 0으로 넣어 평균을 "
            "냅니다. 재산소득이 있는 가구만의 평균이 아닙니다.",
            "경상소득입니다. 비경상소득은 들어 있지 않습니다.",
            cutnote, yearnote,
        ],
        "updated": ymd,
    }

    for it in (it_sh, it_as, it_in):
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점 "
              f"{it['labels'][0]}~{it['labels'][-1]}")
        for s, n in zip(it["series"], it["seriesNames"]):
            print(f"    {n}: {s[0]} -> {s[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    sys.path.insert(0, HERE)
    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in (it_sh, it_as, it_in):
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

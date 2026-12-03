#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가계금융복지조사 소득 5분위별 순자산, 세 장.

  python3 scripts/quintile_hfcs.py            # 미리보기
  python3 scripts/quintile_hfcs.py --apply

  c0205  소득 5분위별 순자산 추이   시계열
  c1531  소득 5분위별 순자산       끝해 막대
  c1529  소득 5분위별 순자산 비중   끝해 원

표는 DT_1HDAAA10 소득5분위별 자산, 부채, 소득 현황 하나다.
  itmId  T01 전가구 평균
  objL1  A0100 전체
  objL2  소득1분위 … 소득5분위
  objL3  C08 순자산액

세 장을 한 어댑터가 맡는 이유.
  같은 표의 같은 숫자를 세 군데에 나눠 두면 한 곳만 갱신돼 어긋난다.
  실제로 그랬다. 2026년 조사가 나오기 전까지 세 장이 모두 전해 조사에
  멈춰 있었고 어느 것도 주인이 없었다.

자산이 아니라 순자산이다.
  c1529 는 제목이 '소득 5분위 비교. — 자산' 이었지만 값은 순자산이다.
  C05(자산)로 맞추면 2025년 1분위가 15,913만 원인데 차트에 든 값은
  14,244만 원이고, 이는 C08(순자산액)과 정확히 맞는다. 자산은 부채를
  빼기 전이고 순자산은 뺀 뒤다. 검산 3이 그 대조를 한다.

같은 표의 소득은 손대지 않는다.
  c0207, c1532, c1917 은 소득 5분위별 소득을 담은 차트인데, 그 값이
  이 표의 경상소득과 맞지 않는다. 2024년 조사 1분위가 차트에는
  930만 원인데 표는 1,505만 원이고, 균등화 평균소득(411만 원)이나
  처분가능소득과도 다르다. 어느 기준인지 확인되지 않아 건드리지
  않았다. 원천을 찾으면 여기에 더하면 된다.

제목을 고쳤다.
  제목을 바꾸면 ids.json 이 새 id 를 매기지만, 항목이 자기 id 를
  들고 있으면 그 id 가 정본이 된다(assign_ids 의 첫 가지). 그래서
  아래 각 항목에 id 를 박아 임베드 주소를 지킨다.

연도 라벨.
  조사 연도다. 자산은 조사 시점인 해당 연도 3월 기준이고 경상소득은
  그 전해 1년치다. 소득분배지표 차트들은 소득 연도로 라벨을 달기
  때문에 한 해 어긋난다.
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

ORG, TBL = "101", "DT_1HDAAA10"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
Q = ["소득1분위", "소득2분위", "소득3분위", "소득4분위", "소득5분위"]
NAME = ["1분위", "2분위", "3분위", "4분위", "5분위"]
# 아래에서 위로 갈수록 짙어진다. 분위 순서를 색으로도 읽히게 한다.
SHADE = ["#c6d4ea", "#9ab4d9", "#6e94c8", "#4874b0", "#2a5ca8"]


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


def kosis(key, tries=3):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": TBL, "prdSe": "Y",
         "startPrdDe": "2010", "endPrdDe": "2035",
         "itmId": "T01", "objL1": "A0100", "objL2": "ALL",
         "objL3": "C05+C08"}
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
                out.setdefault(x["C3_NM"], {}).setdefault(
                    x["C2_NM"], {})[x["PRD_DE"]] = float(v)
            if len(out) < 2:
                raise RuntimeError(f"항목이 {len(out)}개뿐이다")
            return out
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{TBL} 를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    tab = kosis(key)
    K_I, K_A = "자산", "순자산액"
    for nm in (K_I, K_A):
        if nm not in tab:
            print(f"  검산 실패: '{nm}' 이 없다 {list(tab)}")
            return 1
    ys = sorted(set.intersection(*[set(tab[nm][q]) for nm in (K_I, K_A)
                                   for q in Q]))
    last = ys[-1]
    print(f"    {TBL} {len(ys)}해 {ys[0]}~{last}")

    # ---- 검산 1. 분위가 단조 증가하는가 --------------------------
    bad = [(nm, y) for nm in (K_I, K_A) for y in ys
           if any(tab[nm][Q[i]][y] >= tab[nm][Q[i + 1]][y] for i in range(4))]
    if bad:
        print(f"  검산 실패: 분위 순서가 뒤집힌 해가 있다 {bad[:5]}")
        return 1
    print(f"    검산 통과: {len(ys)}해 모두 1분위 < 2 < 3 < 4 < 5분위")

    # ---- 검산 2. 자산이 순자산보다 큰가 --------------------------
    bad = [(q, y) for q in Q for y in ys
           if tab[K_I][q][y] <= tab[K_A][q][y]]
    if bad:
        print(f"  검산 실패: 순자산이 자산보다 큰 칸이 있다 {bad[:5]}")
        return 1
    print("    검산 통과: 모든 칸에서 자산 > 순자산")

    # ---- 검산 3. 기존 차트가 재현되는가 --------------------------
    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}
    o = old.get("c0205")
    if not o:
        print("  검산 실패: c0205 를 찾지 못했다")
        return 1
    labs = [str(l) for l in o["labels"]]
    miss, hit = [], 0
    for i, q in enumerate(Q):
        for l, v in zip(labs, o["series"][i]):
            if v is None or l not in tab[K_A][q]:
                continue
            hit += 1
            if abs(v * 10000 - tab[K_A][q][l]) > 1.1:   # 억 원 -> 만 원
                miss.append((q, l, v, round(tab[K_A][q][l], 1)))
    # 어긋나는 칸이 한 해에 몰려 있으면 소급 수정으로 본다. 여러 해에
    # 흩어져 있으면 기준이 다른 것이므로 멈춘다.
    byyear = {}
    for q, l, v, t in miss:
        byyear.setdefault(l, 0)
        byyear[l] += 1
    if hit < 20 or len(byyear) > 1 or len(miss) > hit * 0.15:
        print(f"  검산 실패: c0205 의 기존 값이 순자산과 다르다 "
              f"(대조 {hit}칸, 어긋남 {len(miss)}칸, 해 "
              f"{sorted(byyear)}) {miss[:5]}")
        return 1
    if miss:
        print(f"    검산 통과: c0205 의 기존 값 {hit}칸 가운데 "
              f"{sorted(byyear)[0]}년 {len(miss)}칸만 다르다. 소급 "
              f"수정으로 보고 표 값으로 덮는다")
    else:
        print(f"    검산 통과: c0205 의 기존 값 {hit}칸이 순자산과 일치")

    # ---- 검산 4. 끝해 전체 평균이 보도자료와 맞는가 ---------------
    tot_a = tab[K_A].get("전체", {}).get(last)
    tot_i = tab[K_I].get("전체", {}).get(last)
    if not tot_a or not tot_i:
        print("  검산 실패: 끝해 전체 평균이 없다")
        return 1
    print(f"    검산 메모: {last}년 조사 전가구 평균 자산 "
          f"{tot_i:,.0f}만 원, 순자산 {tot_a:,.0f}만 원")

    inc = {q: [round(tab[K_I][q][y]) for y in ys] for q in Q}
    ast = {q: [round(tab[K_A][q][y]) for y in ys] for q in Q}
    li = [inc[q][-1] for q in Q]
    la = [ast[q][-1] for q in Q]
    si, sa = sum(li), sum(la)

    base = (f"국가데이터처 가계금융복지조사 소득5분위별 자산, 부채, 소득 "
            f"현황(KOSIS {ORG}/{TBL}). 전가구 평균, 조사 연도 기준.")
    yearnote = (f"연도는 조사 연도입니다. {last}년 조사의 자산은 "
                f"{last}년 3월 기준이고 경상소득은 {int(last) - 1}년 "
                f"1년치입니다. 소득분배지표 차트들은 소득 연도로 라벨을 "
                f"달기 때문에 한 해 어긋납니다.")
    q5note = ("가구를 소득 순으로 다섯으로 나눈 것입니다. 열로 나눈 "
              "10분위 차트와 숫자를 섞으면 안 됩니다.")
    avgnote = ("전가구 평균입니다. 중앙값이 아닙니다. 5분위는 평균이 "
               "중앙값보다 훨씬 큽니다.")

    net = {q: [round(tab[K_A][q][y]) for y in ys] for q in Q}
    ln = [net[q][-1] for q in Q]
    sn = sum(ln)

    base = (f"국가데이터처 가계금융복지조사 소득5분위별 자산, 부채, 소득 "
            f"현황(KOSIS {ORG}/{TBL}). 전가구 평균 순자산액, 조사 연도 "
            f"기준.")
    yearnote = (f"연도는 조사 연도입니다. {last}년 조사의 순자산은 "
                f"{last}년 3월 기준입니다. 소득분배지표 차트들은 소득 "
                f"연도로 라벨을 달기 때문에 한 해 어긋납니다.")
    q5note = ("가구를 소득 순으로 다섯으로 나눈 것입니다. 순자산 순으로 "
              "나눈 순자산 분위와 다릅니다. 소득이 적어도 집을 가진 고령 "
              "가구가 있어 두 구분은 같지 않습니다.")
    netnote = ("순자산입니다. 자산에서 부채를 뺀 값입니다. 부채를 빼기 "
               "전 자산은 이보다 큽니다.")
    avgnote = ("전가구 평균입니다. 중앙값이 아닙니다. 5분위는 평균이 "
               "중앙값보다 훨씬 큽니다.")

    out = [
        {"id": "c0205", "title": "소득 5분위별 순자산 추이",
         "labels": ys, "series": [net[q] for q in Q],
         "seriesNames": NAME, "seriesColors": SHADE,
         "unit": "만 원", "vizType": "line",
         "source": base + " 단위: 만 원.", "sourceUrl": URL,
         "notes": [
             f"{last}년 조사에서 1분위는 {ln[0]:,}만 원이고 5분위는 "
             f"{ln[4]:,}만 원입니다. {ln[4] / ln[0]:.1f}배입니다. "
             f"{ys[0]}년에는 {net[Q[4]][0] / net[Q[0]][0]:.1f}배였습니다.",
             f"1분위 순자산은 {ys[0]}년 {net[Q[0]][0]:,}만 원에서 "
             f"{last}년 {ln[0]:,}만 원이 됐습니다. 같은 기간 5분위는 "
             f"{net[Q[4]][0]:,}만 원에서 {ln[4]:,}만 원입니다.",
             f"{ys[0]}년부터입니다. 그 전 해는 구 조사 표에 있는데 "
             f"두 표가 겹치는 {ys[0]}년 값이 서로 달라 이어 붙이지 "
             f"않았습니다.",
             netnote, q5note, avgnote, yearnote]},
        {"id": "c1531", "title": "소득 5분위별 순자산",
         "labels": NAME, "series": [ln], "seriesNames": [f"{last}년 조사"],
         "seriesColors": [SHADE[4]],
         "unit": "만 원", "vizType": "bar",
         "source": base + f" {last}년 조사. 단위: 만 원.",
         "sourceUrl": URL,
         "notes": [
             f"{last}년 조사 기준입니다. 1분위 {ln[0]:,}만 원, 5분위 "
             f"{ln[4]:,}만 원으로 {ln[4] / ln[0]:.1f}배입니다.",
             f"다섯 분위를 더하면 {sn:,}만 원이고 5분위 혼자 "
             f"{ln[4] / sn * 100:.1f}%를 차지합니다.",
             netnote, q5note, avgnote, yearnote]},
        {"id": "c1529", "title": "소득 5분위별 순자산 비중",
         "labels": NAME, "series": [ln], "seriesNames": [f"{last}년 조사"],
         "seriesColors": SHADE,
         "unit": "만 원", "vizType": "pie",
         "source": base + f" {last}년 조사. 단위: 만 원.",
         "sourceUrl": URL,
         "notes": [
             f"{last}년 조사 기준입니다. 다섯 분위 평균을 더한 "
             f"{sn:,}만 원에서 5분위가 {ln[4] / sn * 100:.1f}%, 1분위가 "
             f"{ln[0] / sn * 100:.1f}%입니다.",
             "분위마다 가구 수가 같으므로 평균의 비중이 곧 전체 순자산의 "
             "비중입니다.",
             netnote, q5note, avgnote, yearnote]},
    ]
    for it in out:
        it["revised"] = ymd

    for it in out:
        print(f"\n  {it['id']} {it['title']}")
        if it["vizType"] == "line":
            print(f"    1분위 {it['series'][0][-1]:,} / "
                  f"5분위 {it['series'][4][-1]:,}")
        else:
            print(f"    {dict(zip(NAME, it['series'][0]))}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    for it in out:
        ov.setdefault(it["id"], {}).update(it)
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))
    print("-> data/overrides.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

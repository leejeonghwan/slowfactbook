#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가계금융복지조사 소득분배지표. 지니계수와 5분위 배율, 상대적 빈곤율.

  python3 scripts/income_dist.py            # 미리보기
  python3 scripts/income_dist.py --apply

표.
  DT_1HDALF05 소득분배지표(2011년 이후)
    itmId  T001 시장소득, T002 처분가능소득
    objL1  (빈 축이지만 ALL 을 보내야 한다)
    objL2  10 지니계수, 20 소득 5분위배율, 90 상대적 빈곤율

세전과 세후를 늘 함께 두는 이유.
  시장소득은 세금과 공적이전을 거치기 전이고 처분가능소득은 거친
  뒤다. 둘의 차이가 정부 재분배의 크기다. 하나만 보면 불평등이
  나빠졌는지 재분배가 더 일했는지 갈리지 않는다.

  2025년 소득이 그 경우다. 시장소득 지니계수는 0.399에서 0.412로
  올랐는데 처분가능소득은 0.325에서 0.327로 거의 그대로다. 세전이
  나빠진 만큼 재분배가 받아냈다.

연도가 가리키는 것.
  소득 연도다. 2026년 조사가 담는 소득은 2025년 1년치이므로 마지막
  라벨이 2025년이다. 자산을 다루는 차트는 조사 연도로 라벨을 달기
  때문에 한 해 어긋난다. 가로로 견줄 때 조심해야 한다.

제목을 건드리지 않는 이유.
  ids.json 이 제목으로 id 를 매긴다. 제목을 고치면 새 id 가 나오고
  이미 나간 임베드 주소가 끊긴다. 계열 이름과 비고만 손본다.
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

ORG, TBL = "101", "DT_1HDALF05"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
PRE, POST = "#c0322f", "#2a5ca8"      # 세전 빨강, 세후 파랑

C_GINI, C_RATIO, C_POV = "c0181", "c0201", None
S_POV = "manual-poverty-rate"
MKT, DSP = "시장소득", "처분가능소득"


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
         "startPrdDe": "2006", "endPrdDe": "2035",
         "itmId": "ALL", "objL1": "ALL", "objL2": "ALL"}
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
                out.setdefault(x["C2_NM"], {}).setdefault(
                    x["ITM_NM"], {})[x["PRD_DE"]] = float(v)
            if len(out) < 10:
                raise RuntimeError(f"지표가 {len(out)}개뿐이다")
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
    K_G, K_R, K_P = ("지니계수", "소득 5분위배율(배)",
                     "상대적 빈곤율(중위소득50%이하 %)")
    for nm in (K_G, K_R, K_P):
        if nm not in tab:
            print(f"  검산 실패: '{nm}' 지표가 없다. 표 항목 이름이 "
                  f"바뀌었을 수 있다 {list(tab)[:8]}")
            return 1
    ys = sorted(set(tab[K_G][MKT]) & set(tab[K_G][DSP]))
    print(f"    {TBL} {len(ys)}해 {ys[0]}~{ys[-1]}")

    # ---- 검산 1. 세전이 늘 세후보다 불평등한가 -------------------
    bad = [(nm, y) for nm in (K_G, K_R, K_P) for y in ys
           if tab[nm][MKT][y] <= tab[nm][DSP][y]]
    if bad:
        print(f"  검산 실패: 세전이 세후보다 낮은 해가 있다 {bad[:5]}")
        return 1
    print(f"    검산 통과: 세 지표 모두 {len(ys)}해에서 세전 > 세후")

    # ---- 검산 2. 값이 상식 범위인가 ------------------------------
    rng = {K_G: (0.2, 0.6), K_R: (3, 20), K_P: (5, 35)}
    out = [(nm, s, y, v) for nm in rng for s in (MKT, DSP)
           for y, v in tab[nm][s].items()
           if not rng[nm][0] <= v <= rng[nm][1]]
    if out:
        print(f"  검산 실패: 범위를 벗어난 값 {out[:5]}")
        return 1
    print("    검산 통과: 세 지표 모두 상식 범위 안")

    # ---- 검산 3. 기존 차트가 재현되는가 --------------------------
    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}
    hits = 0
    for cid, nm, idx in ((C_GINI, K_G, 1), (C_RATIO, K_R, 0)):
        o = old.get(cid)
        if not o:
            print(f"  검산 실패: {cid} 를 찾지 못했다")
            return 1
        prev = {str(l): v for l, v in zip(o["labels"], o["series"][idx])}
        cmp = [(y, prev[y], tab[nm][DSP][y]) for y in prev
               if prev[y] is not None and y in tab[nm][DSP]
               and abs(prev[y] - tab[nm][DSP][y]) > 0.011]
        if cmp:
            print(f"  검산 실패: {cid} 의 기존 값이 표와 다르다 {cmp[:5]}")
            return 1
        hits += 1
    print(f"    검산 통과: 기존 차트 {hits}개가 표와 일치")

    # ---- 검산 4. 끝해가 전해보다 뒤인가 --------------------------
    last, prevy = ys[-1], ys[-2]
    if int(last) <= int(prevy):
        print("  검산 실패: 해가 거꾸로다")
        return 1
    print(f"    검산 통과: 끝해 {last}")

    def pair(nm):
        return ([tab[nm][MKT][y] for y in ys], [tab[nm][DSP][y] for y in ys])

    g_m, g_d = pair(K_G)
    r_m, r_d = pair(K_R)
    p_m, p_d = pair(K_P)
    hi_r = max(ys, key=lambda y: tab[K_R][MKT][y])

    base = (f"국가데이터처 가계금융복지조사 소득분배지표"
            f"(KOSIS {ORG}/{TBL}), 소득 연도 {ys[0]}~{last}년. "
            f"균등화 소득 기준.")
    yearnote = (f"연도는 소득 연도입니다. {last}년 값은 "
                f"{int(last) + 1}년 조사에서 나온 {last}년 1년치 "
                f"소득입니다. 자산 차트는 조사 연도로 라벨을 달기 때문에 "
                f"한 해 어긋납니다.")
    eqnote = ("균등화 소득입니다. 가구 소득을 가구원 수의 제곱근으로 "
              "나눠 1인 가구와 4인 가구를 견줄 수 있게 맞춘 값입니다. "
              "가구당 평균 소득과 다릅니다.")

    it_gini = {
        "id": C_GINI, "labels": ys,
        "series": [g_m, g_d],
        "seriesNames": ["시장소득(세전)", "처분가능소득(세후)"],
        "seriesColors": [PRE, POST],
        "unit": "지수", "vizType": "line",
        "source": base + " 0이면 완전 평등, 1이면 완전 불평등. 단위: 지수.",
        "sourceUrl": URL,
        "notes": [
            f"{last}년 시장소득 {tab[K_G][MKT][last]}, 처분가능소득 "
            f"{tab[K_G][DSP][last]}입니다. {prevy}년에는 "
            f"{tab[K_G][MKT][prevy]}과 {tab[K_G][DSP][prevy]}였습니다.",
            "두 선의 간격이 정부 재분배의 크기입니다. 세금과 공적이전을 "
            "거치면서 줄어든 만큼입니다.",
            f"{last}년은 세전이 "
            f"{tab[K_G][MKT][last] - tab[K_G][MKT][prevy]:+.3f} "
            f"움직였는데 세후는 "
            f"{tab[K_G][DSP][last] - tab[K_G][DSP][prevy]:+.3f}에 "
            f"그쳤습니다. 세전이 나빠진 만큼 재분배가 받아냈습니다.",
            eqnote,
            "순자산 지니계수와 다릅니다. 순자산 쪽은 0.6을 넘습니다. "
            "자산이 소득보다 훨씬 불평등합니다.",
            yearnote,
            "이 표는 2011년부터입니다. 가계동향조사로 낸 옛 지니계수와 "
            "이어 붙이면 안 됩니다. 조사가 다릅니다.",
        ],
        "revised": ymd,
    }

    it_ratio = {
        "id": C_RATIO, "labels": ys,
        "series": [r_d, r_m],
        "seriesNames": ["처분가능소득(세후)", "시장소득(세전)"],
        "seriesColors": [POST, PRE],
        "unit": "배", "vizType": "line",
        "source": base + " 상위 20% 평균을 하위 20% 평균으로 나눈 값. "
                         "단위: 배.",
        "sourceUrl": URL,
        "notes": [
            f"{last}년 시장소득 {tab[K_R][MKT][last]}배, 처분가능소득 "
            f"{tab[K_R][DSP][last]}배입니다. {prevy}년에는 "
            f"{tab[K_R][MKT][prevy]}배와 {tab[K_R][DSP][prevy]}배였습니다.",
            f"시장소득 배율은 {hi_r}년 {tab[K_R][MKT][hi_r]}배가 이 표에서 "
            f"가장 높습니다.",
            f"세후 배율은 {ys[0]}년 {tab[K_R][DSP][ys[0]]}배에서 "
            f"{last}년 {tab[K_R][DSP][last]}배로 거의 움직이지 "
            f"않았습니다. 같은 기간 세전 배율은 "
            f"{tab[K_R][MKT][ys[0]]}배에서 {tab[K_R][MKT][last]}배가 "
            f"됐습니다.",
            "상위 20%의 평균을 하위 20%의 평균으로 나눈 값입니다. "
            "중간 60%는 들어가지 않습니다.",
            eqnote,
            yearnote,
        ],
        "revised": ymd,
    }

    it_pov = {
        "slide": S_POV, "category": "복지와 사회 안전망",
        "title": "상대적 빈곤율",
        "labels": ys,
        "series": [p_m, p_d],
        "seriesNames": ["시장소득(세전)", "처분가능소득(세후)"],
        "seriesColors": [PRE, POST],
        "unit": "%", "vizType": "line",
        "source": base + " 균등화 중위소득의 50%에 못 미치는 인구의 "
                         "비율. 단위: %.",
        "sourceUrl": URL,
        "notes": [
            f"{last}년 시장소득 {tab[K_P][MKT][last]}%, 처분가능소득 "
            f"{tab[K_P][DSP][last]}%입니다. 세금과 공적이전이 "
            f"{tab[K_P][MKT][last] - tab[K_P][DSP][last]:.1f}%포인트를 "
            f"걷어냈습니다.",
            "중위소득의 절반에 못 미치는 사람의 비율입니다. 절대적인 "
            "가난의 크기가 아니라 가운데에서 얼마나 멀어졌는지를 "
            "재는 지표입니다.",
            "중위소득이 오르면 같은 소득이어도 빈곤층으로 분류될 수 "
            "있습니다. 경기가 좋아 전체 소득이 오를 때 이 비율이 함께 "
            "오르기도 합니다.",
            eqnote,
            yearnote,
        ],
        "updated": ymd,
    }

    for it in (it_gini, it_ratio, it_pov):
        print(f"\n  {it.get('id') or it['slide']} {len(ys)}점 "
              f"{ys[0]}~{ys[-1]}")
        for s, nm in zip(it["series"], it["seriesNames"]):
            print(f"    {nm}: {s[0]} -> {s[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 overrides.json 과 manual.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    for it in (it_gini, it_ratio):
        ov.setdefault(it["id"], {}).update(it)
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    prev = idx.get(S_POV)
    if prev:
        keep = {k: prev[k] for k in ("id",) if k in prev}
        prev.clear()
        prev.update(it_pov)
        prev.update(keep)
    else:
        doc["items"].append(it_pov)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> overrides.json 과 manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

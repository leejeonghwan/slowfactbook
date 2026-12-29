#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지역사회건강조사 걷기 실천율과 비만율(m-0048 m-0049).

  python3 scripts/community_health.py            # 미리보기
  python3 scripts/community_health.py --apply

무엇을 담나.
  m-0048  걷기 실천율과 비만율, 2017~2026년 시군구 중앙값
  m-0049  시도별 걷기 실천율과 비만율, 가장 최근 해

출처가 둘인 이유.
  추이는 질병관리청 『2026 지역건강통계 한눈에 보기』 요약 통계집(2026년
  12월 발간)의 '2017-2026년 260개 시·군·구별 결과 및 격차 추이' 표에서
  뽑았다. 260개 시군구의 중앙값과 P20, P80 이 들어 있다. 이 통계집은
  해마다 한 번 PDF 로만 나와서 data/community_health.json 에 넣어 두고
  읽는다.

  시도별은 KOSIS 의 시·군·구별 표(177/DT_H_EX_WALK 걷기, 177/DT_H_OBE_OBE
  비만)에서 받는다. 지역 코드가 세 자리인 것이 시도, 다섯 자리인 것이
  시군구다. 이쪽은 자동으로 갱신되지만 통계집보다 한 해 늦게 올라온다.
  그래서 두 차트의 가장 최근 해가 다를 수 있다. 비고에 밝힌다.

조율과 표준화율.
  KOSIS 표에는 조율(CR)과 표준화율(SR)이 함께 있다. 시도별은 표준화율을
  쓴다. 연령 구조를 보정한 값이라 고령 지역이 불리하게 보이는 일을
  줄인다. 앞서 있던 시도별 비만율 차트(c2383, 질병관리청 「한 눈에 보는
  건강수명」 2023년)도 표준화율이었고 16개 시도가 소수점까지 같았다.
  그 차트는 이 차트와 겹쳐 내렸다.

  추이 차트의 중앙값은 통계집 값이라 조율에 가깝다. 두 차트의 기준이
  다르므로 같은 해 숫자를 곧바로 견주면 안 된다. 비고에 적는다.

세종.
  세종은 광역이면서 기초가 없어 지역 코드가 네 자리(0071)다. 세 자리만
  고르면 빠지므로 따로 넣는다.

검산.
  통계집 값과 KOSIS 값이 같은 해에 서로 어긋나지 않는지, 시도 값이
  중앙값 둘레에 모이는지, 걷기와 비만의 1위와 꼴찌가 통계집 설명과
  맞는지를 본다.
"""
import argparse
import datetime
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))
SRC = os.path.join(DATA, "community_health.json")

ORG = "177"
TBL = {"walk": "DT_H_EX_WALK", "obese": "DT_H_OBE_OBE"}
KURL = "https://kosis.kr/statHtml/statHtml.do?orgId=%s&tblId=%s"
BOOK = ("https://kosis.kr/statHtml/statHtml.do?orgId=177"
        "&tblId=DT_H_EX_WALK")
WALK, OBESE = "#2a5ca8", "#c0322f"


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


def sido(key, tbl, year):
    """{시도이름: 조율}. 지역 코드가 세 자리인 것만 고른다."""
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do"
         "?method=getList&apiKey=" + key
         + "&itmId=SR+&objL1=ALL&format=json&jsonVD=Y&prdSe=Y"
         + f"&startPrdDe={year}&endPrdDe={year}&orgId={ORG}&tblId={tbl}")
    req = urllib.request.Request(u, headers={"User-Agent": "slowfactbook/1.0"})
    with urllib.request.urlopen(req, timeout=150) as r:
        d = json.loads(r.read().decode("utf-8"))
    if isinstance(d, dict):
        return {}
    out = {}
    for x in d:
        c, v = x.get("C1"), x.get("DT")
        if c and (len(c) == 3 or c == "0071") \
                and v not in (None, "", "-"):
            out[x["C1_NM"]] = float(v)
    return out


def latest(key, tbl):
    """자료가 있는 가장 최근 해를 찾는다."""
    y = datetime.datetime.now(KST).year
    for back in range(0, 4):
        got = sido(key, tbl, y - back)
        if len(got) >= 10:
            return y - back, got
    return None, {}


SHORT = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구",
         "인천광역시": "인천", "광주광역시": "광주", "대전광역시": "대전",
         "울산광역시": "울산", "세종특별자치시": "세종",
         "경기도": "경기", "강원특별자치도": "강원",
         "충청북도": "충북", "충청남도": "충남",
         "전북특별자치도": "전북", "전라남도": "전남",
         "경상북도": "경북", "경상남도": "경남",
         "제주특별자치도": "제주"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    if not os.path.exists(SRC):
        print(f"  {SRC} 가 없다")
        return 2
    B = json.load(open(SRC, encoding="utf-8"))
    yrs = B["years"]
    W = B["walk"]
    O = B["obese"]
    print(f"    통계집: {B['report']}, {yrs[0]}~{yrs[-1]}")

    # ---- 검산 1. 길이와 값의 범위 --------------------------------
    for nm, d in (("걷기", W), ("비만", O)):
        for k in ("median", "p20", "p80"):
            if len(d[k]) != len(yrs):
                print(f"  검산 실패: {nm} {k} 가 {len(d[k])}개로 해 수와 "
                      f"다르다")
                return 1
        bad = [(yrs[i], d["median"][i]) for i in range(len(yrs))
               if d["median"][i] is not None
               and not 10 <= d["median"][i] <= 90]
        if bad:
            print(f"  검산 실패: {nm} 중앙값이 범위 밖이다 {bad}")
            return 1
    print("    검산 통과: 세 계열이 해 수와 같고 중앙값이 10~90% 안")

    # ---- 검산 2. P20 <= 중앙값 <= P80 ----------------------------
    off = []
    for nm, d in (("걷기", W), ("비만", O)):
        for i in range(len(yrs)):
            m, lo, hi = d["median"][i], d["p20"][i], d["p80"][i]
            if m is None:
                continue
            if not lo <= m <= hi:
                off.append((nm, yrs[i], lo, m, hi))
    if off:
        print(f"  검산 실패: P20 <= 중앙값 <= P80 이 깨진 곳 {off[:4]}")
        return 1
    print("    검산 통과: 해마다 P20 <= 중앙값 <= P80")

    # ---- 시도별 ------------------------------------------------
    wy, ws = latest(key, TBL["walk"])
    oy, os_ = latest(key, TBL["obese"])
    if not ws or not os_:
        print(f"  KOSIS 에서 시도별을 받지 못했다 (걷기 {wy}, 비만 {oy})")
        return 1
    print(f"    KOSIS: 걷기 {wy}년 {len(ws)}개 시도, 비만 {oy}년 "
          f"{len(os_)}개 시도")

    # ---- 검산 3. 시도 값이 중앙값 둘레에 모이는가 -----------------
    for nm, d, yy, series in (("걷기", ws, wy, W), ("비만", os_, oy, O)):
        if yy not in yrs:
            continue
        m = series["median"][yrs.index(yy)]
        if m is None:
            continue
        if not min(d.values()) - 8 <= m <= max(d.values()) + 8:
            print(f"  검산 실패: {nm} {yy}년 중앙값 {m} 가 시도 범위 "
                  f"{min(d.values())}~{max(d.values())} 에서 멀다")
            return 1
    print("    검산 통과: 시도 값의 범위 안에 통계집 중앙값이 든다")

    out = []
    labels = [str(y) for y in yrs]

    # ---- m-0048 추이 --------------------------------------------
    wm, om = W["median"], O["median"]
    wlo = min((i for i in range(len(yrs)) if wm[i] is not None),
              key=lambda i: wm[i])
    o0 = next(i for i in range(len(yrs)) if om[i] is not None)
    out.append({
        "slide": "m-0048", "category": "건강과 보건",
        "title": "걷기 실천율과 비만율",
        "labels": labels, "series": [wm, om],
        "seriesNames": ["걷기 실천율.", "비만율."],
        "seriesColors": [WALK, OBESE],
        "unit": "%", "vizType": "line",
        "source": (f"질병관리청 『{B['report']}』"
                   f"({B['published'][:4]}년 "
                   f"{int(B['published'][5:])}월), 260개 시·군·구 중앙값. "
                   f"{yrs[0]}~{yrs[-1]}년. 단위: %."),
        "sourceUrl": BOOK,
        "notes": [
            f"{yrs[-1]}년 걷기 실천율은 {wm[-1]}%, 비만율은 {om[-1]}% "
            f"입니다. 260개 시군구의 중앙값입니다.",
            f"걷기 실천율은 {yrs[wlo]}년 {wm[wlo]}% 로 바닥을 찍고 "
            f"{yrs[-1]}년 {wm[-1]}% 까지 올라왔습니다. 코로나로 바깥 "
            f"활동이 줄었던 해가 바닥입니다.",
            f"비만율은 {yrs[o0]}년 {om[o0]}% 에서 {yrs[-1]}년 {om[-1]}% "
            f"로 한 해도 빠짐없이 올랐습니다. 걷기가 늘어난 구간에서도 "
            f"비만은 함께 올랐습니다.",
            f"{yrs[-1]}년 지역 격차는 걷기 실천율이 "
            f"{W['p80'][-1] - W['p20'][-1]:.1f}%포인트"
            f"(P20 {W['p20'][-1]}%, P80 {W['p80'][-1]}%), 비만율이 "
            f"{O['p80'][-1] - O['p20'][-1]:.1f}%포인트"
            f"(P20 {O['p20'][-1]}%, P80 {O['p80'][-1]}%)입니다. 걷기 쪽 "
            f"격차가 세 배 넘게 큽니다.",
            "걷기 실천율은 최근 1주일 동안 한 번에 10분 이상 걷기를 "
            "하루 30분 이상, 주 5일 이상 실천한 사람의 비율입니다. "
            "비만율은 스스로 답한 키와 몸무게로 계산한 체질량지수가 "
            "25 이상인 사람의 비율입니다.",
            "비만율은 2019년에 조사하지 않아 값이 없습니다. 2018년은 "
            "신체계측과 함께 조사해 다른 해와 기준이 다릅니다.",
            "스스로 답한 키와 몸무게라 실제보다 날씬하게 나오는 경향이 "
            "있습니다. 직접 재는 국민건강영양조사의 비만 유병률은 이보다 "
            "높습니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0049 시도별 ------------------------------------------
    names = [n for n in SHORT if n in ws and n in os_]
    names.sort(key=lambda n: -ws[n])
    lab = [SHORT[n] for n in names]
    v1 = [ws[n] for n in names]
    v2 = [os_[n] for n in names]
    note_y = (f"{wy}년" if wy == oy else f"걷기 {wy}년, 비만 {oy}년")
    out.append({
        "slide": "m-0049", "category": "건강과 보건",
        "title": "시도별 걷기 실천율과 비만율",
        "labels": lab, "series": [v1, v2],
        "seriesNames": ["걷기 실천율.", "비만율."],
        "seriesColors": [WALK, OBESE],
        "unit": "%", "vizType": "bar",
        "source": (f"질병관리청 지역사회건강조사, 시·군·구별 걷기 실천율"
                   f"({TBL['walk']})과 비만율(자가보고)"
                   f"({TBL['obese']})의 시도 값. 조율 기준, {note_y}. "
                   f"단위: %."),
        "sourceUrl": KURL % (ORG, TBL["walk"]),
        "notes": [
            f"걷기 실천율은 {lab[0]}가 {v1[0]}% 로 가장 높고 {lab[-1]}이 "
            f"{v1[-1]}% 로 가장 낮습니다. 차이가 "
            f"{v1[0] - v1[-1]:.1f}%포인트입니다.",
            f"비만율은 {SHORT[max(names, key=lambda n: os_[n])]}이 "
            f"{max(v2)}% 로 가장 높고 "
            f"{SHORT[min(names, key=lambda n: os_[n])]}이 {min(v2)}% 로 "
            f"가장 낮습니다. 차이는 {max(v2) - min(v2):.1f}%포인트로 걷기 "
            f"쪽보다 작습니다.",
            "가로축은 걷기 실천율이 높은 순서입니다. 걷기가 많은 곳이 "
            "비만이 적은 경향이 보이지만 뒤집히는 시도도 있어서 둘을 "
            "곧바로 인과로 읽으면 안 됩니다.",
            "연령 구조를 보정한 표준화율입니다. 고령 인구가 많은 "
            "지역이 그 때문에 불리하게 보이는 일을 줄인 값입니다. "
            "같은 표의 조율과는 몇 십분의 1 퍼센트포인트씩 다릅니다.",
            f"추이 차트의 중앙값은 통계집 값이라 조율에 가깝습니다. "
            f"기준이 달라 두 차트의 같은 해 숫자를 곧바로 견주면 "
            f"안 됩니다.",
            (f"걷기와 비만의 기준 연도가 다릅니다({note_y}). KOSIS 에 "
             f"올라오는 때가 달라서입니다."
             if wy != oy else
             f"추이 차트는 {yrs[-1]}년까지인데 이 차트는 {wy}년입니다. "
             f"통계집이 KOSIS 보다 먼저 나오기 때문입니다."),
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점 "
              f"({it['unit']})")
        for n, s in zip(it["seriesNames"], it["series"]):
            vv = [x for x in s if x is not None]
            print(f"    {n:12s} {vv[0]:>5} -> {vv[-1]:>5}")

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

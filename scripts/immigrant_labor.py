#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""외국인 취업자와 체류자격별 구성(m-0064, m-0065).

  KOSIS_API_KEY=... python3 scripts/immigrant_labor.py          # 미리보기
  KOSIS_API_KEY=... python3 scripts/immigrant_labor.py --apply

출처.
  국가데이터처 「이민자 체류실태 및 고용조사」. 상주인구 기준으로
  해마다 5월에 조사하고 12월에 낸다. 외국인과 귀화허가자를 묶어
  '이민자'로 부르고, 15세 이상만 센다.

  경제활동인구조사(고용동향)와는 다른 조사다. 그쪽은 내국인을 포함한
  전체 가구를 보고 이쪽은 이민자만 따로 본다.

무엇을 담나.
  m-0064 외국인 취업자 수와 고용률, 실업률. 사람 수는 왼쪽 축에
         만 명으로, 두 비율은 오른쪽 축에 %로 그린다.
  m-0065 체류자격별 취업자 구성. 어떤 비자로 들어온 사람이 얼마나
         일하는지 쌓아 그린다.

검산.
  체류자격 여덟 칸의 합이 표가 적은 합계와 1000명 안에서 맞는지
  해마다 본다(원자료가 천 명 단위로 반올림돼 있다). 고용률이
  취업자를 15세 이상 인구로 나눈 값과 맞는지도 본다.
"""
import argparse
import datetime
import json
import os
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

ORG = "101"
T_SUM, T_VISA = "DT_2FA001F", "DT_2FB001F"
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={T_SUM}"
URL2 = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={T_VISA}"

# (칸 이름, 항목 코드, 색). 아래부터 쌓인다.
VISA = [
    ("비전문취업(E-9)", "T200", "#2a5ca8"),
    ("방문취업(H-2)", "T300", "#6e91c4"),
    ("재외동포(F-4)", "T600", "#7a9a4a"),
    ("영주(F-5)", "T700", "#4f7030"),
    ("결혼이민(F-6)", "T800", "#c87d3f"),
    ("전문인력(E-1~E-7)", "T400", "#e0a63c"),
    ("유학생(D-2, D-4)", "T500", "#c0322f"),
    ("기타", "T900", "#9a9a9a"),
]


def call(key, tbl, itm, **obj):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": tbl, "prdSe": "Y",
         "startPrdDe": "2012", "endPrdDe": "2035", "itmId": itm}
    q.update(obj)
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=200).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS {tbl}: {str(d)[:200]}")
    out = {}
    for r in d:
        if r.get("DT") in ("", None):
            continue
        out.setdefault(r["ITM_NM"], {})[int(r["PRD_DE"])] = float(r["DT"])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    # 대상별 10 = 외국인, 성별 0 = 계
    s = call(key, T_SUM, "T100+T111+T220+T230+", objL1="10+", objL2="0+")
    pop = s["15세 이상 인구"]
    emp = s["· 취업자"]
    rate = s["고용률"]
    unemp = s["실업률"]
    yrs = sorted(set(pop) & set(emp) & set(rate) & set(unemp))
    print(f"    경제활동 총괄: {yrs[0]}~{yrs[-1]}년 {len(yrs)}해")

    # ---- 검산 1. 고용률이 취업자/인구 와 맞는가 ------------------
    off = [(y, round(emp[y] / pop[y] * 100, 1), rate[y]) for y in yrs
           if abs(emp[y] / pop[y] * 100 - rate[y]) > 0.3]
    if off:
        print(f"  검산 실패: 고용률이 취업자를 인구로 나눈 값과 다르다 "
              f"{off[:3]}")
        return 1
    print(f"    검산 통과: {len(yrs)}해 모두 고용률이 취업자를 15세 이상 "
          f"인구로 나눈 값과 0.3%포인트 안에서 같다")

    v = call(key, T_VISA, "+".join(["T100"] + [c for _, c, _ in VISA]) + "+",
             objL1="100+")
    tot = v["합계"]
    vy = sorted(set(tot).intersection(*[set(v[n]) for n, _, _ in
                                        [(k, c, col) for k, c, col in VISA]
                                        if n in v]))
    cols = {}
    for nm, code, _ in VISA:
        hit = [k for k in v if k != "합계" and
               (code == "T200" and "E-9" in k or code == "T300" and "H-2" in k
                or code == "T400" and "E-1" in k or code == "T500" and "D-2" in k
                or code == "T600" and "F-4" in k or code == "T700" and "F-5" in k
                or code == "T800" and "F-6" in k or code == "T900" and k == "기타")]
        if not hit:
            print(f"  {nm} 칸을 찾지 못했다 (받은 항목 {sorted(v)})")
            return 1
        cols[nm] = v[hit[0]]
    vy = sorted(set(tot).intersection(*[set(c) for c in cols.values()]))
    print(f"    체류자격별 취업자: {vy[0]}~{vy[-1]}년 {len(vy)}해")

    # ---- 검산 2. 여덟 칸의 합이 표의 합계와 같은가 ---------------
    off = [(y, round(sum(cols[n][y] for n in cols), 1), tot[y]) for y in vy
           if abs(sum(cols[n][y] for n in cols) - tot[y]) > 1.0]
    if off:
        print(f"  검산 실패: 여덟 칸의 합이 표의 합계와 다르다 {off[:3]}")
        return 1
    print(f"    검산 통과: {len(vy)}해 모두 여덟 칸의 합이 표의 합계와 "
          f"1000명 안에서 같다")

    # ---- 검산 3. 두 표의 취업자가 같은가 -------------------------
    both = [y for y in yrs if y in tot]
    off = [(y, emp[y], tot[y]) for y in both if abs(emp[y] - tot[y]) > 1.0]
    if off:
        print(f"  검산 실패: 두 표의 취업자 수가 다르다 {off[:3]}")
        return 1
    print(f"    검산 통과: {len(both)}해 모두 두 표의 취업자 수가 같다")

    out = []
    last = yrs[-1]

    # ---- m-0064 취업자와 고용률 ----------------------------------
    e = [round(emp[y] / 10, 1) for y in yrs]       # 천 명 -> 만 명
    r = [rate[y] for y in yrs]
    un = [unemp[y] for y in yrs]
    uhi = max(range(len(yrs)), key=lambda i: un[i])
    out.append({
        "slide": "m-0064", "category": "노동",
        "title": "외국인 취업자와 고용률",
        "labels": [str(y) for y in yrs], "series": [e, r, un],
        "seriesNames": ["취업자.", "고용률.", "실업률."],
        "seriesColors": ["#2a5ca8", "#c87d3f", "#c0322f"],
        "seriesKinds": ["bar", "line", "line"],
        "seriesAxes": [0, 1, 1],
        "unit": "만 명", "vizType": "combo", "yMin": 0, "y1Min": 0,
        "source": (f"국가데이터처 이민자 체류실태 및 고용조사, 15세 이상 "
                   f"상주 외국인. {yrs[0]}~{last}년, 해마다 5월 기준. "
                   f"왼쪽 축은 취업자(만 명), 오른쪽 축은 고용률과 "
                   f"실업률(%)."),
        "sourceUrl": URL,
        "notes": [
            f"{last}년 외국인 취업자는 {e[-1]:,.0f}만 명입니다. 15세 이상 "
            f"외국인 인구 {pop[last] / 10:,.0f}만 명의 {r[-1]:.1f}%입니다. "
            f"{yrs[0]}년 {e[0]:,.0f}만 명에서 {e[-1] / e[0]:.1f}배가 "
            f"됐습니다.",
            f"고용률은 {yrs[0]}년 {r[0]:.1f}%에서 {last}년 {r[-1]:.1f}%로 "
            f"{r[0] - r[-1]:.1f}%포인트 내려왔습니다. 취업자가 늘어난 "
            f"것은 일하는 비율이 올라가서가 아니라 사람이 늘어서입니다. "
            f"유학생처럼 일을 덜 하는 자격으로 들어오는 몫이 늘어난 "
            f"영향도 있습니다.",
            f"실업률은 {yrs[uhi]}년 {un[uhi]:.1f}%가 가장 높았고 {last}년 "
            f"{un[-1]:.1f}%입니다.",
            "경제활동인구조사(고용동향)와는 다른 조사입니다. 그쪽은 "
            "내국인을 포함한 전체 가구를 보고 이쪽은 상주 외국인만 따로 "
            "봅니다. 두 조사의 숫자를 섞어 쓰면 안 됩니다.",
            "석 달 미만 단기 체류자는 빠집니다. 등록하지 않은 사람도 "
            "조사 틀에 들어오지 않습니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0065 체류자격별 구성 ----------------------------------
    ser = [[round(cols[nm][y] / 10, 1) for y in vy] for nm, _, _ in VISA]
    names = [nm for nm, _, _ in VISA]
    idx = {nm: i for i, nm in enumerate(names)}
    grow = max(names, key=lambda n: (ser[idx[n]][-1] / ser[idx[n]][0])
               if ser[idx[n]][0] else 0)
    top = sorted(((ser[idx[n]][-1], n) for n in names), reverse=True)[:3]
    out.append({
        "slide": "m-0065", "category": "노동",
        "title": "체류자격별 외국인 취업자",
        "labels": [str(y) for y in vy], "series": ser,
        "seriesNames": [n + "." for n in names],
        "seriesColors": [c for _, _, c in VISA],
        "unit": "만 명", "vizType": "area", "yMin": 0,
        "source": (f"국가데이터처 이민자 체류실태 및 고용조사, 체류자격별 "
                   f"취업자(외국인). {vy[0]}~{vy[-1]}년, 해마다 5월 기준. "
                   f"단위: 만 명."),
        "sourceUrl": URL2,
        "notes": [
            f"{vy[-1]}년 외국인 취업자 {tot[vy[-1]] / 10:,.0f}만 명 가운데 "
            + ", ".join(f"{n} {x:,.0f}만 명" for x, n in top)
            + " 순으로 많습니다.",
            f"가장 빨리 늘어난 칸은 {grow}입니다. {vy[0]}년 "
            f"{ser[idx[grow]][0]:,.1f}만 명에서 {vy[-1]}년 "
            f"{ser[idx[grow]][-1]:,.1f}만 명이 됐습니다.",
            f"방문취업(H-2)은 {vy[0]}년 {ser[idx['방문취업(H-2)']][0]:,.1f}만 "
            f"명에서 {vy[-1]}년 {ser[idx['방문취업(H-2)']][-1]:,.1f}만 명으로 "
            f"줄었습니다. 재외동포가 F-4 로 옮겨 간 몫이 큽니다.",
            "쌓아 그린 그림이라 띠의 높이를 다 더하면 그해 외국인 취업자 "
            "전체가 됩니다. 여덟 칸의 합이 표의 합계와 맞는 것을 "
            "확인했습니다.",
            "비자 종류지 하는 일이 아닙니다. 같은 일을 해도 어떤 자격으로 "
            "들어왔는지에 따라 칸이 갈립니다.",
            "석 달 미만 단기 체류자는 빠집니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점 "
              f"({it['labels'][0]}~{it['labels'][-1]})")
        for n, sv in zip(it["seriesNames"], it["series"]):
            print(f"    {n:20s} {sv[0]:>8,.1f} -> {sv[-1]:>8,.1f}")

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
    raise SystemExit(main())

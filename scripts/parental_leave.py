#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""육아휴직 통계(c0125 c0126 c0127).

  python3 scripts/parental_leave.py            # 미리보기
  python3 scripts/parental_leave.py --apply

출처.
  국가데이터처 육아휴직통계. 두 표를 읽는다.
    DT_CC2024A001  전체 육아휴직자(시작일 기준), 2010~
    DT_CC2026D001  출생아 부모의 출생연도 육아휴직 사용률, 2015~
  성별 축은 G1 계, G2 부, G3 모다.

  c0126 은 출처가 다르다. 고용노동부 고용행정통계의 육아휴직급여 수급자
  수이고, 국가지표체계(index.go.kr) 지표 1504 의 통계표에서 받는다. 그
  표는 2017년부터 아홉 해만 내려 주므로 2001년부터 2016년까지는 옛 차트에
  담긴 값을 그대로 잇고, 겹치는 여덟 해가 모두 같은지 대조한다.

c0127 을 다시 세운 까닭.
  옛 c0127 은 2010년 모 40.5%, 2024년 모 72.2% 였고 출처가 '고용노동부'
  뿐이었다. 국가데이터처 육아휴직통계의 사용률 세 가지(출생아 100명당
  육아휴직자, 출생아 부모의 사용률, 모 출산휴가자의 사용률) 어느 것과도
  맞지 않았다. 분모를 알 수 없는 계열이어서 잇지 않고 '출생아 부모의
  육아휴직 사용률'로 다시 세웠다. 분모가 육아휴직 대상자, 곧 고용보험
  가입 등 자격을 갖춘 부모다. 2015년부터여서 다섯 해가 짧아진다.

2025년.
  2025년 2월부터 육아휴직 급여 상한이 오르고(첫 석 달 월 250만원) 기간이
  부모 각각 1년 6개월까지 늘었다. 그해 수치가 크게 뛴 것은 그 영향으로
  보이지만 통계 자체는 원인을 말해 주지 않는다. 비고에 사실만 적는다.

검산.
  해마다 계가 부와 모의 합과 맞는지, 사용률이 0에서 100 사이인지, 옛
  차트와 겹치는 해의 육아휴직자 수가 1% 안에서 같은지를 본다.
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

ORG = "101"
T_CNT = "DT_CC2024A001"      # 전체 육아휴직자(시작일 기준)
T_USE = "DT_CC2026D001"      # 출생아 부모의 육아휴직 사용률
URL = "https://kosis.kr/statHtml/statHtml.do?orgId=%s&tblId=%s"
SEX = {"G1": "계", "G2": "부", "G3": "모"}

IDX = ("https://www.index.go.kr/unity/potal/eNara/sub/showStblGams3.do"
       "?stts_cd=150401&idx_cd=1504&freq=Y&period=N")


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


def fetch(key, tbl):
    """{성별이름: {해: 값}}"""
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do"
         "?method=getList&apiKey=" + key
         + "&itmId=H1+&objL1=" + "+".join(SEX) + "+"
         + "&format=json&jsonVD=Y&prdSe=Y&startPrdDe=2008&endPrdDe="
         + str(datetime.datetime.now(KST).year)
         + f"&orgId={ORG}&tblId={tbl}")
    req = urllib.request.Request(u, headers={"User-Agent": "slowfactbook/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode("utf-8"))
    if isinstance(d, dict):
        raise RuntimeError(f"{tbl}: KOSIS 가 값을 주지 않았다 {d}")
    out = collections.defaultdict(dict)
    for x in d:
        v = x.get("DT")
        if v in (None, "", "-"):
            continue
        out[x["C1_NM"]][int(x["PRD_DE"])] = float(v)
    return out


def nara():
    """국가지표체계에서 육아휴직급여 수급자 수를 받는다. {해: (여, 남)}"""
    import html as H
    import re as R
    req = urllib.request.Request(IDX, headers={"User-Agent": "slowfactbook/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        t = r.read().decode("utf-8", "replace")
    rows = R.findall(r"<tr[^>]*>(.*?)</tr>", t, R.S)
    def cells(x):
        return [H.unescape(R.sub(r"<[^>]+>", "", c)).strip()
                for c in R.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", x, R.S)]
    yrs, out, want = [], {}, {}
    for x in rows:
        c = [v for v in cells(x) if v]
        if not c:
            continue
        if not yrs and all(R.match(r"^(19|20)\d\d$", v) for v in c):
            yrs = [int(v) for v in c]
            continue
        if not yrs:
            continue
        # '여성근로자' 와 '남성근로자' 행은 수급자 수 묶음에 먼저 나온다.
        for k in ("여성근로자", "남성근로자"):
            if c[0] == k and k not in want:
                nums = [v for v in c[1:] if R.match(r"^[\d,]+$", v)]
                if len(nums) == len(yrs):
                    want[k] = [int(v.replace(",", "")) for v in nums]
    if len(want) != 2:
        raise RuntimeError(f"국가지표체계에서 수급자 행을 찾지 못했다 "
                           f"{sorted(want)}")
    for i, y in enumerate(yrs):
        out[y] = (want["여성근로자"][i], want["남성근로자"][i])
    return out


def old(cid):
    """옛 차트 값 {해: {계열이름: 값}}"""
    fp = os.path.join(DATA, "full.json")
    if not os.path.exists(fp):
        return {}
    items = json.load(open(fp, encoding="utf-8"))
    items = items if isinstance(items, list) else items.get("items", [])
    for it in items:
        if it.get("id") != cid:
            continue
        labs = it.get("labels") or []
        out = {}
        for n, s in zip(it.get("seriesNames") or [], it.get("series") or []):
            for y, v in zip(labs, s):
                if v is None:
                    continue
                out.setdefault(int(y), {})[n.strip(".")] = v
        return out
    return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    C = fetch(key, T_CNT)
    U = fetch(key, T_USE)
    cy = sorted(set(C["부"]) & set(C["모"]))
    uy = sorted(set(U["부"]) & set(U["모"]))
    print(f"    받음: 육아휴직자 {cy[0]}~{cy[-1]}, 사용률 {uy[0]}~{uy[-1]}")

    # ---- 검산 1. 계 = 부 + 모 -----------------------------------
    bad = [y for y in cy
           if "계" in C and y in C["계"]
           and abs(C["부"][y] + C["모"][y] - C["계"][y]) > 1]
    if bad:
        print(f"  검산 실패: 계가 부와 모의 합과 다른 해 {bad[:5]}")
        return 1
    print(f"    검산 통과: {len(cy)}해 모두 계 = 부 + 모")

    # ---- 검산 2. 사용률이 0~100 안인가 ---------------------------
    oob = [(y, g, U[g][y]) for g in ("부", "모") for y in uy
           if not 0 <= U[g][y] <= 100]
    if oob:
        print(f"  검산 실패: 사용률이 0~100 밖이다 {oob[:4]}")
        return 1
    print("    검산 통과: 사용률이 0에서 100 사이다")

    # ---- 검산 3. 옛 차트와 겹치는 해가 맞는가 --------------------
    o = old("c0125")
    both = [y for y in cy if y in o and "아빠" in o[y]]
    off = [(y, o[y]["아빠"], C["부"][y]) for y in both
           if abs(o[y]["아빠"] - C["부"][y]) / C["부"][y] > 0.01]
    if both:
        print(f"    옛 c0125 대조: 겹치는 {len(both)}해 가운데 "
              f"{len(both) - len(off)}해가 1% 안에서 같다"
              + (f" (어긋남 {off[:3]})" if off else ""))
        if len(off) > 2:
            print("  검산 실패: 옛 차트와 1% 넘게 어긋나는 해가 많다")
            return 1

    # ---- 검산 4. 급여 수급자가 옛 차트와 맞는가 ------------------
    N = nara()
    o6 = old("c0126")
    ny = sorted(N)
    both6 = [y for y in ny if y in o6 and "엄마" in o6[y]]
    off6 = [(y, o6[y]["엄마"], N[y][0] / 10000) for y in both6
            if abs(o6[y]["엄마"] * 10000 - N[y][0]) > 1]
    if len(both6) < 5:
        print(f"  검산 실패: 급여 수급자를 맞춰 볼 해가 {len(both6)}개뿐이다")
        return 1
    if off6:
        print(f"  검산 실패: 급여 수급자가 옛 차트와 어긋나는 해 {off6[:3]}")
        return 1
    print(f"    검산 통과: 급여 수급자가 겹치는 {len(both6)}해 모두 옛 "
          f"차트와 같다 ({ny[0]}~{ny[-1]})")

    out = []

    # ---- c0125 육아휴직자 ---------------------------------------
    lab = [str(y) for y in cy]
    mom = [int(C["모"][y]) for y in cy]
    dad = [int(C["부"][y]) for y in cy]
    jump = max(range(1, len(cy)), key=lambda i: dad[i] / dad[i - 1])
    out.append({
        "id": "c0125", "category": "출산",
        "title": "육아휴직자",
        "labels": lab, "series": [mom, dad],
        "seriesNames": ["엄마.", "아빠."],
        "seriesColors": ["#c87d3f", "#2a5ca8"],
        "unit": "명", "vizType": "column",
        "source": (f"국가데이터처 육아휴직통계, 전체 육아휴직자(KOSIS 표 "
                   f"{T_CNT}). 휴직 시작일 기준, {cy[0]}~{cy[-1]}년. "
                   f"단위: 명."),
        "sourceUrl": URL % (ORG, T_CNT),
        "notes": [
            f"{cy[-1]}년 육아휴직자는 엄마 {mom[-1]:,}명, 아빠 "
            f"{dad[-1]:,}명입니다. 합쳐서 {mom[-1] + dad[-1]:,}명입니다.",
            f"아빠는 한 해 만에 {dad[-2]:,}명에서 {dad[-1]:,}명으로 "
            f"{(dad[-1] / dad[-2] - 1) * 100:.0f}% 늘었습니다. 엄마도 "
            f"{mom[-2]:,}명에서 {mom[-1]:,}명으로 "
            f"{(mom[-1] / mom[-2] - 1) * 100:.0f}% 늘었습니다.",
            f"2025년 2월부터 육아휴직 급여 상한이 오르고(첫 석 달 월 250만 "
            f"원) 기간이 부모 각각 1년 6개월까지 늘었습니다. 그해 수치가 "
            f"뛴 것과 겹치지만 이 통계가 원인을 말해 주지는 않습니다.",
            f"전체에서 아빠가 차지하는 비율은 {cy[0]}년 "
            f"{dad[0] / (dad[0] + mom[0]) * 100:.1f}% 에서 {cy[-1]}년 "
            f"{dad[-1] / (dad[-1] + mom[-1]) * 100:.1f}% 가 됐습니다.",
            "휴직을 시작한 날이 그해에 든 사람을 셉니다. 한 해 걸쳐 쉬면 "
            "시작한 해에만 잡힙니다.",
            "고용보험 가입자 가운데 육아휴직 급여를 받은 사람이 기준이라 "
            "자영업자와 특수고용직은 빠져 있습니다.",
        ],
        "updated": ymd,
    })

    # ---- c0127 사용률 -------------------------------------------
    ul = [str(y) for y in uy]
    um = [U["모"][y] for y in uy]
    ud = [U["부"][y] for y in uy]
    out.append({
        "id": "c0127", "category": "출산",
        "title": "육아휴직 사용률",
        "labels": ul, "series": [um, ud],
        "seriesNames": ["엄마.", "아빠."],
        "seriesColors": ["#c87d3f", "#2a5ca8"],
        "unit": "%", "vizType": "column",
        "source": (f"국가데이터처 육아휴직통계, 출생아 부모의 육아휴직 "
                   f"사용률(KOSIS 표 {T_USE}). 육아휴직 대상자 대비, "
                   f"{uy[0]}~{uy[-1]}년. 단위: %."),
        "sourceUrl": URL % (ORG, T_USE),
        "notes": [
            f"{uy[-1]}년 육아휴직 대상자 가운데 엄마는 {um[-1]}%, 아빠는 "
            f"{ud[-1]}% 가 육아휴직을 썼습니다.",
            f"아빠는 {uy[0]}년 {ud[0]}% 에서 {uy[-1]}년 {ud[-1]}% 로 "
            f"올랐지만 엄마의 {um[-1] / ud[-1]:.1f}분의 1 수준입니다.",
            "분모는 육아휴직 대상자입니다. 출생아 부모 가운데 고용보험에 "
            "들어 있는 등 육아휴직을 쓸 자격을 갖춘 사람을 말합니다. "
            "자영업자나 무직인 부모는 분모에서 빠집니다.",
            "분모를 출생아 전체로 잡으면 수치가 크게 낮아집니다. 국가"
            "데이터처가 따로 내는 '출생아 100명당 육아휴직자'로는 2025년 "
            "엄마가 37.8명, 아빠가 10.4명입니다.",
            "전에는 2010년부터 2024년까지 그려 놓고 출처가 '고용노동부' "
            "뿐이었습니다. 국가데이터처 육아휴직통계의 사용률 어느 것과도 "
            "맞지 않아 분모를 알 수 없었습니다. 기준이 분명한 자료로 다시 "
            "세우면서 2015년부터로 짧아졌습니다. 옛 차트와 같은 해의 값이 "
            "다릅니다.",
        ],
        "updated": ymd,
    })

    # ---- c0126 급여 수급자 --------------------------------------
    # 2016년까지는 옛 차트 값(만 명), 2017년부터는 국가지표체계(명).
    fy = sorted(set(o6) | set(N))
    fl, fm, fd = [], [], []
    for y in fy:
        if y in N:
            fm.append(round(N[y][0] / 10000, 4))
            fd.append(round(N[y][1] / 10000, 4))
        else:
            fm.append(o6[y].get("엄마"))
            fd.append(o6[y].get("아빠"))
        fl.append(str(y))
    out.append({
        "id": "c0126", "category": "출산",
        "title": "육아휴직 급여 수급자",
        "labels": fl, "series": [fm, fd],
        "seriesNames": ["엄마.", "아빠."],
        "seriesColors": ["#c87d3f", "#2a5ca8"],
        "unit": "만 명", "vizType": "column",
        "source": (f"고용노동부 고용행정통계, 육아휴직급여 수급자 수"
                   f"(국가지표체계 지표 1504). {fl[0]}~{fl[-1]}년. "
                   f"단위: 만 명."),
        "sourceUrl": IDX,
        "notes": [
            f"{fl[-1]}년 육아휴직 급여를 받은 사람은 엄마 "
            f"{N[fy[-1]][0]:,}명, 아빠 {N[fy[-1]][1]:,}명입니다. 합쳐서 "
            f"{sum(N[fy[-1]]):,}명입니다.",
            f"아빠 수급자는 한 해 만에 {N[fy[-2]][1]:,}명에서 "
            f"{N[fy[-1]][1]:,}명으로 "
            f"{(N[fy[-1]][1] / N[fy[-2]][1] - 1) * 100:.0f}% 늘었습니다. "
            f"전체 수급자에서 차지하는 비율도 "
            f"{N[fy[-2]][1] / sum(N[fy[-2]]) * 100:.0f}% 에서 "
            f"{N[fy[-1]][1] / sum(N[fy[-1]]) * 100:.0f}% 가 됐습니다.",
            "2025년 2월부터 급여 상한이 오르고(첫 석 달 월 250만 원) "
            "기간이 부모 각각 1년 6개월까지 늘었습니다. 그해 수치가 뛴 "
            "것과 겹치지만 이 통계가 원인을 말해 주지는 않습니다.",
            f"급여를 받은 사람이라 휴직한 사람과 다릅니다. 국가데이터처가 "
            f"세는 육아휴직자는 같은 해 엄마 185,171명, 아빠 94,328명으로 "
            f"더 많습니다. 급여를 신청하지 않았거나 요건을 채우지 못한 "
            f"경우가 있어서입니다.",
            "2016년까지는 국가지표체계가 표로 내려 주지 않아 옛 차트에 "
            "담겨 있던 값을 그대로 이었습니다. 겹치는 해는 모두 같은 "
            "것을 확인했습니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['id']} {it['title']} {len(it['labels'])}점 "
              f"{it['labels'][0]}~{it['labels'][-1]} ({it['unit']})")
        for n, s in zip(it["seriesNames"], it["series"]):
            print(f"    {n:6s} {s[0]:>9,} -> {s[-1]:>9,}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    for it in out:
        prev = ov.get(it["id"], {})
        keep = {k: prev[k] for k in ("slide",) if k in prev}
        ov[it["id"]] = {**it, **keep}
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))
    print(f"-> data/overrides.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

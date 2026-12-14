#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""분만과 출산 — 자연분만과 제왕절개, 산모 연령, 연령대별 제왕절개율.

  KOSIS_API_KEY=... python3 scripts/delivery_stats.py            # 미리보기
  KOSIS_API_KEY=... python3 scripts/delivery_stats.py --apply

두 기관의 자료를 쓴다. 섞어 읽지 않도록 어느 차트가 어느 표에서 오는지
여기 적어 둔다.

  건강보험심사평가원
    DT_LEE_55A  요양기관 소재지별 분만 진료비 심사실적
                전국 '계' 에서 자연분만과 제왕절개 건수를 가져온다.
                브이백은 자연분만 안에 든 하위 분류라 더하지 않는다.
    DT_LEE_56   초·경산별 분만 진료비 심사실적
                연령대 축이 있어 연령대별 제왕절개율을 낼 수 있다.
  국가데이터처
    DT_1B80A01  성/모의 연령(각세)/출산순위별 출생
                산모 연령 분포는 출생통계에서 온다.

심평원의 분만 건수와 출생통계의 출생아 수는 서로 다른 숫자다. 심평원은
건강보험이 닿는 분만 '건' 을 세고, 출생통계는 신고된 출생아를 센다.
쌍둥이는 분만 한 건에 출생아 둘이다. 두 계열을 한 차트에 겹치지 말 것.

50세 이상 분만은 한 해 열 건 안팎이라 비율이 요동친다. 40대에 합친다.

대조해서 어긋나면 아무것도 쓰지 않고 멈춘다.
"""
import argparse, datetime, json, os, re, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

T55, T56, T80 = "DT_LEE_55A", "DT_LEE_56", "DT_1B80A01"
U55 = "https://kosis.kr/statHtml/statHtml.do?orgId=354&tblId=DT_LEE_55A"
U56 = "https://kosis.kr/statHtml/statHtml.do?orgId=354&tblId=DT_LEE_56"
U80 = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1B80A01"
ALL_KOR = "1535413102140022HB2.00"      # DT_LEE_55A 의 전국 '계'
BLUE, RED, GREEN, ORANGE = "#2a5ca8", "#c0322f", "#4f8a4a", "#e0a63c"
BANDS = ["19세 이하", "20~29세", "30~39세", "40세 이상"]

T_BIRTH = "자연분만과 제왕절개 건수"
T_AGE = "산모 연령 분포"
T_RATE = "연령대별 제왕절개 비율"


def kos(org, tbl, **kw):
    q = {"method": "getList", "apiKey": os.environ["KOSIS_API_KEY"], "format": "json",
         "jsonVD": "Y", "orgId": org, "tblId": tbl, "prdSe": "Y",
         "startPrdDe": "2014", "endPrdDe": "2099"}
    q.update(kw)
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=180).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS {tbl}: {str(d)[:140]}")
    return d


def num(v):
    if v in (None, "", "-"):
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


def pull():
    # 1) 분만 건수
    deliv = {}
    for x in kos("354", T55, itmId="ALL", objL1=ALL_KOR, objL2="ALL"):
        v = num(x.get("DT"))
        if v is not None:
            deliv.setdefault(x["C2_NM"].strip(), {})[x["PRD_DE"]] = v
    # 2) 연령대별
    age = {}
    for x in kos("354", T56, itmId="ALL", objL1="ALL", objL2="ALL", objL3="ALL"):
        v = num(x.get("DT"))
        if v is not None:
            age[(x["C1_NM"].strip(), x["C2_NM"].strip(), x["C3_NM"].strip(),
                 x["PRD_DE"])] = v
    # 3) 산모 연령별 출생아
    birth = {}
    for x in kos("101", T80, itmId="T1+", objL1="0+", objL2="ALL", objL3="00+"):
        v = num(x.get("DT"))
        if v is not None:
            birth.setdefault(x["PRD_DE"], {})[x["C2_NM"].strip()] = v
    return deliv, age, birth


def band_of(nm):
    """출생통계의 연령 칸 이름을 네 구간으로."""
    if nm == "계":
        return None
    if nm == "15세미만":
        return "19세 이하"
    g = re.match(r"(\d+)\s*-\s*(\d+)세", nm)
    lo = int(g.group(1)) if g else None
    if lo is None:
        g2 = re.match(r"(\d+)", nm)
        if g2 and "이상" in nm and int(g2.group(1)) >= 40:
            return "40세 이상"
        return None
    return ("19세 이하" if lo < 20 else "20~29세" if lo < 30
            else "30~39세" if lo < 40 else "40세 이상")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    if not os.environ.get("KOSIS_API_KEY"):
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")

    deliv, age, birth = pull()
    yrs = sorted(set(deliv["분만건수"]) & set(birth)
                 & {k[3] for k in age})
    if len(yrs) < 8:
        raise SystemExit(f"세 표가 겹치는 해가 {len(yrs)}개뿐입니다 — 쓰지 않습니다.")
    last = yrs[-1]
    print(f"분만 통계 {yrs[0]} ~ {last} ({len(yrs)}해)")

    # 검산 1. 자연분만 + 제왕절개 = 분만건수.
    # 브이백(제왕절개 뒤 자연분만)은 자연분만 안에 든 하위 분류여서 더하지 않는다.
    for y in yrs:
        s = deliv["자연분만"][y] + deliv["제왕절개"][y]
        if abs(s - deliv["분만건수"][y]) > 1:
            raise SystemExit(f"{y}년 자연분만+제왕절개 {s:.0f} 이 분만건수 "
                             f"{deliv['분만건수'][y]:.0f} 과 어긋납니다.")
        if deliv["브이백(VBAC)"][y] > deliv["자연분만"][y]:
            raise SystemExit(f"{y}년 브이백이 자연분만보다 많습니다.")
    print(f"  자연분만+제왕절개 = 분만건수 — {len(yrs)}해 모두 일치")

    # 검산 2. 출생통계 네 구간 합이 '계' 와 0.1% 안에서 맞아야 한다(차이는 연령 미상).
    agg = {}
    for y in yrs:
        o = dict.fromkeys(BANDS, 0.0)
        for nm, v in birth[y].items():
            b = band_of(nm)
            if b:
                o[b] += v
        agg[y] = o
        tot = birth[y].get("계")
        if tot and abs(sum(o.values()) - tot) > tot * 0.001:
            raise SystemExit(f"{y}년 연령 구간 합이 계와 {sum(o.values())-tot:.0f} 어긋납니다.")
    print(f"  산모 연령 구간 합 vs 출생아 계 — 0.1% 안에서 일치")

    # 검산 3. 연령대별 분만 건수의 합이 전체와 맞아야 한다.
    def ab(a, kind, y):
        return age.get((a, "분만건수", kind, y), 0.0)

    rate = {}
    for y in yrs:
        tot_c = ab("계", "계", y)
        s = sum(ab(a, "계", y) for a in
                ("19세 이하", "20 ~ 29", "30 ~ 39", "40 ~ 49", "50세 이상"))
        if tot_c and abs(s - tot_c) > max(5, tot_c * 0.001):
            raise SystemExit(f"{y}년 연령별 분만 합 {s:.0f} 이 계 {tot_c:.0f} 과 어긋납니다.")
        o = {}
        for b, keys in [("19세 이하", ["19세 이하"]), ("20~29세", ["20 ~ 29"]),
                        ("30~39세", ["30 ~ 39"]), ("40세 이상", ["40 ~ 49", "50세 이상"])]:
            t = sum(ab(a, "계", y) for a in keys)
            c = sum(ab(a, "제왕절개", y) for a in keys)
            o[b] = round(c / t * 100, 1) if t else None
        rate[y] = o
    print(f"  연령별 분만 건수 합 vs 계 — {len(yrs)}해 모두 일치")

    nat = [round(deliv["자연분만"][y] / 1e4, 2) for y in yrs]
    cs = [round(deliv["제왕절개"][y] / 1e4, 2) for y in yrs]
    print(f"\n  {last}년 자연분만 {nat[-1]}만 건, 제왕절개 {cs[-1]}만 건 "
          f"(제왕절개율 {cs[-1]/(nat[-1]+cs[-1])*100:.1f}%)")
    print(f"  {last}년 연령대별 제왕절개율: "
          + ", ".join(f"{b} {rate[last][b]}%" for b in BANDS))
    print(f"  {last}년 산모 연령: "
          + ", ".join(f"{b} {agg[last][b]:,.0f}명" for b in BANDS))

    items = [
        {"title": T_BIRTH, "category": "인구 구조", "vizType": "line", "labels": yrs,
         "series": [nat, cs], "seriesNames": ["자연분만.", "제왕절개."],
         "seriesColors": [BLUE, RED], "unit": "만 건",
         "source": (f"건강보험심사평가원 분만 진료비 심사실적(KOSIS 표 {T55}), 전국. "
                    f"{yrs[0]}~{last}. 단위: 만 건."),
         "sourceUrl": U55,
         "notes": [
             "건강보험이 닿는 분만을 '건'으로 센 값입니다. 출생아 수와는 다릅니다. "
             "쌍둥이는 분만 한 건에 출생아가 둘입니다.",
             f"제왕절개가 자연분만을 넘어선 것은 2019년입니다. {last}년에는 "
             f"자연분만 {nat[-1]}만 건, 제왕절개 {cs[-1]}만 건으로 제왕절개가 "
             f"{cs[-1]/nat[-1]:.1f}배입니다.",
             "브이백(제왕절개 뒤 자연분만)은 자연분만 안에 들어 있는 하위 "
             "분류입니다. 한 해 400~1,700건으로 적어 따로 그리지 않았습니다.",
             f"{last}년에 전체 분만은 줄었는데 제왕절개 건수는 오히려 늘었습니다."]},
        {"title": T_AGE, "category": "인구 구조", "vizType": "stacked_bar", "labels": yrs,
         "series": [[round(agg[y][b]) for y in yrs] for b in BANDS],
         "seriesNames": [b + "." for b in BANDS],
         "seriesColors": ["#1f3d7a", GREEN, ORANGE, RED], "unit": "명",
         "source": (f"국가데이터처 인구동향조사, 모의 연령별 출생(KOSIS 표 {T80}). "
                    f"{yrs[0]}~{last}. 단위: 명."),
         "sourceUrl": U80,
         "notes": [
             "출생아를 어머니 나이로 나눈 것입니다. 분만 건수가 아니라 출생아 "
             "수입니다.",
             f"20대 출산이 {yrs[0]}년 {agg[yrs[0]]['20~29세']:,.0f}명에서 {last}년 "
             f"{agg[last]['20~29세']:,.0f}명으로 줄었습니다. 같은 기간 40세 이상은 "
             f"{agg[yrs[0]]['40세 이상']:,.0f}명에서 {agg[last]['40세 이상']:,.0f}명이 "
             "됐습니다.",
             "네 구간을 더한 값은 출생아 수보다 조금 적습니다. 어머니 나이가 미상인 "
             "경우가 해마다 100~300명 있습니다."]},
        {"title": T_RATE, "category": "인구 구조", "vizType": "line", "labels": yrs,
         "series": [[rate[y][b] for y in yrs] for b in BANDS],
         "seriesNames": [b + "." for b in BANDS],
         "seriesColors": [BLUE, GREEN, ORANGE, RED], "unit": "%",
         "source": (f"건강보험심사평가원 초·경산별 분만 진료비 심사실적"
                    f"(KOSIS 표 {T56}), 분만 건수 대비 제왕절개 건수. "
                    f"{yrs[0]}~{last}. 단위: %."),
         "sourceUrl": U56,
         "notes": [
             "나이가 많을수록 제왕절개가 많지만, 모든 연령대에서 함께 오르고 "
             "있습니다. 고령 산모가 늘어난 것만으로는 설명되지 않습니다.",
             f"{last}년에 20대도 {rate[last]['20~29세']}%, 30대는 "
             f"{rate[last]['30~39세']}%입니다. {yrs[0]}년에는 각각 "
             f"{rate[yrs[0]]['20~29세']}%, {rate[yrs[0]]['30~39세']}%였습니다.",
             "50세 이상 분만은 한 해 열 건 안팎이라 비율이 요동칩니다. 40대에 "
             "합쳤습니다.",
             "분만 건수 대비 제왕절개 건수입니다. 브이백은 분모에 들어 있고 "
             "분자에는 없습니다."]},
    ]

    mnp = os.path.join(DATA, "manual.json")
    mn = json.load(open(mnp, encoding="utf-8"))
    cur = mn["items"]
    stamp = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    print()
    for it in items:
        ex = next((x for x in cur if x.get("title") == it["title"]), None)
        print(f"  {it['title']:24} {it['labels'][0]}~{it['labels'][-1]} "
              f"({len(it['labels'])}칸) {'갱신' if ex else '새로 추가'}")

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    nxt = max([int(str(x["slide"]).split("-")[-1]) for x in cur
               if str(x.get("slide", "")).startswith("m-")] or [0])
    for it in items:
        it["updated"] = stamp
        ex = next((x for x in cur if x.get("title") == it["title"]), None)
        if ex:
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            ex.clear()
            ex.update({**it, **keep})
            print(f"   갱신: {keep.get('slide')} {it['title']}")
        else:
            nxt += 1
            it["slide"] = "m-%04d" % nxt
            cur.append(it)
            print(f"   추가: {it['slide']} {it['title']}")
    with open(mnp, "w", encoding="utf-8") as fh:
        json.dump(mn, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("-> data/manual.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

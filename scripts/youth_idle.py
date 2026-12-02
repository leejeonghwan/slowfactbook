#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""청년 실업자와 쉬었음 인구(c0049).

  python3 scripts/youth_idle.py            # 미리보기
  python3 scripts/youth_idle.py --apply

이 차트는 어댑터가 없어 2026년 2월에서 멈춰 있었다. 같은 조사에서 받는
c0092(연령대별 쉬었음)와 c2196(쉬었음 전체)은 2026년 10월까지 와 있었다.

어디서 가져왔는가. 둘 다 15~29세이고 원 단위는 천 명이라 만 명으로 고친다.
  실업자    KOSIS 101/DT_1DA7002S 연령별 경제활동인구 총괄, itmId T40,
            연령 코드 75(15~29세). 2000년 1월부터.
  쉬었음    KOSIS 101/DT_1DA7147S 비경제활동인구, itmId T50,
            연령 코드 75, 활동상태 코드 905(쉬었음). 2003년 1월부터.

2000년 앞 여섯 달이 바뀐다.
  기존 차트의 실업자는 2000년 1~6월이 지금 공표값보다 2.0~3.7만 명 적었다.
  2000년 7월부터는 소수점 둘째 자리까지 맞는다. 경제활동인구조사가 실업자를
  가리는 구직기간 기준을 1주에서 4주로 바꾼 시점이 2000년 6월이다. 그 앞은
  옛 기준 값이 남아 있었던 것으로 보인다. 4주 기준이 실업자를 더 넓게 잡아
  값이 커진다. 한 선 안에서 기준이 갈리면 안 되므로 전 구간을 지금 기준으로
  다시 쓴다.

쉬었음 계열은 2003년 1월부터만 있다. 그 앞은 비운다.

읽을 때 주의할 것.
  두 계열 모두 계절이 크게 작용한다. 졸업과 입사가 겹치는 2월과 3월이 해마다
  가장 높다. 그래서 인접한 달끼리 견주면 안 되고 한 해 전 같은 달과 봐야
  한다. 이 차트는 계절조정을 하지 않은 원계열이다.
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

CID = "c0049"
ORG = "101"
AGE = "75"                                  # 15~29세
# (이름, 표, 항목, objL2, 시작 달)
SER = [("실업자", "DT_1DA7002S", "T40", None, "200001"),
       ("‘쉬었음’ 인구", "DT_1DA7147S", "T50", "905", "200301")]
URL = (f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}"
       f"&tblId=DT_1DA7002S")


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


def pull(key, tbl, itm, o2, tries=3):
    p = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": tbl,
         "itmId": itm + "+", "objL1": AGE + "+", "format": "json",
         "jsonVD": "Y", "prdSe": "M", "startPrdDe": "200001",
         "endPrdDe": "203512"}
    if o2:
        p["objL2"] = o2 + "+"
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(p, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')}")
            v = {r["PRD_DE"]: round(float(r["DT"]) / 10, 2) for r in d
                 if r.get("DT") not in (None, "", "-")}
            if len(v) < 200:
                raise RuntimeError(f"{len(v)}달뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{tbl} {itm} 를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}
    o = old.get(CID)
    if not o:
        print(f"  {CID} 를 찾지 못했다")
        return 1

    got = []
    for nm, tbl, itm, o2, _ in SER:
        v = pull(key, tbl, itm, o2)
        ks = sorted(v)
        print(f"    {nm}: {len(ks)}달 {ks[0]}~{ks[-1]} (끝달 {v[ks[-1]]}만 명)")
        got.append(v)

    # 두 계열의 끝달이 같아야 한다. 다르면 한쪽만 늘어나 그림이 어긋난다.
    ends = [max(v) for v in got]
    if len(set(ends)) != 1:
        print(f"  검산 실패: 계열마다 끝달이 다르다 {ends}")
        return 1
    end = ends[0]

    months = []
    y, m = 2000, 1
    while f"{y}{m:02d}" <= end:
        months.append(f"{y}{m:02d}")
        m += 1
        if m > 12:
            y, m = y + 1, 1
    labs = [f"{x[:4]}-{x[4:]}" for x in months]

    # ---- 검산. 기존 값이 재현되는가 -------------------------------
    oldL = [str(x) for x in o["labels"]]
    ok = True
    for i, (nm, _, _, _, start) in enumerate(SER):
        api = got[i]
        hit = tot = 0
        gaps = []
        for l, x in zip(oldL, o["series"][i]):
            if x is None:
                continue
            key2 = l.replace("-", "")
            # 2000년 6월까지의 실업자는 옛 구직기간 기준이라 뺀다.
            if i == 0 and key2 <= "200006":
                continue
            tot += 1
            av = api.get(key2)
            if av is not None and abs(av - x) <= 0.051:
                hit += 1
            elif len(gaps) < 5:
                gaps.append((l, x, av))
        if tot < 150 or hit != tot:
            print(f"  검산 실패: {nm} 기존 {hit}/{tot} 만 일치 {gaps}")
            ok = False
        else:
            print(f"    검산 재현: {nm} 기존 {tot}달이 모두 일치")
    if not ok:
        return 1

    # 옛 기준으로 바뀌는 구간을 적어 둔다
    shift = []
    for l, x in zip(oldL, o["series"][0]):
        k2 = l.replace("-", "")
        if x is not None and k2 <= "200006" and got[0].get(k2) is not None:
            shift.append((l, x, got[0][k2]))

    series = []
    for i, (nm, _, _, _, start) in enumerate(SER):
        series.append([got[i].get(x) for x in months])

    last_une, last_idl = series[0][-1], series[1][-1]
    # 한 해 전 같은 달
    prev = f"{int(end[:4]) - 1}{end[4:]}"
    p_une, p_idl = got[0].get(prev), got[1].get(prev)
    peak = max(range(len(months)), key=lambda i: series[1][i] or 0)

    out = {
        "id": CID, "title": "청년 실업자와 쉬었음 인구",
        "labels": labs, "series": series,
        "seriesNames": [nm for nm, *_ in SER],
        "unit": "만 명", "vizType": "line",
        "source": (f"국가데이터처 경제활동인구조사. 15~29세 실업자"
                   f"(KOSIS {ORG}/DT_1DA7002S)와 쉬었음 인구"
                   f"(KOSIS {ORG}/DT_1DA7147S). 월별 원계열, "
                   f"{labs[0]}~{labs[-1]}. 단위: 만 명."),
        "sourceUrl": URL,
        "notes": [
            f"{labs[-1]} 청년 실업자는 {last_une}만 명, 쉬었음 인구는 "
            f"{last_idl}만 명입니다. 한 해 전 같은 달과 견주면 실업자는 "
            f"{last_une - p_une:+.2f}만 명, 쉬었음은 "
            f"{last_idl - p_idl:+.2f}만 명 움직였습니다."
            if p_une is not None and p_idl is not None else
            f"{labs[-1]} 청년 실업자는 {last_une}만 명, 쉬었음 인구는 "
            f"{last_idl}만 명입니다.",
            f"쉬었음 인구가 가장 많았던 달은 {labs[peak]}의 "
            f"{series[1][peak]}만 명입니다.",
            "실업자는 일할 뜻이 있고 구직 활동을 한 사람이라 경제활동인구에 "
            "들어가고, 쉬었음은 구직 활동을 하지 않아 비경제활동인구로 "
            "빠집니다. 그래서 쉬었음이 늘면 실업률은 오히려 내려갑니다. "
            "두 선을 함께 봐야 하는 이유입니다.",
            "계절이 크게 작용합니다. 졸업과 입사가 겹치는 2월과 3월이 "
            "해마다 가장 높습니다. 인접한 달끼리 견주지 말고 한 해 전 같은 "
            "달과 봐야 합니다. 계절조정을 하지 않은 원계열입니다.",
            "쉬었음 인구는 2003년 1월부터만 공표됩니다. 그 앞은 비어 "
            "있습니다.",
            (f"2000년 1~6월 실업자를 지금 공표값으로 고쳤습니다. "
             f"경제활동인구조사가 실업자를 가리는 구직기간 기준을 1주에서 "
             f"4주로 바꾼 것이 2000년 6월입니다. 그 앞 여섯 달에 옛 기준 "
             f"값이 남아 있어 "
             f"{shift[0][1]}만 명이 {shift[0][2]}만 명으로 올라가는 식으로 "
             f"바뀌었습니다. 4주 기준이 실업자를 더 넓게 잡습니다."
             if shift else
             "구직기간 기준이 바뀐 2000년 6월 앞뒤를 한 기준으로 "
             "맞췄습니다."),
        ],
        "updated": ymd,
    }

    print(f"\n  {CID} {len(labs)}점 {labs[0]}~{labs[-1]} "
          f"(전 {len(oldL)}점 {oldL[-1]})")
    print(f"    끝달: 실업자 {last_une}만 명, 쉬었음 {last_idl}만 명")
    if shift:
        print(f"    옛 기준으로 바뀌는 달 {len(shift)}개: "
              + ", ".join(f"{l} {x}->{n}" for l, x, n in shift))
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    ov.setdefault(CID, {}).update(out)
    ov[CID].pop("revised", None)
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))
    print("-> data/overrides.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

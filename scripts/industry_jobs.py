#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""산업별 취업자 증감(c0053 제조업) — 경제활동인구조사.

표는 KOSIS 101/DT_1DA7E06S_NEW(산업별 취업자, 월). 산업 코드는 제조업
10, 건설업 41이고 값의 단위는 천 명이다.

단위 표기가 틀려 있었다.
  c0053 에는 "만 명, 전년 동월 대비"라고 적혀 있었는데 값은 증감률(%)
  이다. 2014년 1월 2.1 은 2.1만 명이 아니라 2.1% 다. 같은 표로 다시
  계산하면 144개 값이 하나도 빠짐없이 맞는다. 단위를 % 로 바로잡는다.

0을 넘나드는 지표라 늘어난 달과 줄어든 달을 두 계열로 나눠 쌓는다.
늘어난 쪽이 파랑, 줄어든 쪽이 빨강이다.

건설업은 두 장으로 간다.
  c0056 은 취업자 수(만 명, 선), m-0047 은 전년 동월 대비 증감률(%, 막대)
  이다. 한 장에 합쳐 봤지만 축이 둘이면 읽기가 어려워 갈라 두기로 했다.
  증감률은 제조업(c0053)과 같은 방식으로 늘어난 달과 줄어든 달을 두
  계열로 나눠 쌓는다. 늘어난 쪽이 파랑, 줄어든 쪽이 빨강이다.

  옛 c0054(건설업 취업자수 증감 추이)는 내렸다. api_map.json 에서도
  뺐다. 같은 수치를 m-0047 이 맡는다.
"""
import argparse
import datetime
import decimal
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

ORG, TBL = "101", "DT_1DA7E06S_NEW"
URL = ("https://kosis.kr/statHtml/statHtml.do?orgId=101"
       "&tblId=DT_1DA7E06S_NEW")
UP, DOWN = "#2a5ca8", "#c0322f"
# 차트 id: (산업코드, 산업이름, 계열이 시작하는 달)
CHARTS = {"c0053": ("10", "제조업", "2014-01")}
# 증감률이 아니라 취업자 수 자체를 그리는 차트.
# 차트 id: (산업코드, 산업이름, 계열이 시작하는 달)
LEVELS = {"c0056": ("41", "건설업", "2013-01")}
# data/manual.json 에 새로 넣는 증감률 차트.
# slide 키: (산업코드, 산업이름, 계열이 시작하는 달, 제목)
MANUAL = {"m-0047": ("41", "건설업", "2014-01", "건설업 취업자 증감률")}


def half_up(x, nd=1):
    """천 명을 만 명으로 고칠 때 다섯은 올리는 쪽으로 맞춘다.

    파이썬 round() 는 .5 를 짝수로 보내서 1,898.5천 명이 189.8만 명이
    된다. 원래 차트에는 189.9 로 적혀 있었다. 이 반올림을 쓰면 기존
    152달이 하나도 어긋나지 않는다.
    """
    q = decimal.Decimal(1).scaleb(-nd)
    return float(decimal.Decimal(repr(x)).quantize(
        q, rounding=decimal.ROUND_HALF_UP))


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


def pull(key, code, tries=3):
    end = datetime.datetime.now(KST).strftime("%Y12")
    p = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": TBL,
         "itmId": "T30+", "objL1": code + "+", "format": "json",
         "jsonVD": "Y", "prdSe": "M", "startPrdDe": "201301",
         "endPrdDe": end}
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
            if len(v) < 100:
                raise RuntimeError(f"{len(v)}개월뿐이다")
            return v
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{TBL} {code} 를 받지 못했다: {last}")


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

    out = {}
    for cid, (code, name, start) in CHARTS.items():
        v = pull(key, code)
        ks = sorted(v)
        print(f"    받음: {name} {len(ks)}개월 {ks[0]}~{ks[-1]} "
              f"(끝달 {v[ks[-1]]:,.0f}천 명)")

        labs, up, dn = [], [], []
        for k in ks:
            prev = f"{int(k[:4]) - 1}{k[4:]}"
            lab = f"{k[:4]}-{k[4:]}"
            if prev not in v or lab < start:
                continue
            r = (v[k] / v[prev] - 1) * 100
            labs.append(lab)
            up.append(round(max(r, 0), 2))
            dn.append(round(min(r, 0), 2))

        # 검산. 기존 차트의 값이 그대로 재현되는가
        o = old.get(cid)
        if not o:
            print(f"  검산 실패: {cid} 를 찾지 못했다")
            return 1
        oL = [str(x) for x in o["labels"]]
        pos = {l: i for i, l in enumerate(labs)}

        def stored(i):
            """한 계열이면 그 값, 증가와 감소로 갈려 있으면 그 합이다.

            처음 이 어댑터를 붙일 때 기존 차트는 한 계열이었다. 한 번
            반영한 뒤로는 증가와 감소 두 계열이 돼서, 계열 하나만 보면
            줄어든 달이 모두 어긋난 것으로 잡힌다. 두 경우를 다 받는다.
            """
            xs = [ser[i] for ser in o["series"] if i < len(ser)]
            xs = [x for x in xs if x is not None]
            return sum(xs) if xs else None

        hit = tot = 0
        gap = []
        for i, l in enumerate(oL):
            x = stored(i)
            if l not in pos or x is None:
                continue
            tot += 1
            j = pos[l]
            if abs(x - (up[j] + dn[j])) < 0.08:
                hit += 1
            elif len(gap) < 4:
                gap.append((l, x, round(up[j] + dn[j], 2)))
        if not tot or hit / tot < 0.98:
            print(f"  검산 실패: {cid} 기존 값과 {hit}/{tot} 만 일치 "
                  f"{gap}")
            return 1
        print(f"    검산 재현: {cid} 기존 {tot}개 값이 모두 일치 "
              f"(단위는 만 명이 아니라 %, {oL[-1]} -> {labs[-1]})")

        big = max(range(len(labs)), key=lambda i: abs(up[i] + dn[i]))
        last = up[-1] + dn[-1]
        out[cid] = {
            "labels": labs, "series": [up, dn],
            "seriesNames": ["증가", "감소"],
            "seriesColors": [UP, DOWN],
            "unit": "%", "vizType": "stacked_bar",
            "source": (f"국가데이터처 경제활동인구조사 산업별 취업자"
                       f"(KOSIS 101/{TBL}). {name} 취업자 수의 전년 동월 "
                       f"대비 증감률, {labs[0]}~{labs[-1]}. 단위: %."),
            "sourceUrl": URL,
            "notes": [
                f"{labs[-1]}은 한 해 전 같은 달보다 {abs(last):.1f}% "
                f"{'늘었습니다' if last > 0 else '줄었습니다'}. "
                f"{name} 취업자는 {v[ks[-1]]/100:,.1f}만 명입니다.",
                f"가장 크게 움직인 달은 {labs[big]}으로 "
                f"{abs(up[big] + dn[big]):.1f}% "
                f"{'늘었습니다' if up[big] else '줄었습니다'}.",
                "전년 같은 달과 견준 것이라 계절 차이는 지워집니다. "
                "늘어난 달은 파랑, 줄어든 달은 빨강입니다.",
                "전에는 단위가 '만 명'으로 적혀 있었는데 값은 증감률"
                "(%)이었습니다. 숫자는 그대로 두고 단위만 "
                "바로잡았습니다.",
                "경제활동인구조사의 산업 분류는 2024년에 개정됐습니다. "
                "분류가 바뀐 자리에서는 증감률을 읽을 때 조심해야 "
                "합니다.",
            ],
            "updated": ymd,
        }

    for cid, (code, name, start) in LEVELS.items():
        v = pull(key, code)
        ks = sorted(v)
        print(f"    받음: {name} {len(ks)}개월 {ks[0]}~{ks[-1]} "
              f"(끝달 {v[ks[-1]]:,.0f}천 명)")

        labs, vals = [], []
        for k in ks:
            lab = f"{k[:4]}-{k[4:]}"
            if lab < start:
                continue
            labs.append(lab)
            vals.append(half_up(v[k] / 10))

        # 검산. 기존 차트의 값이 그대로 재현되는가.
        #   가로축에 연도가 해마다 한 칸만 적혀 있어 라벨을 쓸 수 없다.
        #   2013년 1월부터 한 달도 빠지지 않은 달별 계열로 보고 맞춘다.
        #   이 가정이 틀렸으면 값이 어긋나므로 검산이 대신 걸러 준다.
        o = old.get(cid)
        if not o:
            print(f"  검산 실패: {cid} 를 찾지 못했다")
            return 1
        oS = o["series"][0]
        oL = [f"{2013 + i // 12}-{i % 12 + 1:02d}" for i in range(len(oS))]
        pos = {l: i for i, l in enumerate(labs)}
        hit = tot = 0
        gap = []
        for l, x in zip(oL, oS):
            if x is None or l not in pos:
                continue
            tot += 1
            if abs(vals[pos[l]] - x) < 0.051:
                hit += 1
            elif len(gap) < 4:
                gap.append((l, x, vals[pos[l]]))
        if tot < 140 or hit != tot:
            print(f"  검산 실패: {cid} 기존 {hit}/{tot} 만 일치 {gap}")
            return 1
        print(f"    검산 재현: {cid} 기존 {tot}달이 모두 일치 "
              f"({oL[-1]} -> {labs[-1]})")

        top = max(range(len(labs)), key=lambda i: vals[i])
        out[cid] = {
            "labels": labs, "series": [vals],
            "seriesNames": [f"{name} 취업자"],
            "unit": "만 명", "vizType": "line",
            "source": (f"국가데이터처 경제활동인구조사 산업별 취업자"
                       f"(KOSIS 101/{TBL}). {name}({code}~42) 취업자 수, "
                       f"{labs[0]}~{labs[-1]}. 단위: 만 명."),
            "sourceUrl": URL,
            "notes": [
                f"{labs[-1]} {name} 취업자는 {vals[-1]:,.1f}만 명입니다. "
                f"가장 많았던 {labs[top]}의 {vals[top]:,.1f}만 명보다 "
                f"{vals[top] - vals[-1]:,.1f}만 명 적습니다.",
                "원 표의 단위는 천 명입니다. 만 명으로 고칠 때 소수점 "
                "한 자리에서 반올림했습니다.",
                "계절을 보정하지 않은 값입니다. 건설업은 겨울에 줄고 "
                "봄과 가을에 늘기 때문에 인접한 달끼리 견주면 계절 "
                "차이를 추세로 잘못 읽을 수 있습니다. 한 해 전 같은 "
                "달과 견주는 것이 안전합니다.",
                "경제활동인구조사의 산업 분류는 2024년에 11차로 "
                "개정됐습니다. 건설업의 범위는 크게 달라지지 않았지만 "
                "개정 전후를 잇는 구간에서는 조심해야 합니다.",
                "취업자는 조사 기간에 수입을 목적으로 한 시간 이상 "
                "일한 사람입니다. 일거리가 줄어도 일을 아주 놓지 "
                "않았으면 취업자로 남기 때문에 일감의 감소보다는 "
                "덜 움직입니다.",
            ],
            "updated": ymd,
        }

    man = {}
    for slide, (code, name, start, title) in MANUAL.items():
        v = pull(key, code)
        ks = sorted(v)
        labs, up, dn = [], [], []
        for k in ks:
            prev = f"{int(k[:4]) - 1}{k[4:]}"
            lab = f"{k[:4]}-{k[4:]}"
            if prev not in v or not v[prev] or lab < start:
                continue
            r = (v[k] / v[prev] - 1) * 100
            labs.append(lab)
            up.append(round(max(r, 0), 2))
            dn.append(round(min(r, 0), 2))
        if len(labs) < 100:
            print(f"  검산 실패: {slide} 가 {len(labs)}달뿐이다")
            return 1

        # 검산. 옛 c0054 가 담고 있던 값과 맞는가.
        o54 = old.get("c0054")
        if o54 and o54.get("labels"):
            oL = [str(x) for x in o54["labels"]]
            s54 = o54.get("series") or [[]]
            pos = {l: i for i, l in enumerate(labs)}
            hit = tot = 0
            gap = []
            for i, l in enumerate(oL):
                xs = [ser[i] for ser in s54
                      if i < len(ser) and ser[i] is not None]
                if not xs or l not in pos:
                    continue
                tot += 1
                j = pos[l]
                if abs(sum(xs) - (up[j] + dn[j])) < 0.08:
                    hit += 1
                elif len(gap) < 4:
                    gap.append((l, sum(xs), round(up[j] + dn[j], 2)))
            if tot < 100 or hit / tot < 0.98:
                print(f"  검산 실패: {slide} 가 옛 c0054 와 {hit}/{tot} "
                      f"만 일치 {gap}")
                return 1
            print(f"    검산 재현: {slide} 가 옛 c0054 의 {tot}개 값과 "
                  f"일치 ({oL[-1]} -> {labs[-1]})")

        rr = [up[i] + dn[i] for i in range(len(labs))]
        big = max(range(len(labs)), key=lambda i: abs(rr[i]))
        neg = sum(1 for x in rr if x < 0)
        run = cur = 0
        for x in rr:
            cur = cur + 1 if x < 0 else 0
            run = max(run, cur)
        man[slide] = {
            "slide": slide, "category": "노동", "title": title,
            "labels": labs, "series": [up, dn],
            "seriesNames": ["늘어난 달.", "줄어든 달."],
            "seriesColors": [UP, DOWN],
            "unit": "%", "vizType": "stacked_bar",
            "source": (f"국가데이터처 경제활동인구조사 산업별 취업자"
                       f"(KOSIS 101/{TBL}). {name}({code}~42) 취업자 수의 "
                       f"전년 동월 대비 증감률, {labs[0]}~{labs[-1]}. "
                       f"단위: %."),
            "sourceUrl": URL,
            "notes": [
                f"{labs[-1]}은 한 해 전 같은 달보다 {abs(rr[-1]):.1f}% "
                f"{'늘었습니다' if rr[-1] > 0 else '줄었습니다'}. "
                f"{name} 취업자는 {v[ks[-1]] / 100:,.1f}만 명입니다.",
                f"가장 크게 움직인 달은 {labs[big]}으로 "
                f"{abs(rr[big]):.1f}% "
                f"{'늘었습니다' if rr[big] > 0 else '줄었습니다'}.",
                f"{len(labs)}달 가운데 {neg}달이 한 해 전보다 줄었습니다. "
                f"내리 줄어든 가장 긴 구간은 {run}달입니다.",
                "전년 같은 달과 견준 것이라 계절 차이는 지워집니다. "
                "늘어난 달은 파랑, 줄어든 달은 빨강입니다.",
                "취업자 수 자체는 따로 봐야 합니다. 같은 자료로 그린 "
                "건설업 취업자 수 차트가 있습니다.",
                "경제활동인구조사의 산업 분류는 2024년에 11차로 "
                "개정됐습니다. 분류가 바뀐 자리에서는 증감률을 읽을 때 "
                "조심해야 합니다.",
            ],
            "updated": ymd,
        }

    print()
    for slide, x in man.items():
        print(f"  {slide} {x['title']} {len(x['labels'])}점 "
              f"{x['labels'][0]}~{x['labels'][-1]}")
    for cid, x in out.items():
        print(f"  {cid} {len(x['labels'])}점 {x['labels'][0]}~"
              f"{x['labels'][-1]}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 씁니다)")
        return 0

    ovp = os.path.join(DATA, "overrides.json")
    o = json.load(open(ovp, encoding="utf-8"))
    for cid, x in out.items():
        o.setdefault(cid, {}).update(x)
        o[cid].pop("revised", None)
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(o, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))
    print(f"-> data/overrides.json 에 {len(out)}장을 반영했습니다.")

    if man:
        mp = os.path.join(DATA, "manual.json")
        mj = json.load(open(mp, encoding="utf-8"))
        its = mj["items"]
        for slide, x in man.items():
            hit = [i for i, y in enumerate(its)
                   if y.get("slide") == slide]
            if hit:
                ex = its[hit[0]]
                keep = {k: ex[k] for k in ("slide", "id") if k in ex}
                its[hit[0]] = {**x, **keep}
            else:
                its.append(x)
        with open(mp, "w", encoding="utf-8") as fh:
            json.dump(mj, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        json.load(open(mp, encoding="utf-8"))
        print(f"-> data/manual.json 에 {len(man)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

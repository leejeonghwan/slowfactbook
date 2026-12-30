#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""여성 고용률 세 장. 여성경제활동백서가 쓰는 원자료로 직접 만든다.

  m-0145 연령대별 여성 고용률, 열 해 전과 비교   이른바 M자 곡선
  c0177  연령대별 여성 고용률                   연도별, 다섯 연령대
  c0179  30대 고용률 남녀 비교                  연도별

표는 101/DT_1DA7012S '성/연령별 경제활동인구'다. 항목 T90 이 고용률이고
C1 이 성별(0 계, 2 남자, 3 여자), C2 가 연령이다. 연령에는 다섯 살 묶음과
열 살 묶음이 함께 들어 있어 섞어 쓰면 안 된다.

2026년 여성경제활동백서(성평등가족부와 고용노동부, 2026년 12월 30일)가
적은 수치와 대조했다. 여성 30~34세가 2015년 59.6%에서 2025년 75.1%,
35~39세가 54.2%에서 71.0%, 여성 전체가 50.1%에서 55.3%다. 셋 다 이 표와
소수점까지 같다. 백서를 따로 긁지 않고 이 표만 쓰는 이유다.

검산은 넷이다. 백서가 적은 세 자리가 표와 같아야 하고, 고용률이 0~100
안이어야 하고, 다섯 살 묶음이 여덟 개 다 있어야 하고, c0177 과 c0179 는
겹치는 구간이 어긋나면 건드리지 않는다.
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

ORG, TBL = "101", "DT_1DA7012S"
URL = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=" + TBL
BANDS = ["20 - 24세", "25 - 29세", "30 - 34세", "35 - 39세",
         "40 - 44세", "45 - 49세", "50 - 54세", "55 - 59세"]
SHORT = {b: b.replace(" ", "").replace("세", "") for b in BANDS}
WIDE = ["20 - 29세", "30 - 39세", "40 - 49세", "50 - 59세", "60세이상"]
# 백서가 적은 자리. 틀리면 멈춘다.
PINS = [("여자", "30 - 34세", "2015", 59.6), ("여자", "30 - 34세", "2025", 75.1),
        ("여자", "35 - 39세", "2015", 54.2), ("여자", "35 - 39세", "2025", 71.0),
        ("여자", "계", "2015", 50.1), ("여자", "계", "2025", 55.3)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    k = os.environ.get("KOSIS_API_KEY")
    if not k:
        raise SystemExit("KOSIS_API_KEY 가 없다. .env 를 읽고 다시 돌려라")
    q = {"method": "getList", "apiKey": k, "orgId": ORG, "tblId": TBL,
         "itmId": "T90+", "objL1": "0+2+3+", "objL2": "ALL",
         "format": "json", "jsonVD": "Y", "prdSe": "Y",
         "startPrdDe": "2000", "endPrdDe": "2099"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    with urllib.request.urlopen(u, timeout=150) as fh:
        rows = json.loads(fh.read().decode("utf-8"))
    if isinstance(rows, dict):
        raise SystemExit("KOSIS 오류 %s %s" % (rows.get("err"),
                                             rows.get("errMsg")))
    m = {}
    for x in rows:
        if x.get("DT") in (None, "", "-"):
            continue
        m[(x["C1_NM"], x["C2_NM"], x["PRD_DE"])] = float(x["DT"])
    years = sorted({x["PRD_DE"] for x in rows})
    last = years[-1]

    bad = [(s, b, y, v, m.get((s, b, y))) for s, b, y, v in PINS
           if m.get((s, b, y)) is None or abs(m[(s, b, y)] - v) > 0.05]
    if bad:
        print("  검산 실패: 백서가 적은 값과 다른 자리 %s" % bad[:3])
        return 1
    print("    검산 통과: 백서가 적은 여섯 자리가 표와 같다")
    off = [kk for kk, v in m.items() if not 0 <= v <= 100]
    if off:
        print("  검산 실패: 고용률이 0~100 밖인 자리 %s" % off[:3])
        return 1
    miss = [b for b in BANDS if (("여자", b, last) not in m)]
    if miss:
        print("  검산 실패: %s년에 빠진 연령 묶음 %s" % (last, miss))
        return 1
    print("    검산 통과: %s년 다섯 살 묶음 여덟 개가 모두 있고 고용률이 "
          "0~100 안에 있다" % last)

    base = str(int(last) - 10)
    out = [{
        "slide": "m-0145", "category": "젠더와 격차",
        "title": "연령대별 여성 고용률",
        "labels": [SHORT[b] for b in BANDS],
        "series": [[m.get(("여자", b, base)) for b in BANDS],
                   [m.get(("여자", b, last)) for b in BANDS]],
        "seriesNames": ["%s년." % base, "%s년." % last],
        "seriesColors": ["#b8b8b8", "#c0322f"],
        "unit": "%", "vizType": "line", "yMin": 0,
        "source": ("국가데이터처 경제활동인구조사, 성과 연령별 고용률. "
                   "%s년과 %s년. 단위: %%." % (base, last)),
        "sourceUrl": URL,
        "notes": [
            "30~34세가 %s년 %.1f%%에서 %s년 %.1f%%로, 35~39세가 %.1f%%에서 "
            "%.1f%%로 올랐습니다."
            % (base, m[("여자", "30 - 34세", base)], last,
               m[("여자", "30 - 34세", last)],
               m[("여자", "35 - 39세", base)],
               m[("여자", "35 - 39세", last)]),
            "출산과 육아로 30대에 고용률이 내려앉는 모양을 M자 곡선이라고 "
            "부릅니다. 가운데 골이 얕아졌습니다.",
            "여성 전체 고용률은 %s년 %.1f%%에서 %s년 %.1f%%입니다."
            % (base, m[("여자", "계", base)], last,
               m[("여자", "계", last)]),
            "고용률은 그 나이대 인구 가운데 일하는 사람의 비율입니다. 어떤 "
            "일자리인지는 말해 주지 않습니다.",
        ],
        "updated": ymd,
    }]
    print("\n  m-0145 연령대별 여성 고용률")
    for i, b in enumerate(BANDS):
        print("    %-8s %s년 %5.1f -> %s년 %5.1f"
              % (SHORT[b], base, out[0]["series"][0][i], last,
                 out[0]["series"][1][i]))

    # 옛 차트 둘을 뒤에 이어 붙인다
    full = json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))
    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    pool = {i["id"]: i for i in full["items"] if i.get("id")}
    plans = {}

    def extend(cid, want, pick, unit, srctxt):
        cur = {**pool.get(cid, {}), **(ov.get(cid) or {})}
        names = [str(x).strip().rstrip(".") for x in
                 (cur.get("seriesNames") or [])]
        if names != want:
            print("  %s: 계열이 %s 라 건너뛴다" % (cid, names))
            return
        labs = [str(x) for x in cur["labels"]]
        ser = [list(x) for x in cur["series"]]
        wrong = [(n, y) for j, y in enumerate(labs)
                 for k, n in enumerate(want)
                 if ser[k][j] is not None and pick(k, y) is not None
                 and abs(ser[k][j] - pick(k, y)) > 0.35]
        if wrong:
            print("  %s: 겹치는 구간 %d곳이 어긋나 건드리지 않는다 %s"
                  % (cid, len(wrong), wrong[:3]))
            return
        add = [y for y in years if y not in labs and y > labs[-1]]
        if not add:
            print("  %s: 이미 최신 (%s)" % (cid, labs[-1]))
            return
        for y in add:
            labs.append(y)
            for kk in range(len(want)):
                ser[kk].append(pick(kk, y))
        plans[cid] = {"labels": labs, "series": ser, "unit": unit,
                      "source": srctxt, "sourceUrl": URL, "updated": ymd}
        print("  %s: %s 를 붙인다 (%d점)" % (cid, ", ".join(add), len(labs)))

    extend("c0177", WIDE, lambda k, y: m.get(("여자", WIDE[k], y)), "%",
           "국가데이터처 경제활동인구조사, 연령대별 여성 고용률. 단위: %.")
    extend("c0179", ["남성", "여성"],
           lambda k, y: m.get(("남자" if k == 0 else "여자", "30 - 39세", y)),
           "%",
           "국가데이터처 경제활동인구조사, 30대 고용률. 단위: %.")

    if not a.apply:
        print("\n  (--apply 를 붙이면 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
    for it in out:
        h = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
        if h:
            ex = items[h[0]]
            same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
            if not same and ex.get("title") != it.get("title"):
                print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                      "골라라" % (it["slide"], ex.get("title")))
                return 1
            keep = {kk: ex[kk] for kk in ("slide", "id") if kk in ex}
            items[h[0]] = {**it, **keep}
        else:
            items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    if plans:
        for cid, body in plans.items():
            o = dict(ov.get(cid) or {})
            o.update(body)
            ov[cid] = o
        with open(ovp, "w", encoding="utf-8") as fh:
            json.dump(ov, fh, ensure_ascii=False, indent=1)
            fh.write("\n")
        json.load(open(ovp, encoding="utf-8"))
    print("\n-> manual 에 %d장%s 반영했습니다."
          % (len(out), (", overrides 에 " + ", ".join(sorted(plans)))
             if plans else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

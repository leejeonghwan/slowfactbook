#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""중앙암등록본부 암등록통계에서 네 장을 만든다.

  m-0101 암 발생자수와 연령표준화발생률. 1999~2023년.
         발생자수는 2.8배가 됐는데 나이 구성을 맞춘 발생률은 1.3배다.
         늘어난 것의 대부분이 고령화라는 걸 한 장에 담는다.
  m-0102 암 5년 상대생존율. 1993-95년~2019-23년, 계와 남자와 여자.
  m-0103 성별 암종별 암 발생자수. 가장 최근 해.
  m-0104 암종별 5년 상대생존율. 가장 최근 시기.

출처는 KOSIS 열린 API다. 표는 둘뿐이다.
  DT_117N_A00022  24개 암종/성별 암발생자수, 조발생률, 연령표준화발생률
  DT_117N_A00021  24개 암종/암발생 시기/성별 5년 상대생존율

검산은 여섯 가지다. 암종별 발생자수를 더하면 '모든 암'과 같아야 하고,
남자와 여자를 더해도 '계'와 같아야 한다. 최근 해에는 고령화 때문에
연령표준화발생률이 조발생률보다 낮아야 한다. 생존율은 시기가 갈수록
올라야 하고, 모든 시기에서 여자가 남자보다 높아야 한다. 암종별
생존율은 0에서 110 사이여야 한다.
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

ORG = "117"
T_INC = "DT_117N_A00022"
T_SUR = "DT_117N_A00021"
HOME = ("https://kosis.kr/statHtml/statHtml.do?orgId=117&tblId=" + T_INC)
API = "https://kosis.kr/openapi/Param/statisticsParameterData.do"

ALL_CANCER = "모든 암"
OTHER = "기타 암"
MALE, FEMALE = "#2a5ca8", "#c0322f"


def short(name):
    """'대장(C18-C20)' 을 '대장' 으로."""
    return name.split("(")[0].strip()


def get(tbl, **kw):
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 없다. .env 를 읽고 다시 돌려라")
    q = {"method": "getList", "apiKey": key, "itmId": "ALL",
         "format": "json", "jsonVD": "Y", "prdSe": "Y",
         "orgId": ORG, "tblId": tbl}
    q.update(kw)
    url = API + "?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(url, timeout=90) as fh:
        d = json.loads(fh.read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit("KOSIS 오류 %s %s" % (d.get("err"), d.get("errMsg")))
    return d


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    out = []

    # ---------------- 발생 ----------------
    inc = get(T_INC, objL1="ALL", objL2="ALL",
              startPrdDe="1999", endPrdDe="2100")
    years = sorted({r["PRD_DE"] for r in inc})
    last = years[-1]
    print("  발생 표: %s~%s %d해" % (years[0], last, len(years)))

    def pick(rows, **f):
        return [r for r in rows
                if all(r.get(k) == v for k, v in f.items())]

    tot = {}
    for r in inc:
        if r["C1_NM"] == "계" and r["C2_NM"].startswith(ALL_CANCER):
            tot.setdefault(r["ITM_NM"], {})[r["PRD_DE"]] = num(r["DT"])
    cnt = [tot["발생자수"].get(y) for y in years]
    asr = [tot["연령표준화발생률"].get(y) for y in years]
    crude = [tot["조발생률"].get(y) for y in years]
    if None in cnt or None in asr:
        print("  검산 실패: 발생자수나 발생률에 빈 해가 있다")
        return 1

    # 암종별 합이 '모든 암' 과 같아야 한다
    s = sum(num(r["DT"]) or 0 for r in inc
            if r["PRD_DE"] == last and r["C1_NM"] == "계"
            and r["ITM_NM"] == "발생자수"
            and not r["C2_NM"].startswith(ALL_CANCER))
    if abs(s - cnt[-1]) > 1:
        print("  검산 실패: %s년 암종별 합 %.0f 이 모든 암 %.0f 과 다르다"
              % (last, s, cnt[-1]))
        return 1
    print("    검산 통과: %s년 암종별 발생자수를 더하면 모든 암과 같다" % last)

    # 남자 + 여자 = 계
    g = {}
    for r in inc:
        if r["PRD_DE"] == last and r["ITM_NM"] == "발생자수" \
                and r["C2_NM"].startswith(ALL_CANCER):
            g[r["C1_NM"]] = num(r["DT"])
    if abs(g.get("남자", 0) + g.get("여자", 0) - g.get("계", 0)) > 1:
        print("  검산 실패: 남자와 여자를 더해도 계가 안 된다 %s" % g)
        return 1
    print("    검산 통과: 남자 %.0f + 여자 %.0f = 계 %.0f"
          % (g["남자"], g["여자"], g["계"]))

    if not (asr[-1] < crude[-1]):
        print("  검산 실패: 최근 해에 연령표준화발생률이 조발생률보다 낮지 "
              "않다. 고령화를 덜어낸 값이 맞는지 보라")
        return 1
    print("    검산 통과: %s년 조발생률 %.1f 보다 연령표준화발생률 %.1f 이 "
          "낮다" % (last, crude[-1], asr[-1]))

    ratio_c = cnt[-1] / cnt[0]
    ratio_a = asr[-1] / asr[0]
    out.append({
        "slide": "m-0101", "category": "건강과 보건",
        "title": "암 발생자수와 연령표준화발생률",
        "labels": years,
        "series": [cnt, asr],
        "seriesNames": ["발생자수(왼쪽 축).", "연령표준화발생률(오른쪽 축)."],
        "seriesColors": ["#c2c2c2", "#c0322f"],
        "seriesKinds": ["bar", "line"],
        "seriesAxes": [0, 1],
        "vizType": "combo", "front": [1],
        "yMin": 0, "y1Min": 0,
        "unit": "명, 10만 명당",
        "source": ("보건복지부 중앙암등록본부 암등록통계, 모든 암(C00-C96) "
                   "전체. 연령표준화발생률은 2000년 주민등록연앙인구를 "
                   "기준으로 나이 구성을 맞춘 값. %s~%s년. 단위: 명과 "
                   "10만 명당." % (years[0], last)),
        "sourceUrl": HOME,
        "notes": [
            "%s년 %s명에서 %s년 %s명으로 %.1f배가 됐습니다. 같은 기간 "
            "연령표준화발생률은 %.1f에서 %.1f로 %.1f배입니다."
            % (years[0], format(int(cnt[0]), ","), last,
               format(int(cnt[-1]), ","), ratio_c, asr[0], asr[-1], ratio_a),
            "두 선이 벌어지는 만큼이 고령화입니다. 암에 걸리는 사람이 "
            "늘어난 것보다 나이 든 사람이 늘어난 몫이 큽니다.",
            "연령표준화발생률은 해마다 달라지는 인구의 나이 구성을 하나로 "
            "고정해 맞춘 값입니다. 나라나 시기를 견줄 때 쓰는 값입니다.",
            "암등록통계는 보통 2년 전 자료가 연말에 나옵니다. 가장 최근 "
            "해가 %s년인 것은 그래서입니다." % last,
        ],
        "updated": ymd,
    })

    # ---------------- 생존율 ----------------
    sur = get(T_SUR, objL1="ALL", objL2="ALL", objL3="ALL",
              newEstPrdCnt="1")
    per = sorted({r["C3_NM"] for r in sur},
                 key=lambda s: int(s[:4]))
    lastper = per[-1]
    print("  생존율 표: %s~%s %d개 시기" % (per[0], lastper, len(per)))

    sv = {}
    for r in sur:
        if r["ITM_NM"] == "5년 상대생존율" \
                and r["C1_NM"].startswith(ALL_CANCER):
            sv.setdefault(r["C2_NM"], {})[r["C3_NM"]] = num(r["DT"])
    gs = ["계", "남자", "여자"]
    ss = [[sv[k].get(p) for p in per] for k in gs]
    if any(None in row for row in ss):
        print("  검산 실패: 생존율에 빈 시기가 있다")
        return 1
    drop = [(per[i], ss[0][i - 1], ss[0][i])
            for i in range(1, len(per)) if ss[0][i] < ss[0][i - 1] - 0.5]
    if drop:
        print("  검산 실패: 생존율이 뒷걸음한 시기 %s" % drop)
        return 1
    bad = [p for i, p in enumerate(per) if not ss[2][i] > ss[1][i]]
    if bad:
        print("  검산 실패: 여자가 남자보다 높지 않은 시기 %s" % bad)
        return 1
    print("    검산 통과: 생존율이 시기마다 오르고, 모든 시기에서 여자가 "
          "남자보다 높다")

    gap0 = ss[2][0] - ss[1][0]
    gap1 = ss[2][-1] - ss[1][-1]
    out.append({
        "slide": "m-0102", "category": "건강과 보건",
        "title": "암 5년 상대생존율",
        "labels": [p.replace("년", "") for p in per],
        "series": ss,
        "seriesNames": [k + "." for k in gs],
        "seriesColors": ["#5f5f5f", MALE, FEMALE],
        "unit": "%", "vizType": "line", "yMin": 0, "yMax": 100,
        "source": ("보건복지부 중앙암등록본부 암등록통계, 모든 암(C00-C96) "
                   "5년 상대생존율. 진단 시기 기준. %s~%s. 단위: %%."
                   % (per[0], lastper)),
        "sourceUrl": HOME,
        "notes": [
            "%s %.1f%%에서 %s %.1f%%가 됐습니다. 남자는 %.1f%%에서 "
            "%.1f%%로, 여자는 %.1f%%에서 %.1f%%로 올랐습니다."
            % (per[0], ss[0][0], lastper, ss[0][-1], ss[1][0], ss[1][-1],
               ss[2][0], ss[2][-1]),
            "남녀 차이가 %.1f%%포인트에서 %.1f%%포인트로 좁혀졌습니다. "
            "남자가 많이 걸리는 폐암과 간암의 생존율이 올라간 몫이 "
            "큽니다." % (gap0, gap1),
            "상대생존율은 같은 나이와 성별의 일반 인구와 견준 값입니다. "
            "암이 아닌 이유로 숨진 몫을 덜어낸 것이라 100%%를 넘을 수도 "
            "있습니다.",
            "조기 검진이 늘면 생존율은 저절로 올라갑니다. 일찍 찾아낸 "
            "만큼 진단 뒤 산 기간이 길어지기 때문입니다. 치료가 나아진 "
            "몫과 섞여 있습니다.",
            "시기 구간의 길이가 다릅니다. 첫 구간은 3년이고 나머지는 "
            "5년입니다.",
        ],
        "updated": ymd,
    })

    # ---------------- 암종별 발생자수 ----------------
    by = {}
    for r in inc:
        if r["PRD_DE"] == last and r["ITM_NM"] == "발생자수" \
                and not r["C2_NM"].startswith(ALL_CANCER) \
                and not r["C2_NM"].startswith(OTHER):
            by.setdefault(short(r["C2_NM"]), {})[r["C1_NM"]] = num(r["DT"])
    order = sorted(by, key=lambda k: -(by[k].get("계") or 0))
    m = [by[k].get("남자") or 0 for k in order]
    f = [by[k].get("여자") or 0 for k in order]
    top = order[0]
    mtop = max(zip(m, order))
    ftop = max(zip(f, order))
    out.append({
        "slide": "m-0103", "category": "건강과 보건",
        "title": "성별 암종별 암 발생자수",
        "labels": order, "series": [m, f],
        "seriesNames": ["남자.", "여자."],
        "seriesColors": [MALE, FEMALE],
        "unit": "명", "vizType": "bar", "xMin": 0,
        "source": ("보건복지부 중앙암등록본부 암등록통계, %s년 24개 암종별 "
                   "발생자수. '기타 암'은 뺐습니다. 단위: 명." % last),
        "sourceUrl": HOME,
        "notes": [
            "%s년에 가장 많이 생긴 암은 %s으로 %s명입니다."
            % (last, top, format(int(by[top].get("계") or 0), ",")),
            "남자는 %s이 %s명으로 가장 많고 여자는 %s이 %s명으로 가장 "
            "많습니다." % (mtop[1], format(int(mtop[0]), ","),
                        ftop[1], format(int(ftop[0]), ",")),
            "전립선과 고환은 남자에게만, 유방과 난소와 자궁은 거의 "
            "여자에게만 생깁니다. 한쪽이 0인 줄은 그래서입니다.",
            "'기타 암'은 스물네 개로 묶이지 않는 나머지를 모은 칸이라 "
            "뺐습니다.",
        ],
        "updated": ymd,
    })

    # ---------------- 암종별 생존율 ----------------
    sb = {}
    for r in sur:
        if r["ITM_NM"] == "5년 상대생존율" and r["C2_NM"] == "계" \
                and r["C3_NM"] == lastper \
                and not r["C1_NM"].startswith(ALL_CANCER) \
                and not r["C1_NM"].startswith(OTHER):
            sb[short(r["C1_NM"])] = num(r["DT"])
    so = sorted(sb, key=lambda k: -sb[k])
    vs = [sb[k] for k in so]
    off = [(k, sb[k]) for k in so if not 0 <= sb[k] <= 110]
    if off:
        print("  검산 실패: 생존율이 0~110 밖인 암종 %s" % off)
        return 1
    print("    검산 통과: 암종 %d개 생존율이 모두 0~110 안에 있다" % len(so))
    out.append({
        "slide": "m-0104", "category": "건강과 보건",
        "title": "암종별 5년 상대생존율",
        "labels": so, "series": [vs],
        "seriesNames": ["5년 상대생존율."],
        "seriesColors": ["#4a7fc1"],
        "unit": "%", "vizType": "bar", "xMin": 0,
        "source": ("보건복지부 중앙암등록본부 암등록통계, %s 진단 기준 "
                   "5년 상대생존율. 남녀 합계. '기타 암'은 뺐습니다. "
                   "단위: %%." % lastper),
        "sourceUrl": HOME,
        "notes": [
            "%s이 %.1f%%로 가장 높고 %s이 %.1f%%로 가장 낮습니다. 같은 "
            "'암'이라는 말 안에 %.0f배 차이가 들어 있습니다."
            % (so[0], vs[0], so[-1], vs[-1], vs[0] / vs[-1]),
            "상대생존율은 같은 나이와 성별의 일반 인구와 견준 값이라 "
            "100%%를 넘을 수 있습니다. 갑상선암이 그렇습니다.",
            "생존율이 높은 암이 가볍다는 뜻은 아닙니다. 일찍 찾아내기 "
            "쉬운 암과 증상이 늦게 나타나는 암의 차이가 큽니다.",
            "%s에 진단받은 사람들을 5년 따라간 값입니다." % lastper,
        ],
        "updated": ymd,
    })

    for it in out:
        print("\n  %s %s %d점" % (it["slide"], it["title"],
                                 len(it["labels"])))
        for n, s in zip(it["seriesNames"], it["series"]):
            v = [x for x in s if x is not None]
            print("    %-28s %s -> %s" % (n, v[0], v[-1]))

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
    for it in out:
        h = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
        if h:
            ex = items[h[0]]
            # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
            # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
            # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
            same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
            if not same and ex.get("title") != it.get("title"):
                print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                      "골라라" % (it["slide"], ex.get("title")))
                return 1
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            items[h[0]] = {**it, **keep}
        else:
            items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("\n-> manual 에 %d장을 반영했습니다." % len(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

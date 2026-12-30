#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지역별 연구개발비 한 장(m-0144).

KOSIS 표 127/DT_KBA0019 '연구수행주체별 연구개발비(지역)'을 쓴다.
C1(수행주체)에 '총계'와 그 아래 항목이 함께 들어 있어 다 더하면 두세 번
겹쳐 센다. 총계만 골라야 한다. C2(지역)에도 전국 합계가 '연구개발비'
라는 이름으로 섞여 있어 빼야 한다.

e-나라지표 1329번이 같은 자료를 보여 준다. 연구개발활동조사는 한 해
늦게 나와서, 2026년 끝 무렵에도 2024년이 가장 최근이다.

검산은 셋이다. 시도가 17곳이어야 하고, 시도를 더한 값이 전국과 100억 원
안에서 맞아야 하고, 모든 값이 양수여야 한다.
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

ORG, TBL = "127", "DT_KBA0019"
URL = ("https://kosis.kr/statHtml/statHtml.do?orgId=%s&tblId=%s" % (ORG, TBL))
NATION = "연구개발비"          # C2 에 섞여 있는 전국 합계의 이름


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    k = os.environ.get("KOSIS_API_KEY")
    if not k:
        raise SystemExit("KOSIS_API_KEY 가 없다. .env 를 읽고 다시 돌려라")
    q = {"method": "getList", "apiKey": k, "orgId": ORG, "tblId": TBL,
         "itmId": "ALL", "objL1": "ALL", "objL2": "ALL", "format": "json",
         "jsonVD": "Y", "prdSe": "Y", "newEstPrdCnt": "1"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    with urllib.request.urlopen(u, timeout=120) as fh:
        rows = json.loads(fh.read().decode("utf-8"))
    if isinstance(rows, dict):
        raise SystemExit("KOSIS 오류 %s %s" % (rows.get("err"),
                                             rows.get("errMsg")))
    year = sorted({x["PRD_DE"] for x in rows})[-1]
    tot = {}
    for x in rows:
        if x["C1_NM"] != "총계" or x["PRD_DE"] != year:
            continue
        if x.get("DT") in (None, "", "-"):
            continue
        tot[x["C2_NM"]] = float(x["DT"]) / 1e6      # 백만원 -> 조원
    nation = tot.pop(NATION, None)
    if len(tot) != 17 or nation is None:
        print("  검산 실패: 시도가 %d곳이고 전국은 %s 이다"
              % (len(tot), nation))
        return 1
    s = sum(tot.values())
    if abs(s - nation) > 0.01:
        print("  검산 실패: 시도 합 %.3f조 가 전국 %.3f조 과 다르다"
              % (s, nation))
        return 1
    neg = [n for n, v in tot.items() if v <= 0]
    if neg:
        print("  검산 실패: 값이 0 이하인 시도 %s" % neg)
        return 1
    print("    검산 통과: %s년 시도 17곳, 합 %.2f조 가 전국과 같다"
          % (year, s))

    order = sorted(tot, key=lambda n: tot[n])
    vals = [round(tot[n], 2) for n in order]
    top = order[-1]
    three = sum(tot[n] for n in order[-3:])
    it = {
        "slide": "m-0144", "category": "지역",
        "title": "지역별 연구개발비",
        "labels": order, "series": [vals],
        "seriesNames": ["연구개발비."], "seriesColors": ["#6a8f3c"],
        "unit": "조 원", "vizType": "bar", "xMin": 0,
        "source": ("과학기술정보통신부 연구개발활동조사, 연구수행주체별 "
                   "연구개발비(지역). 공공연구기관과 대학, 기업체를 모두 "
                   "더한 값. %s년. 단위: 조 원." % year),
        "sourceUrl": URL,
        "notes": [
            "%s년 전국 %.1f조 원 가운데 %s가 %.1f조 원으로 %.1f%%를 "
            "차지합니다." % (year, nation, top, tot[top],
                         tot[top] / nation * 100),
            "위 세 곳(%s)을 더하면 %.1f%%입니다. 가장 적은 %s는 %.2f조 "
            "원으로 %s의 %.0f분의 1입니다."
            % (", ".join(reversed(order[-3:])), three / nation * 100,
               order[0], tot[order[0]], top, tot[top] / tot[order[0]]),
            "기업 연구소가 어디 있느냐가 거의 그대로 드러납니다. 그 지역 "
            "사람이 쓴 돈이 아니라 그 지역에 자리한 연구 조직이 쓴 돈입니다.",
            "연구개발활동조사는 한 해 늦게 나옵니다. %s년이 가장 최근입니다."
            % year,
        ],
        "updated": ymd,
    }
    print("\n  m-0144 %s %d점" % (it["title"], len(order)))
    for n in reversed(order):
        print("    %-5s %6.2f 조" % (n, tot[n]))

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
    h = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
    if h:
        ex = items[h[0]]
        same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
        if not same and ex.get("title") != it.get("title"):
            print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 골라라"
                  % (it["slide"], ex.get("title")))
            return 1
        keep = {kk: ex[kk] for kk in ("slide", "id") if kk in ex}
        items[h[0]] = {**it, **keep}
    else:
        items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("\n-> manual 에 1장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

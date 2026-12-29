#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""UN Comtrade 로 중국산 전기차 교역 세 장을 만든다.

  m-0116 한국의 중국산 전기차 수입액      HS 870380, 한국이 중국에서
  m-0117 한국의 대중국 승용차 수출과 수입   HS 8703, 한국과 중국 사이
  m-0118 중국의 전기차 수출액            HS 870380, 중국이 세계로

품목 코드는 둘이다. 8703 은 승용차 전체이고 870380 은 그 안의 전기 전용
승용차다. 하이브리드는 870340 과 870360 이라 870380 에 들어가지 않는다.
금액 기준이라 대수와 다르다.

Comtrade 공개 미리보기 창구는 열쇠가 필요 없는 대신 한 번에 한 해만
주고 너무 자주 부르면 429 를 돌려준다. 그래서 2.5초를 쉬고 받은 것은
.cache/comtrade 에 넣어 둔다. 이미 받은 해는 다시 부르지 않는다.

검산은 다섯 가지다. 해가 끊기면 안 되고, 금액이 음수면 안 되고,
870380 수입이 8703 수입을 넘으면 안 되고(부분집합이다), 한국의 중국산
전기차 수입이 중국의 전기차 수출을 넘으면 안 되고, 마지막 해가 너무
묵으면 알린다.
"""
import argparse
import datetime
import json
import os
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "comtrade")
KST = datetime.timezone(datetime.timedelta(hours=9))

API = "https://comtradeapi.un.org/public/v1/preview/C/A/HS"
HOME = "https://comtradeplus.un.org/"
KOR, CHN, WORLD = "410", "156", "0"
EV, CAR = "870380", "8703"
FIRST = 2016
GAP = 2.5                       # 부르는 사이에 쉬는 시간
PLUS, MINUS = "#2a5ca8", "#c0322f"


def get(rep, par, cmd, flow, year):
    os.makedirs(CACHE, exist_ok=True)
    key = "%s_%s_%s_%s_%s" % (rep, par, cmd, flow.replace(",", ""), year)
    path = os.path.join(CACHE, key + ".json")
    if os.path.exists(path):
        return json.load(open(path, encoding="utf-8"))
    url = ("%s?reporterCode=%s&period=%s&partnerCode=%s&cmdCode=%s"
           "&flowCode=%s" % (API, rep, year, par, cmd, flow))
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    last = None
    for i in range(6):
        try:
            with urllib.request.urlopen(req, timeout=90) as fh:
                d = json.loads(fh.read().decode("utf-8"))
            out = {}
            for x in d.get("data") or []:
                out[x.get("flowCode")] = x.get("primaryValue")
            json.dump(out, open(path, "w", encoding="utf-8"))
            time.sleep(GAP)
            return out
        except Exception as e:                        # noqa: BLE001
            last = e
            if "429" in str(e):
                time.sleep(8 + 6 * i)
                continue
            raise
    raise SystemExit("Comtrade 를 부르지 못했다 %s: %s" % (key, last))


def ok(x):
    return None if x in (None, "") else float(x) / 1e8      # 억 달러


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    now = datetime.datetime.now(KST).year

    years, evm, carm, carx, evx = [], [], [], [], []
    for y in range(FIRST, now + 1):
        g1 = get(KOR, CHN, EV, "M", y)
        g2 = get(KOR, CHN, CAR, "M,X", y)
        g3 = get(CHN, WORLD, EV, "X", y)
        if not any([g1, g2, g3]):
            continue
        years.append(str(y))
        evm.append(ok(g1.get("M")))
        carm.append(ok(g2.get("M")))
        carx.append(ok(g2.get("X")))
        evx.append(ok(g3.get("X")))

    if len(years) < 6:
        print("  검산 실패: %d해밖에 못 모았다" % len(years))
        return 1
    if [int(y) for y in years] != list(range(int(years[0]),
                                             int(years[-1]) + 1)):
        print("  검산 실패: 해가 끊긴 자리가 있다")
        return 1
    print("    검산 통과: %s~%s년 %d해가 끊김 없이 모였다"
          % (years[0], years[-1], len(years)))

    neg = [(y, v) for y, row in zip(years, zip(evm, carm, carx, evx))
           for v in row if v is not None and v < 0]
    if neg:
        print("  검산 실패: 금액이 음수인 자리 %s" % neg[:3])
        return 1
    over = [y for y, m, c in zip(years, evm, carm)
            if m is not None and c is not None and m > c + 0.01]
    if over:
        print("  검산 실패: 전기차 수입이 승용차 전체 수입을 넘는 해 %s" % over)
        return 1
    over2 = [y for y, m, x in zip(years, evm, evx)
             if m is not None and x is not None and m > x + 0.01]
    if over2:
        print("  검산 실패: 한국의 중국산 전기차 수입이 중국의 전기차 "
              "수출을 넘는 해 %s" % over2)
        return 1
    print("    검산 통과: 전기차가 승용차 안에 들고, 한국의 수입이 중국의 "
          "수출을 넘지 않는다")
    lag = now - int(years[-1])
    if lag >= 2:
        print("    주의: 마지막 해가 %s년이라 %d해 묵었다. Comtrade 는 "
              "나라마다 신고가 늦다" % (years[-1], lag))
    else:
        print("    검산 통과: 마지막 해 %s년, 올해와 %d해 차이"
              % (years[-1], lag))

    cav = "금액 기준이라 대수와 다릅니다. 값이 오른 데는 판 대수가 는 "\
          "몫과 차 한 대 값이 달라진 몫이 섞여 있습니다."
    code = "HS 870380 은 전기 전용 승용차입니다. 하이브리드는 다른 "\
           "코드라 여기 들어가지 않습니다."
    src = ("UN Comtrade, 신고국 기준 연간 교역액. 단위: 억 달러.")

    out = []
    gap = evm[-1] / evm[0] if evm[0] else 0
    out.append({
        "slide": "m-0125", "category": "기업과 산업",
        "title": "한국의 중국산 전기차 수입액",
        "labels": years, "series": [evm],
        "seriesNames": ["수입액."], "seriesColors": ["#c0322f"],
        "unit": "억 달러", "vizType": "column", "yMin": 0,
        "source": src + " 한국이 중국에서 들여온 전기 전용 승용차(HS 870380).",
        "sourceUrl": HOME,
        "notes": [
            "%s년 %.2f억 달러에서 %s년 %.1f억 달러가 됐습니다."
            % (years[0], evm[0] or 0, years[-1], evm[-1] or 0),
            "2022년 1.7억 달러에서 세 해 만에 열 배를 넘었습니다. 테슬라가 "
            "상하이 공장에서 만든 차가 큰 몫을 차지합니다. 중국 브랜드만 "
            "센 것이 아닙니다.",
            code, cav,
        ],
        "updated": ymd,
    })
    out.append({
        "slide": "m-0126", "category": "기업과 산업",
        "title": "한국의 대중국 승용차 수출과 수입",
        "labels": years, "series": [carx, carm],
        "seriesNames": ["수출.", "수입."],
        "seriesColors": [PLUS, MINUS],
        "unit": "억 달러", "vizType": "column", "yMin": 0,
        "source": src + " 한국과 중국 사이 승용차(HS 8703) 교역.",
        "sourceUrl": HOME,
        "notes": [
            "%s년 수출 %.1f억 달러, 수입 %.1f억 달러입니다. 수입이 수출의 "
            "%.0f배입니다."
            % (years[-1], carx[-1] or 0, carm[-1] or 0,
               (carm[-1] / carx[-1]) if carx[-1] else 0),
            "2016년에는 수출이 수입보다 많았습니다. 2018년에 뒤집혔고, 2020년에 "
            "잠시 줄었던 격차가 그 뒤로 해마다 벌어졌습니다.",
            "승용차 전체입니다. 부품은 들어가지 않습니다. 한국무역협회 집계로는 "
            "2025년 대중국 자동차 무역적자가 25억1162만 달러입니다. 집계 "
            "기준이 달라 이 차트의 차액 22.6억 달러와 조금 다릅니다. 2026년 "
            "1~10월 적자 42억3056만 달러는 기간이 다르니 나란히 비교하지 "
            "마십시오.",
            cav,
        ],
        "updated": ymd,
    })
    out.append({
        "slide": "m-0127", "category": "기업과 산업",
        "title": "중국의 전기차 수출액",
        "labels": years, "series": [evx],
        "seriesNames": ["수출액."], "seriesColors": ["#c0322f"],
        "unit": "억 달러", "vizType": "column", "yMin": 0,
        "source": src + " 중국이 세계로 내보낸 전기 전용 승용차(HS 870380).",
        "sourceUrl": HOME,
        "notes": [
            "%s년 %.1f억 달러에서 %s년 %.0f억 달러가 됐습니다."
            % (years[1], evx[1] or 0, years[-1], evx[-1] or 0),
            "2020년 16억 달러에서 2022년 201억 달러로 두 해 만에 열두 "
            "배가 됐습니다. 그 뒤로는 300억 달러대에서 오르내립니다.",
            "한국이 들여온 몫은 이 가운데 작은 조각입니다. 함께 있는 "
            "차트에서 견줘 보십시오.",
            code, cav,
        ],
        "updated": ymd,
    })

    for it in out:
        print("\n  %s %s %d점" % (it["slide"], it["title"],
                                 len(it["labels"])))
        for n, s in zip(it["seriesNames"], it["series"]):
            v = [x for x in s if x is not None]
            print("    %-10s %.2f -> %.2f" % (n, v[0], v[-1]))

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
    # 슬라이드 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다.
    # 번호만 보고 바꾸면 전혀 다른 차트를 조용히 지운다.
    for it in out:
        h = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
        if h:
            cur = items[h[0]]
            mine = "Comtrade" in (cur.get("source") or "")
            if not mine and cur.get("title") != it["title"]:
                print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                      "골라라" % (it["slide"], cur.get("title")))
                return 1
            keep = {k: cur[k] for k in ("slide", "id") if k in cur}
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

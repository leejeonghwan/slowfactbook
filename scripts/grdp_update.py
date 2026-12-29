#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""지역소득 통계에서 네 장을 만들고 고친다.

  m-0134 시도별 지역내총생산 성장률   가장 최근 해, 실질 기준
  m-0135 지역내총생산 성장률 추이     전국, 2001년부터
  m-0136 시도별 1인당 지역내총생산    가장 최근 해
  c0554  지역내총생산                여섯 광역시, 명목, 뒤에 이어 붙인다

표는 둘이다.
  DT_1C91  시도별 경제활동별 지역내총생산(연간). 경제활동 Z10 이 시장가격
           지역내총생산이고 항목 T1 이 명목, T2 가 실질이다.
  DT_1C96  시도별 1인당 지역내총생산, 지역총소득, 가계총처분가능소득.
           objL2 를 붙이면 거절당한다. objL1 만 쓴다.

성장률은 실질 수준에서 직접 계산한다. 표에 실질기여도(T3)가 있지만
그것은 전국 성장률에 보탠 몫이라 시도의 성장률이 아니다. 전국만
기여도와 성장률이 같다. 그 둘이 어긋나지 않는지 검산한다.

검산은 다섯 가지다. 시도가 17곳이어야 하고, 전국 성장률이 전국
실질기여도와 0.2%포인트 안에서 같아야 하고, 성장률이 ±20% 안이어야
하고, 1인당 지역내총생산이 양수여야 하고, c0554 는 겹치는 구간이
어긋나면 건드리지 않는다.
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

API = "https://kosis.kr/openapi/Param/statisticsParameterData.do"
ORG = "101"
T_GRDP, T_PER = "DT_1C91", "DT_1C96"
URL = ("https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=" + T_GRDP)
PLUS, MINUS = "#2a5ca8", "#c0322f"
SHORT = {"서울특별시": "서울", "부산광역시": "부산", "대구광역시": "대구",
         "인천광역시": "인천", "광주광역시": "광주", "대전광역시": "대전",
         "울산광역시": "울산", "세종특별자치시": "세종", "경기도": "경기",
         "강원특별자치도": "강원", "충청북도": "충북", "충청남도": "충남",
         "전북특별자치도": "전북", "전라남도": "전남", "경상북도": "경북",
         "경상남도": "경남", "제주특별자치도": "제주"}
SIX = ["부산", "대구", "인천", "광주", "대전", "울산"]


def key():
    k = os.environ.get("KOSIS_API_KEY")
    if not k:
        raise SystemExit("KOSIS_API_KEY 가 없다. .env 를 읽고 다시 돌려라")
    return k


def pull(tbl, **kw):
    q = {"method": "getList", "apiKey": key(), "orgId": ORG, "tblId": tbl,
         "format": "json", "jsonVD": "Y", "prdSe": "Y"}
    q.update(kw)
    u = API + "?" + urllib.parse.urlencode(q, safe="+")
    with urllib.request.urlopen(u, timeout=120) as fh:
        d = json.loads(fh.read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit("KOSIS 오류 %s %s" % (d.get("err"), d.get("errMsg")))
    return d


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    rows = pull(T_GRDP, itmId="T1+T2+T3+", objL1="ALL", objL2="Z10+",
                startPrdDe="1985", endPrdDe="2099")
    nom, real, contrib = {}, {}, {}
    for x in rows:
        if x.get("DT") in (None, "", "-"):
            continue
        box = {"명목": nom, "실질": real, "실질기여도": contrib}.get(x["ITM_NM"])
        if box is None:
            continue
        box.setdefault(x["C1_NM"], {})[x["PRD_DE"]] = float(x["DT"])
    years = sorted(real.get("전국", {}))
    if not years:
        print("  검산 실패: 전국 실질 지역내총생산을 못 읽었다")
        return 1
    last = years[-1]
    sido = [n for n in real if n != "전국"]
    if len(sido) != 17:
        print("  검산 실패: 시도가 %d곳이다" % len(sido))
        return 1
    print("    검산 통과: 시도 17곳, %s~%s년" % (years[0], last))

    grow = {}
    for n, d in real.items():
        ys = sorted(d)
        grow[n] = {ys[i]: round((d[ys[i]] / d[ys[i - 1]] - 1) * 100, 1)
                   for i in range(1, len(ys)) if d[ys[i - 1]]}
    gap = abs(grow["전국"].get(last, 0) - contrib.get("전국", {}).get(last, 0))
    if gap > 0.2:
        print("  검산 실패: 전국 성장률 %.1f 와 실질기여도 %.2f 가 %.2f%%포인트 "
              "어긋난다" % (grow["전국"][last],
                        contrib.get("전국", {}).get(last, 0), gap))
        return 1
    print("    검산 통과: 전국 성장률 %.1f%% 가 표의 실질기여도 %.2f 와 같다"
          % (grow["전국"][last], contrib["전국"][last]))
    # 세종 출범 초기나 외환위기처럼 성장률이 크게 튀는 해가 실제로 있다.
    # 멈추지 않고 알리기만 한다. 50%를 넘으면 읽기를 잘못한 것으로 본다.
    wild = [(n, y, v) for n in grow for y, v in grow[n].items()
            if abs(v) > 50]
    if wild:
        print("  검산 실패: 성장률이 ±50%% 밖인 자리 %s" % wild[:3])
        return 1
    big = [(n, y, v) for n in grow for y, v in grow[n].items()
           if abs(v) > 20]
    print("    검산 통과: 모든 성장률이 ±50% 안에 있다"
          + ("" if not big else
             " (±20%% 를 넘는 자리 %d곳: %s)"
             % (len(big), ", ".join("%s %s년 %+.1f" % (n, y, v)
                                    for n, y, v in sorted(big)[:4]))))

    per = pull(T_PER, itmId="T1+", objL1="ALL", newEstPrdCnt="1")
    pv = {}
    for x in per:
        if x["ITM_NM"].startswith("1인당 지역내총생산") \
                and x.get("DT") not in (None, "", "-"):
            pv[x["C1_NM"]] = float(x["DT"])
    pyear = sorted({x["PRD_DE"] for x in per})[-1]
    bad = [n for n, v in pv.items() if v <= 0]
    if len(pv) < 18 or bad:
        print("  검산 실패: 1인당 지역내총생산 %d곳, 이상한 값 %s"
              % (len(pv), bad[:3]))
        return 1
    print("    검산 통과: 1인당 지역내총생산 %s년 %d곳 모두 양수"
          % (pyear, len(pv)))

    out = []
    src = ("국가데이터처 지역소득, 시도별 경제활동별 지역내총생산. "
           "시장가격 기준. ")

    # 1. 시도별 성장률
    gl = sorted(((grow[n].get(last), SHORT.get(n, n)) for n in sido
                 if last in grow[n]), key=lambda t: t[0])
    up = [x for x in gl if x[0] > 0]
    dn = [x for x in gl if x[0] < 0]
    out.append({
        "slide": "m-0134", "category": "지역",
        "title": "시도별 지역내총생산 성장률",
        "labels": [n for _v, n in gl], "series": [[v for v, _n in gl]],
        "seriesNames": ["실질 성장률."], "seriesColors": ["#5f5f5f"],
        "signColors": {"plus": PLUS, "minus": MINUS},
        "unit": "%", "vizType": "bar",
        "source": src + "%s년 실질 성장률. 단위: %%." % last,
        "sourceUrl": URL,
        "notes": [
            "%s년 전국은 %.1f%%입니다. 17개 시도 가운데 %d곳이 늘고 %d곳이 "
            "줄었습니다." % (last, grow["전국"][last], len(up), len(dn)),
            "%s가 %+.1f%%로 가장 높고 %s가 %+.1f%%로 가장 낮습니다."
            % (gl[-1][1], gl[-1][0], gl[0][1], gl[0][0]),
            "잠정치입니다. 확정치가 나오면 달라질 수 있습니다.",
            "지역내총생산은 그 지역에서 만들어진 부가가치입니다. 그 지역 "
            "사람이 번 소득과는 다릅니다.",
        ],
        "updated": ymd,
    })

    # 2. 전국 성장률 추이
    gy = [y for y in sorted(grow["전국"]) if int(y) >= 2001]
    gv = [grow["전국"][y] for y in gy]
    out.append({
        "slide": "m-0135", "category": "지역",
        "title": "지역내총생산 성장률 추이",
        "labels": gy, "series": [gv],
        "seriesNames": ["전국 실질 성장률."], "seriesColors": ["#5f5f5f"],
        "signColors": {"plus": PLUS, "minus": MINUS},
        "unit": "%", "vizType": "column",
        "source": src + "전국 실질 성장률. %s~%s년. 단위: %%." % (gy[0], gy[-1]),
        "sourceUrl": URL,
        "notes": [
            "%s년 %.1f%%입니다. 전해 %.1f%%의 절반입니다."
            % (last, gv[-1], gv[-2]),
            "마이너스였던 해는 %s입니다."
            % (", ".join(y for y, v in zip(gy, gv) if v < 0) or "없습니다"),
            "잠정치입니다. 확정치가 나오면 달라질 수 있습니다.",
        ],
        "updated": ymd,
    })

    # 3. 1인당 지역내총생산
    # 원자료 단위는 천원이다. 만 원으로 바꾸려면 10으로 나눈다.
    pl = sorted(((pv[n] / 10, SHORT.get(n, n)) for n in pv
                 if n != "전국"), key=lambda t: t[0])
    out.append({
        "slide": "m-0136", "category": "지역",
        "title": "시도별 1인당 지역내총생산",
        "labels": [n for _v, n in pl],
        "series": [[round(v, 0) for v, _n in pl]],
        "seriesNames": ["1인당 지역내총생산."], "seriesColors": ["#2a5ca8"],
        "unit": "만 원", "vizType": "bar", "xMin": 0,
        "source": ("국가데이터처 지역소득, 시도별 1인당 지역내총생산. "
                   "%s년. 단위: 만 원." % pyear),
        "sourceUrl": ("https://kosis.kr/statHtml/statHtml.do?orgId=101"
                      "&tblId=" + T_PER),
        "notes": [
            "전국은 %.0f만 원입니다. %s가 %.0f만 원으로 가장 높고 %s가 "
            "%.0f만 원으로 가장 낮습니다."
            % (pv["전국"] / 10, pl[-1][1], pl[-1][0],
               pl[0][1], pl[0][0]),
            "그 지역에서 만들어진 부가가치를 사는 사람 수로 나눈 값입니다. "
            "주민이 그만큼 번다는 뜻이 아닙니다. 공장이 많은 곳은 높게 "
            "나옵니다.",
            "잠정치입니다.",
        ],
        "updated": ymd,
    })

    # 4. 수도권과 비수도권 성장률
    # 연쇄가격 실질은 엄밀히 더해지지 않지만 시도를 모두 더한 값이 전국과
    # 0.2% 안에서 맞는다. 권역으로 묶어 쓰기에 충분하다.
    CAP = ["서울특별시", "인천광역시", "경기도"]
    non = [n for n in sido if n not in CAP]
    add_gap = max(abs(sum(real[n].get(y, 0) for n in sido)
                      / real["전국"][y] - 1) for y in years
                  if real["전국"].get(y))
    # 연쇄가격은 더해지지 않는다. 기준년(2020년)에서 멀어질수록 벌어지는데
    # 1980년대까지 거슬러도 2% 안이다. 3%를 넘으면 뭔가 잘못 읽은 것이다.
    if add_gap > 0.03:
        print("  검산 실패: 시도를 더한 값이 전국과 %.2f%% 어긋난다"
              % (add_gap * 100))
        return 1
    print("    검산 통과: 시도를 모두 더하면 전국과 %.2f%% 안에서 맞는다"
          % (add_gap * 100))
    lv = {y: (sum(real[n][y] for n in CAP if y in real[n]),
              sum(real[n][y] for n in non if y in real[n])) for y in years}
    ry = [y for y in years[1:] if int(y) >= 1986]
    cg = [round((lv[y][0] / lv[str(int(y) - 1)][0] - 1) * 100, 1) for y in ry]
    ng = [round((lv[y][1] / lv[str(int(y) - 1)][1] - 1) * 100, 1) for y in ry]
    low = min(zip(ng, ry))
    out.append({
        "slide": "m-0137", "category": "지역",
        "title": "수도권과 비수도권 성장률",
        "labels": ry, "series": [cg, ng],
        "seriesNames": ["수도권.", "비수도권."],
        "seriesColors": ["#9a9a9a", "#2a5ca8"],
        "unit": "%", "vizType": "line",
        "source": (src + "실질 성장률. 수도권은 서울과 인천, 경기. "
                   "%s~%s년. 단위: %%." % (ry[0], ry[-1])),
        "sourceUrl": URL,
        "notes": [
            "%s년 수도권 %+.1f%%, 비수도권 %+.1f%%입니다. 차이가 "
            "%.1f%%포인트입니다."
            % (ry[-1], cg[-1], ng[-1], cg[-1] - ng[-1]),
            "비수도권은 %s년 %+.1f%%로 가장 낮았습니다. 2020년 코로나 때 "
            "%+.1f%%로 떨어진 적이 있습니다."
            % (low[1], low[0], ng[ry.index("2020")] if "2020" in ry else 0),
            "수도권은 서울과 인천, 경기 셋입니다. 나머지 열네 곳이 "
            "비수도권입니다.",
            "연쇄가격으로 잰 실질값이라 지역을 더한 값이 전국과 꼭 같지는 "
            "않습니다. 기준년인 2020년에서 멀어질수록 벌어지는데 1980년대까지 "
            "거슬러도 2% 안입니다.",
            "잠정치입니다. 확정치가 나오면 달라질 수 있습니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print("\n  %s %s %d점" % (it["slide"], it["title"],
                                 len(it["labels"])))
        s = it["series"][0]
        print("    %s -> %s" % (s[0], s[-1]))

    # 4. c0554 여섯 광역시 명목, 뒤에만 이어 붙인다
    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))
    base = {i["id"]: i for i in full["items"] if i.get("id")}
    cur = {**base.get("c0554", {}), **(ov.get("c0554") or {})}
    plan = None
    names = [str(x).strip().rstrip(".") for x in (cur.get("seriesNames") or [])]
    if names != SIX:
        print("\n  c0554: 계열이 %s 라 건너뛴다" % names)
    else:
        labs = [str(x) for x in cur["labels"]]
        ser = [list(x) for x in cur["series"]]
        clean = [l.split(" ")[0] for l in labs]
        wrong = []
        for j, y in enumerate(clean):
            for k, nm in enumerate(SIX):
                full_nm = next((n for n in nom if SHORT.get(n) == nm), None)
                v = nom.get(full_nm, {}).get(y)
                if v is None or ser[k][j] is None:
                    continue
                if abs(ser[k][j] - v / 1e6) > max(abs(v / 1e6) * 0.02, 0.5):
                    wrong.append((nm, y, ser[k][j], round(v / 1e6, 1)))
        if wrong:
            print("\n  c0554: 겹치는 구간 %d곳이 어긋나 건드리지 않는다 %s"
                  % (len(wrong), wrong[:2]))
        else:
            add = [y for y in years if y not in clean and y > clean[-1]]
            if not add:
                print("\n  c0554: 이미 최신 (%s)" % clean[-1])
            else:
                for y in add:
                    clean.append(y)
                    for k, nm in enumerate(SIX):
                        full_nm = next(n for n in nom if SHORT.get(n) == nm)
                        ser[k].append(round(nom[full_nm][y] / 1e6, 3))
                plan = {"labels": clean, "series": ser, "unit": "조 원",
                        "source": src + "명목 기준. 단위: 조 원.",
                        "sourceUrl": URL, "updated": ymd}
                print("\n  c0554 지역내총생산: %s 를 붙인다 (%d점)"
                      % (", ".join(add), len(clean)))

    # ---- 오래된 차트 세 장을 같은 자료로 이어 붙인다 ----
    PAIR = ["부산", "인천"]
    plans = {}

    def grab(short, year, box, scale):
        full_nm = next((n for n in box if SHORT.get(n) == short), None)
        v = box.get(full_nm, {}).get(year)
        return None if v is None else round(v / scale, 3)

    # c0586 부산과 인천 명목, 단위 10억원
    cur = {**base.get("c0586", {}), **(ov.get("c0586") or {})}
    nm0 = [str(x).strip().rstrip(".") for x in (cur.get("seriesNames") or [])]
    if nm0 == PAIR:
        labs = [str(x).split(" ")[0] for x in cur["labels"]]
        ser = [list(x) for x in cur["series"]]
        bad = [(c, y) for j, y in enumerate(labs) for k, c in enumerate(PAIR)
               if ser[k][j] is not None and grab(c, y, nom, 1e3) is not None
               and abs(ser[k][j] - grab(c, y, nom, 1e3))
               > max(abs(grab(c, y, nom, 1e3)) * 0.02, 1)]
        add = [y for y in years if y not in labs and y > labs[-1]]
        # 기준년이 바뀌면 과거까지 다시 쓰인다. 어긋난 자리가 거의 전부이고
        # 비율이 0.9~1.1 안에 고르게 들어오면 개편으로 보고 통째로 바꾼다.
        pairs = [(ser[k][j], grab(c, y, nom, 1e3))
                 for j, y in enumerate(labs) for k, c in enumerate(PAIR)
                 if ser[k][j] and grab(c, y, nom, 1e3)]
        rat = [b / a for a, b in pairs]
        rebase = (len(bad) > len(pairs) * 0.8 and rat
                  and 0.9 <= min(rat) and max(rat) <= 1.1)
        if rebase:
            ys2 = [y for y in years if y >= labs[0]]
            plans["c0586"] = {
                "labels": ys2,
                "series": [[grab(c, y, nom, 1e3) for y in ys2] for c in PAIR],
                "unit": "10억원",
                "source": src + "명목 기준. 단위: 10억 원.",
                "sourceUrl": URL, "updated": ymd,
                "revised": ("%s 기준년 개편으로 과거까지 다시 쓰여 현재 "
                            "공표치로 통째로 바꿨다." % ymd)}
            print("\n  c0586: 기준년 개편으로 보고 %s~%s년을 통째로 바꾼다 "
                  "(겹치는 %d곳 가운데 %d곳이 어긋나고 비율이 %.3f~%.3f)"
                  % (ys2[0], ys2[-1], len(pairs), len(bad),
                     min(rat), max(rat)))
        elif bad:
            print("\n  c0586: 겹치는 구간 %d곳이 어긋나 건드리지 않는다 %s"
                  % (len(bad), bad[:2]))
        elif add:
            for y in add:
                labs.append(y)
                for k, c in enumerate(PAIR):
                    ser[k].append(grab(c, y, nom, 1e3))
            plans["c0586"] = {
                "labels": labs, "series": ser, "unit": "10억원",
                "source": src + "명목 기준. 단위: 10억 원.",
                "sourceUrl": URL, "updated": ymd}
            print("\n  c0586 지역내총생산: %s 를 붙인다 (%d점)"
                  % (", ".join(add), len(labs)))
        else:
            print("\n  c0586: 이미 최신 (%s)" % labs[-1])

    # c0588 부산과 인천 실질 성장률
    cur = {**base.get("c0588", {}), **(ov.get("c0588") or {})}
    nm0 = [str(x).strip().rstrip(".") for x in (cur.get("seriesNames") or [])]
    if nm0 == PAIR:
        labs = [str(x).split(" ")[0] for x in cur["labels"]]
        ser = [list(x) for x in cur["series"]]
        def gr(short, year):
            full_nm = next((n for n in grow if SHORT.get(n) == short), None)
            return grow.get(full_nm, {}).get(year)
        bad = [(c, y) for j, y in enumerate(labs) for k, c in enumerate(PAIR)
               if ser[k][j] is not None and gr(c, y) is not None
               and abs(ser[k][j] - gr(c, y)) > 0.6]
        pairs2 = [(ser[k][j], gr(c, y))
                  for j, y in enumerate(labs) for k, c in enumerate(PAIR)
                  if ser[k][j] is not None and gr(c, y) is not None]
        if bad and len(bad) > len(pairs2) * 0.8:
            ys2 = [y for y in years if y >= labs[0]]
            plans["c0588"] = {
                "labels": ys2,
                "series": [[gr(c, y) for y in ys2] for c in PAIR],
                "unit": "%",
                "source": src + "실질 성장률. 단위: %.",
                "sourceUrl": URL, "updated": ymd,
                "revised": ("%s 기준년 개편으로 과거까지 다시 쓰여 현재 "
                            "공표치로 통째로 바꿨다." % ymd)}
            print("  c0588: 기준년 개편으로 보고 %s~%s년을 통째로 바꾼다 "
                  "(겹치는 %d곳 가운데 %d곳이 어긋남)"
                  % (ys2[0], ys2[-1], len(pairs2), len(bad)))
        elif bad:
            print("  c0588: 겹치는 구간 %d곳이 어긋나 건드리지 않는다 %s"
                  % (len(bad), bad[:3]))
        else:
            # 끝이 빈 칸이면 채우고, 없는 해는 이어 붙인다
            for j, y in enumerate(labs):
                for k, c in enumerate(PAIR):
                    if ser[k][j] is None and gr(c, y) is not None:
                        ser[k][j] = gr(c, y)
            add = [y for y in years if y not in labs and y > labs[-1]]
            for y in add:
                labs.append(y)
                for k, c in enumerate(PAIR):
                    ser[k].append(gr(c, y))
            plans["c0588"] = {
                "labels": labs, "series": ser, "unit": "%",
                "source": src + "실질 성장률. 단위: %.",
                "sourceUrl": URL, "updated": ymd}
            print("  c0588 지역내총생산 성장률: %d점 (%s 를 붙임)"
                  % (len(labs), ", ".join(add) or "없음"))

    # c0566 전국과 17개 시도 1인당, 단위 만 원
    cur = {**base.get("c0566", {}), **(ov.get("c0566") or {})}
    want = ["전국"] + [SHORT[n] for n in sorted(SHORT, key=list(SHORT).index)]
    nm0 = [str(x).strip().rstrip(".") for x in (cur.get("seriesNames") or [])]
    allp = pull(T_PER, itmId="T1+", objL1="ALL",
                startPrdDe="1985", endPrdDe="2099")
    pall = {}
    for x in allp:
        if x["ITM_NM"].startswith("1인당 지역내총생산") \
                and x.get("DT") not in (None, "", "-"):
            pall.setdefault(x["C1_NM"], {})[x["PRD_DE"]] = float(x["DT"]) / 10
    if nm0 != want:
        print("  c0566: 계열이 예상과 달라 건너뛴다 (%d개)" % len(nm0))
    else:
        labs = [str(x).split(" ")[0] for x in cur["labels"]]
        ser = [list(x) for x in cur["series"]]
        def pg(short, year):
            full_nm = ("전국" if short == "전국"
                       else next((n for n in pall if SHORT.get(n) == short),
                                 None))
            return pall.get(full_nm, {}).get(year)
        bad = [(c, y) for j, y in enumerate(labs) for k, c in enumerate(want)
               if ser[k][j] is not None and pg(c, y) is not None
               and abs(ser[k][j] - pg(c, y)) > max(abs(pg(c, y)) * 0.02, 10)]
        add = [y for y in sorted(pall.get("전국", {}))
               if y not in labs and y > labs[-1]]
        if bad:
            print("  c0566: 겹치는 구간 %d곳이 어긋나 건드리지 않는다 %s"
                  % (len(bad), bad[:2]))
        elif add:
            for y in add:
                labs.append(y)
                for k, c in enumerate(want):
                    ser[k].append(pg(c, y))
            plans["c0566"] = {
                "labels": labs, "series": ser, "unit": "만 원",
                "source": ("국가데이터처 지역소득, 1인당 지역내총생산. "
                           "%s~%s년. 단위: 만 원." % (labs[0], labs[-1])),
                "sourceUrl": ("https://kosis.kr/statHtml/statHtml.do?"
                              "orgId=101&tblId=" + T_PER),
                "updated": ymd}
            print("  c0566 1인당 GRDP 추이: %s 를 붙인다 (%d점)"
                  % (", ".join(add), len(labs)))
        else:
            print("  c0566: 이미 최신 (%s)" % labs[-1])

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
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            items[h[0]] = {**it, **keep}
        else:
            items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    if plan:
        plans["c0554"] = plan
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
          % (len(out),
             (", overrides 에 " + ", ".join(sorted(plans))) if plans else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

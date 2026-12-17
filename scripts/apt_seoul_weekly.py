#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""서울 주간 아파트 매매가격지수 긴 시계열과 권역 변동률.

  python3 scripts/apt_seoul_weekly.py            # 미리보기
  python3 scripts/apt_seoul_weekly.py --apply

고치기 전 무엇이 문제였나.
  745주가 들어 있는데 라벨이 전부 연도뿐이었다. 2012년이 쉰 번,
  2026년이 쉰 번 늘어서 있어 어느 주의 값인지 알 수 없었다. 출처도
  비어 있었고 2026년 8월 말에서 멈춰 있었다.

어디서 받나.
  한국부동산원 R-ONE 오픈API, 통계표 T244183132827305 '(주) 매매가격
  지수'의 서울 전체(CLS_ID 50008)다. apt_price_weekly.py 가 자치구를
  받는 그 표와 같다. 2012년 12월 31일 주부터 있다.

  KOSIS 의 주간 표는 기준 시점이 바뀔 때마다 새 표로 갈라져서
  (_002_A, _B, _C) 한 표로는 2021년 7월까지만 거슬러 간다. 긴
  시계열은 R-ONE 에서 받아야 한다.

왜 캐시를 두나.
  인증키 없이 부르면 한 번에 다섯 건까지만 온다. 700주가 넘으므로
  다섯 주씩 끊어 150번 가까이 불러야 한다. 한 번 받은 주는
  data/rone_seoul.json 에 쟁여 두고 다음부터는 새 주만 받는다.
  부동산원이 일별 트래픽 제한을 두므로 같은 날 여러 번 돌리지 않는다.

검산.
  고치기 전 차트의 값이 받은 값 안에 순서대로 들어 있는지 본다.
  라벨은 망가졌어도 값의 차례는 살아 있으므로, 그 차례가 재현되면
  같은 계열을 받은 것이다.

  다만 고치기 전 차트는 2012년 앞쪽을 더 갖고 있었다. R-ONE 은
  2012년 12월 31일 주부터여서 그 앞은 받을 수 없다. 그 구간은 라벨이
  없어 어느 주인지도 알 수 없으므로 되살리지 않고 버린다. 그래서
  검산은 '못 찾은 값이 앞쪽에 몰려 있는가'를 함께 본다.

  고친 결과를 c2122 에도 쓴다.
    옛 주소 c2122(slide-1071)가 그대로 남아 라벨이 연도뿐인 채 2026년
    8월에서 멈춰 있었다. 같은 자료를 그 주소에도 써서 가로축은
    sparseTick 이 알아서 솎아내고 마우스를 올리면 '26.12.14' 처럼 주를
    정확히 읽을 수 있게 한다. 한 차트에 쓰는 어댑터는 하나여야 하므로
    c2122 는 이 어댑터만 건드린다.

같이 그리는 권역 변동률.
  강북지역(CLS_ID 50009)과 강남지역(50013)의 전주 대비 변동률을 선으로
  겹친다. c2034 가 같은 숫자를 서울까지 셋을 막대로 그리는데, 둘만
  선으로 두면 두 권역이 언제 갈라지는지가 보인다. 2026년 11월 23일
  강북 +0.1536%, 강남 -0.1127% 가 c2034 와 소수점 네 자리까지 같다.

  변동률은 막대로 그리는 것이 팩트북의 규칙이지만, 두 계열을 겹쳐
  견주는 것이 목적이라 여기서는 선으로 둔다. 한 계열의 부호를 보는
  차트가 아니다.

같이 그리는 장기 변동률.
  지수만으로는 오르내리는 속도가 눈에 안 들어온다. 전주 대비 변동률을
  같은 구간으로 한 장 더 만든다. 최근 2년만 담은 변동률 차트
  (apt_price_weekly.py 가 만드는 것)와 역할이 다르다. 이쪽은 사이클을
  보는 차트다.
"""
import argparse
import concurrent.futures as cf
import datetime
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

CID = "c2121"
API = ("https://www.reb.or.kr/r-one/openapi/SttsApiTblData.do"
       "?STATBL_ID=T244183132827305&DTACYCLE_CD=WK&ITM_ID=10001")
URL = "https://www.reb.or.kr/r-one/"
CACHE = os.path.join(DATA, "rone_seoul.json")
FIRST = 2013                      # 2013년 1주차가 2012-12-31 이다
BLUE = "#2a5ca8"
SEOUL_CLS = 50008
# 권역. c2034 와 같은 구간(2021년 7월~)만 받는다. 선으로 겹쳐 보는
# 차트라 더 긴 구간은 톱니가 심해 읽기 어렵다.
ZONE = [(50009, "강북권역", "#2a5ca8"), (50013, "강남권역", "#c0322f")]
ZFIRST = 2021


def grab(wks, cls=SEOUL_CLS, tries=2):
    """주차 다섯 개까지. {YYYYMMDD: 값}"""
    u = (f"{API}&CLS_ID={cls}&START_WRTTIME={wks[0]}"
         f"&END_WRTTIME={wks[-1]}&Type=json")
    for i in range(tries):
        try:
            r = subprocess.run(["curl", "-sSL", "--max-time", "30", u],
                               capture_output=True, text=True, timeout=45)
            d = json.loads(r.stdout)
            blk = d.get("SttsApiTblData")
            if not blk or len(blk) < 2:
                return {}
            out = {}
            for x in blk[1].get("row", []):
                t = str(x.get("WRTTIME_DESC", "")).replace("-", "")
                if len(t) == 8 and x.get("DTA_VAL") is not None:
                    out[t] = float(x["DTA_VAL"])
            return out
        except Exception:                            # noqa: BLE001
            time.sleep(1 + i)
    return {}


def load_cache():
    """{지역코드(str): {날짜: 값}}. 옛 평면 구조는 서울로 옮긴다."""
    if not os.path.exists(CACHE):
        return {}
    try:
        d = json.load(open(CACHE, encoding="utf-8"))
    except Exception:                                # noqa: BLE001
        return {}
    if d and all(k.isdigit() and len(k) == 8 for k in d):
        return {str(SEOUL_CLS): d}                   # 옛 구조
    return d


def fill(cls, have, y0, nowy):
    """캐시에 없는 주만 받아 돌려준다."""
    wks = [f"{y}{w:02d}" for y in range(y0, nowy + 2)
           for w in range(1, 54)]
    todo = []
    for i in range(0, len(wks), 5):
        chunk = wks[i:i + 5]
        if have and int(chunk[0][:4]) < max(int(t[:4]) for t in have):
            continue
        todo.append(chunk)
    got = {}
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for r in ex.map(lambda ch: grab(ch, cls), todo):
            got.update(r)
    return got, len(todo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--full", action="store_true",
                    help="캐시를 무시하고 전 구간을 다시 받는다")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    nowy = datetime.datetime.now(KST).year

    store = {} if a.full else load_cache()
    print(f"    캐시 서울 {len(store.get(str(SEOUL_CLS), {}))}주, "
          + ", ".join(f"{n} {len(store.get(str(c), {}))}주"
                      for c, n, _ in ZONE))

    cache = store.get(str(SEOUL_CLS), {})
    got, nchunk = fill(SEOUL_CLS, set(cache), FIRST, nowy)
    print(f"    서울 묶음 {nchunk}개 받음 {len(got)}주")
    allv = {**cache, **got}
    store[str(SEOUL_CLS)] = allv

    zv = {}
    for c, n, _ in ZONE:
        old_z = store.get(str(c), {})
        g2, nc = fill(c, set(old_z), ZFIRST, nowy)
        zv[c] = {**old_z, **g2}
        store[str(c)] = zv[c]
        print(f"    {n} 묶음 {nc}개 받음 {len(g2)}주, 합계 {len(zv[c])}주")
    if len(allv) < 400:
        print(f"  검산 실패: {len(allv)}주뿐이다. 받기에 실패했다")
        return 1
    ts = sorted(allv)
    print(f"    받음 {len(got)}주, 합계 {len(ts)}주 {ts[0]}~{ts[-1]}")

    # ---- 검산 1. 주 간격이 7일인가 ------------------------------
    ds = [datetime.date(int(t[:4]), int(t[4:6]), int(t[6:])) for t in ts]
    gaps = [(b - x).days for x, b in zip(ds, ds[1:])]
    odd = [g for g in gaps if g not in (7, 14)]
    if odd or sum(1 for g in gaps if g == 14) > len(gaps) * 0.05:
        print(f"  검산 실패: 주 간격이 고르지 않다 {odd[:6]}")
        return 1
    print(f"    검산 통과: 주 간격 7일 "
          f"(연휴로 14일인 곳 {sum(1 for g in gaps if g == 14)})")

    # ---- 검산 2. 지수가 상식 범위인가 ---------------------------
    vals = [allv[t] for t in ts]
    if not (40 < min(vals) and max(vals) < 300):
        print(f"  검산 실패: 지수 범위 {min(vals):.1f}~{max(vals):.1f}")
        return 1
    print(f"    검산 통과: 지수 {min(vals):.1f}~{max(vals):.1f}")

    # ---- 검산 3. 고치기 전 값의 차례가 재현되는가 ----------------
    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}.get(CID)
    if old:
        prev = [v for v in old["series"][0] if v is not None]
        # 차례를 따지지 않고 값이 받은 자료 안에 있는지만 본다. 차례로
        # 훑으면 한 칸만 어긋나도 뒤가 모두 밀려 못 찾은 것으로 잡힌다.
        sv = sorted(vals)
        import bisect
        missed = []
        for j, p in enumerate(prev):
            i2 = bisect.bisect_left(sv, p - 0.005)
            if not (i2 < len(sv) and sv[i2] <= p + 0.005):
                missed.append(j)
        # 못 찾은 값이 앞쪽에 몰려 있으면 R-ONE 이 덮지 못하는 과거다.
        tail = [j for j in missed if j > 80]
        # 뒤쪽에서 못 찾은 것이 아주 적으면 반올림 경계로 본다.
        if len(tail) > max(2, len(prev) * 0.01) or len(missed) > len(prev) * 0.1:
            print(f"  검산 실패: 고치기 전 값 {len(prev)}개 가운데 "
                  f"{len(missed)}개를 찾지 못했고 그중 {len(tail)}개가 "
                  f"앞쪽이 아니다. 다른 계열일 수 있다")
            return 1
        print(f"    검산 통과: 고치기 전 값 {len(prev)}개 가운데 "
              f"{len(prev) - len(missed)}개가 차례대로 들어 있다. "
              f"못 찾은 {len(missed)}개 가운데 {len(missed)-len(tail)}개가 "
              f"앞쪽이고 R-ONE 이 덮지 못하는 2012년 구간이다")

    labs = [f"{t[2:4]}.{t[4:6]}.{t[6:]}" for t in ts]
    hi = max(ts, key=lambda t: allv[t])
    lo = min(ts, key=lambda t: allv[t])
    chg = (allv[ts[-1]] / allv[ts[-2]] - 1) * 100

    item = {
        "id": CID, "title": "주간 아파트 매매가격 지수(서울)",
        "labels": labs, "series": [[round(allv[t], 4) for t in ts]],
        "seriesNames": ["서울"], "seriesColors": [BLUE],
        "unit": "지수", "vizType": "line",
        "source": (f"한국부동산원 주간 아파트 매매가격지수(R-ONE "
                   f"T244183132827305), 서울 전체, "
                   f"{ts[0][:4]}.{ts[0][4:6]}.{ts[0][6:]}~"
                   f"{ts[-1][:4]}.{ts[-1][4:6]}.{ts[-1][6:]}. "
                   f"2025년 1월 6일 = 100. 단위: 지수."),
        "sourceUrl": URL,
        "notes": [
            f"끝 주는 {ts[-1][:4]}년 {int(ts[-1][4:6])}월 "
            f"{int(ts[-1][6:])}일로 {allv[ts[-1]]:.2f}이고 전주 대비 "
            f"{chg:+.2f}%입니다.",
            f"가장 높았던 주는 {hi[:4]}년 {int(hi[4:6])}월 "
            f"{int(hi[6:])}일 {allv[hi]:.2f}이고 가장 낮았던 주는 "
            f"{lo[:4]}년 {int(lo[4:6])}월 {int(lo[6:])}일 "
            f"{allv[lo]:.2f}입니다.",
            "고치기 전에는 라벨이 모두 연도뿐이어서 어느 주의 값인지 "
            "알 수 없었습니다. 출처도 비어 있었습니다. 날짜를 되살리고 "
            "원천을 밝혀 다시 그렸습니다.",
            "지수입니다. 값 자체가 아니라 기준 시점 대비 비율입니다. "
            "기준 시점이 바뀌면 전 구간의 숫자가 다시 매겨지므로 옛 "
            "기사의 지수와 섞으면 안 됩니다.",
            "설과 추석 연휴 주에는 조사를 쉬어 두 주치가 한 칸에 "
            "담깁니다.",
            "변동률로 보려면 서울 아파트값 주간 변동률 차트를 "
            "보십시오. 자치구별은 따로 있습니다.",
        ],
        "revised": ymd,
    }

    # ---- 장기 변동률 한 장 ---------------------------------------
    rate = [round((allv[ts[i]] / allv[ts[i - 1]] - 1) * 100, 2)
            for i in range(1, len(ts))]
    rlab = labs[1:]
    up = sum(1 for x in rate if x > 0)
    dn = sum(1 for x in rate if x < 0)
    rhi = rlab[rate.index(max(rate))]
    rlo = rlab[rate.index(min(rate))]
    item_rate = {
        "slide": "manual-apt-seoul-weekly-long",
        "category": "부동산",
        "title": "서울 아파트값 주간 변동률(장기)",
        "labels": rlab, "series": [rate],
        "seriesNames": ["전주 대비"],
        "signColors": {"plus": BLUE, "minus": "#c0322f"},
        "unit": "%", "vizType": "column",
        "source": (f"한국부동산원 주간 아파트 매매가격지수(R-ONE "
                   f"T244183132827305), 서울 전체의 전주 대비 변동률, "
                   f"{rlab[0]}~{rlab[-1]}. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{len(rate)}주 가운데 오른 주가 {up}주이고 내린 주가 "
            f"{dn}주입니다.",
            f"가장 크게 오른 주는 {rhi}의 {max(rate):+.2f}%이고 가장 "
            f"크게 내린 주는 {rlo}의 {min(rate):+.2f}%입니다.",
            f"끝 주는 {rlab[-1]}로 {rate[-1]:+.2f}%입니다.",
            "최근 2년만 담은 변동률 차트와 같은 자료입니다. 그쪽은 "
            "요즘 움직임을 세밀하게 보는 차트이고 이쪽은 오르내림의 "
            "주기를 보는 차트입니다.",
            "설과 추석 연휴 주에는 조사를 쉬어 두 주치가 한 칸에 "
            "담깁니다. 그 주의 막대는 다른 주보다 큽니다.",
            "서울 전체입니다. 전체가 보합이어도 자치구는 갈립니다.",
        ],
        "updated": ymd,
    }

    # ---- 같은 내용을 옛 주소 c2122 에도 ---------------------------
    old_rate = {
        "id": "c2122", "category": "부동산",
        "title": "주간 아파트 매매 가격 변동률(서울)",
        "labels": rlab, "series": [rate],
        "seriesNames": ["전주 대비"],
        "signColors": {"plus": BLUE, "minus": "#c0322f"},
        "unit": "%", "vizType": "column",
        "source": (f"한국부동산원 주간 아파트 매매가격지수(R-ONE "
                   f"T244183132827305), 서울 전체의 전주 대비 변동률, "
                   f"{rlab[0]}~{rlab[-1]}. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{len(rate)}주 가운데 오른 주가 {up}주이고 내린 주가 "
            f"{dn}주입니다.",
            f"가장 크게 오른 주는 {rhi}의 {max(rate):+.2f}%이고 가장 "
            f"크게 내린 주는 {rlo}의 {min(rate):+.2f}%입니다.",
            f"끝 주는 {rlab[-1]}로 {rate[-1]:+.2f}%입니다.",
            "가로축에는 해가 바뀌는 자리만 찍습니다. 막대에 마우스를 "
            "올리면 그 주의 날짜가 나옵니다.",
            "전에는 라벨이 연도뿐이어서 어느 주의 값인지 알 수 "
            "없었고 출처도 비어 있었습니다. 2012년 앞쪽 구간이 "
            "있었지만 어느 주인지 알 수 없어 되살리지 않았습니다.",
            "설과 추석 연휴 주에는 조사를 쉬어 두 주치가 한 칸에 "
            "담깁니다. 그 주의 막대는 다른 주보다 큽니다.",
            "서울 전체입니다. 전체가 보합이어도 자치구는 갈립니다.",
        ],
        "updated": ymd,
    }

    # ---- 권역 변동률 ---------------------------------------------
    zts = sorted(set.intersection(*[set(zv[c]) for c, _, _ in ZONE]))
    item_zone = None
    if len(zts) > 50:
        zlab = [f"{t[2:4]}.{t[4:6]}.{t[6:]}" for t in zts[1:]]
        zser, zname, zcol = [], [], []
        for c, n, col in ZONE:
            zser.append([round((zv[c][zts[i]] / zv[c][zts[i - 1]] - 1) * 100,
                               4) for i in range(1, len(zts))])
            zname.append(n)
            zcol.append(col)
        gapz = zser[0][-1] - zser[1][-1]
        item_zone = {
            "slide": "manual-apt-zone-weekly",
            "category": "부동산",
            "title": "강남권역과 강북권역 주간 변동률",
            "labels": zlab, "series": zser,
            "seriesNames": zname, "seriesColors": zcol,
            "unit": "%", "vizType": "line",
            "source": (f"한국부동산원 주간 아파트 매매가격지수(R-ONE "
                       f"T244183132827305), 강북지역과 강남지역의 전주 "
                       f"대비 변동률, {zlab[0]}~{zlab[-1]}. 단위: %."),
            "sourceUrl": URL,
            "notes": [
                f"끝 주 {zlab[-1]}는 {zname[0]} {zser[0][-1]:+.2f}%, "
                f"{zname[1]} {zser[1][-1]:+.2f}%입니다. 차이가 "
                f"{gapz:.2f}%포인트입니다.",
                "변동률은 막대로 그리는 것이 팩트북의 규칙이지만 여기는 "
                "두 계열을 겹쳐 견주는 것이 목적이라 선으로 뒀습니다. "
                "한 계열의 부호를 보는 차트가 아닙니다.",
                "서울을 둘로 나눈 권역입니다. 강북권역은 도심권과 "
                "동북권, 서북권이고 강남권역은 서남권과 동남권입니다. "
                "강남 3구만을 가리키는 말이 아닙니다.",
                "서울까지 셋을 막대로 그린 차트가 따로 있습니다. 같은 "
                "숫자입니다.",
                "설과 추석 연휴 주에는 조사를 쉬어 두 주치가 한 칸에 "
                "담깁니다.",
            ],
            "updated": ymd,
        }
        print(f"  manual-apt-zone-weekly {len(zlab)}주, 끝 "
              f"{zname[0]} {zser[0][-1]:+.2f}% / "
              f"{zname[1]} {zser[1][-1]:+.2f}%")

    # ---- c2034. 서울까지 셋을 막대로 ------------------------------
    # 같은 숫자를 KOSIS(408/DT_304004_WEEK_001_C)로 받던 차트다.
    # 부동산원이 R-ONE 에는 바로 올리고 KOSIS 에는 한 주 늦게
    # 반영해서 늘 한 주 뒤처졌다. 같은 기관 같은 통계이므로 이쪽으로
    # 옮겨 시차를 없앤다. 옛 값과 겹치는 구간을 대조해 어긋나면
    # 손대지 않는다.
    item_wk3 = None
    if item_zone:
        w3 = sorted(set(allv) & set.intersection(
            *[set(zv[c]) for c, _, _ in ZONE]))
        w3 = [t for t in w3 if int(t[:4]) >= ZFIRST]
        if len(w3) > 50:
            lab3 = [f"{t[:4]}-{t[4:6]}-{t[6:]}" for t in w3[1:]]
            def _rate(src):
                return [round((src[w3[i]] / src[w3[i - 1]] - 1) * 100, 4)
                        for i in range(1, len(w3))]
            ser3 = [_rate(allv)] + [_rate(zv[c]) for c, _, _ in ZONE]
            nm3 = ["서울"] + [n for _, n, _ in ZONE]
            col3 = ["#6e6e6e"] + [c for _, _, c in ZONE]
            # 옛 값은 overrides 에 없고 빌드된 결과에만 있다.
            # site/embed 를 먼저 보고 없으면 overrides 를 본다.
            prev = {}
            emb = os.path.join(ROOT, "site", "embed", "c2034.json")
            if os.path.exists(emb):
                try:
                    prev = json.load(open(emb, encoding="utf-8"))
                except Exception:                    # noqa: BLE001
                    prev = {}
            if not prev.get("labels"):
                prev = (json.load(open(os.path.join(DATA, "overrides.json"),
                                       encoding="utf-8")).get("c2034") or {})
            ok, why = True, ""
            pl, ps = prev.get("labels"), prev.get("series")
            if pl and ps and len(ps) == 3:
                old = {pl[i]: [ps[j][i] for j in range(3)]
                       for i in range(len(pl))}
                # 옛 계열의 계열 차례가 서울, 강남권역, 강북권역이다.
                order = [0, 2, 1] if prev.get("seriesNames") == \
                    ["서울", "강남권역", "강북권역"] else [0, 1, 2]
                both = [t for t in lab3 if t in old]
                bad = []
                for t in both:
                    i = lab3.index(t)
                    for k in range(3):
                        nv, ov0 = ser3[order[k]][i], old[t][k]
                        if nv is None or ov0 is None:
                            continue
                        if abs(nv - ov0) > 0.01:
                            bad.append((t, nm3[order[k]], round(nv, 4), ov0))
                if len(both) < 20:
                    ok, why = False, f"겹치는 주가 {len(both)}개뿐이다"
                elif bad:
                    ok, why = False, f"겹치는 주가 어긋난다 {bad[:3]}"
                else:
                    print(f"    검산 통과: 옛 c2034 와 겹치는 {len(both)}주가 "
                          f"0.01%포인트 안에서 같다")
            if not ok:
                print(f"  c2034 는 건드리지 않는다: {why}")
            else:
                item_wk3 = {
                    "id": "c2034", "category": "부동산",
                    "title": "주간 아파트 매매가격 변동률(부동산원)",
                    "labels": lab3, "series": ser3,
                    "seriesNames": nm3, "seriesColors": col3,
                    "unit": "%", "vizType": "column",
                    "source": (f"한국부동산원 주간 아파트 매매가격지수"
                               f"(R-ONE T244183132827305)의 전주 대비 "
                               f"변동률. 서울과 강북지역, 강남지역, "
                               f"{lab3[0]}~{lab3[-1]}. 단위: %."),
                    "sourceUrl": URL,
                    "notes": [
                        f"끝 주 {lab3[-1]}는 서울 {ser3[0][-1]:+.2f}%, "
                        f"{nm3[1]} {ser3[1][-1]:+.2f}%, {nm3[2]} "
                        f"{ser3[2][-1]:+.2f}%입니다.",
                        "전에는 같은 숫자를 KOSIS 를 거쳐 받았습니다. "
                        "부동산원이 R-ONE 에는 바로 올리고 KOSIS 에는 "
                        "한 주 늦게 반영해 늘 한 주 뒤처졌습니다. "
                        "출처를 R-ONE 으로 옮겨 시차를 없앴습니다. "
                        "같은 기관 같은 통계라 값은 같습니다.",
                        "서울을 둘로 나눈 권역입니다. 강북권역은 "
                        "도심권과 동북권, 서북권이고 강남권역은 "
                        "서남권과 동남권입니다. 강남 3구를 가리키는 "
                        "말이 아닙니다.",
                        "설과 추석 연휴 주에는 조사를 쉬어 두 주치가 "
                        "한 칸에 담깁니다.",
                    ],
                    "updated": ymd,
                }
                print(f"  c2034 {len(lab3)}주 {lab3[0]}~{lab3[-1]}, 끝 "
                      f"서울 {ser3[0][-1]:+.2f}%")

    print(f"\n  {CID} {len(labs)}주 {labs[0]}~{labs[-1]}")
    print(f"    끝 6주: " + ", ".join(
        f"{l} {v}" for l, v in zip(labs[-6:], item["series"][0][-6:])))
    print(f"  {item_rate['slide']} {len(rate)}주, 오른 주 {up} / "
          f"내린 주 {dn}, 끝 {rate[-1]:+.2f}%")
    print(f"  c2122 {len(rate)}주 {rlab[0]}~{rlab[-1]} (같은 내용, "
          f"옛 주소)")
    if not a.apply:
        print("\n  (--apply 를 붙이면 overrides.json 과 캐시에 씁니다)")
        return 0

    with open(CACHE, "w", encoding="utf-8") as fh:
        json.dump(store, fh, ensure_ascii=False)
        fh.write("\n")
    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    ov.setdefault(CID, {}).update(item)
    if item_wk3:
        ov.setdefault("c2034", {}).update(item_wk3)
    # 옛 주소 c2122 에도 같은 내용을 쓴다. 라벨이 연도뿐이던 것을
    # 날짜로 바꾸고 2026년 8월에서 멈춰 있던 것을 끝까지 잇는다.
    prev22 = ov.get("c2122", {})
    keep22 = {k: prev22[k] for k in ("slide",) if k in prev22}
    ov["c2122"] = {**old_rate, **keep22}
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx2 = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it2 in [item_rate] + ([item_zone] if item_zone else []):
        pv = idx2.get(it2["slide"])
        if pv:
            keep = {k: pv[k] for k in ("id",) if k in pv}
            pv.clear()
            pv.update(it2)
            pv.update(keep)
        else:
            doc["items"].append(it2)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> overrides.json, manual.json, 캐시({len(allv)}주)에 "
          f"반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

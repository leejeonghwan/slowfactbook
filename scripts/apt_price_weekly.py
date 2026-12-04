#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""주간 아파트 매매가격지수 — 서울 자치구별(c0710, c0712)과 변동률 두 장.

  python3 scripts/apt_price_weekly.py            # 미리보기
  python3 scripts/apt_price_weekly.py --apply

표는 한국부동산원 전국주택가격동향조사 주간 아파트 매매가격지수
(KOSIS 408/DT_304004_WEEK_002_*)다.

접미사를 훑어야 하는 이유.
  한국부동산원은 지수의 기준 시점을 바꿀 때마다 KOSIS 에 새 표를
  만들고 옛 표는 그 자리에서 멈춰 둔다. 그래서 표 번호를 코드에
  박아 두면 어느 날 조용히 멈춘다. 실제로 이 글을 쓰는 시점에
  _002_A 는 2026년 2월, _002_B 는 2026년 7월에서 끊겼고 살아 있는
  것은 _002_C 다. 그래서 A 부터 차례로 찔러 보고 가장 최근 주를 가진
  표를 쓴다.

자치구 코드.
  분류축 메타(type=OBJ)가 비어 있어서 지역 코드가 항목 메타(type=ITM)
  쪽에 섞여 나온다. itmId 는 T001(매매가격지수)이고 지역은 objL1 로
  넣는다. 이걸 뒤집으면 전부 err 21 이 난다. 서울 자치구는 a7 로
  시작하는 여덟 자리 코드 25개이고, 이름에 '구'가 빠져 있어서
  ('종로'가 아니라 '종로구'가 아니다) 붙여 써야 한다.

왜 과거 값을 그대로 잇지 않고 전 구간을 다시 썼는가.
  기존 두 차트의 값은 이 표와 같은 계열이 아니다. 같은 주의 값을
  나눠 보면 비율이 1.121~1.133 사이에서 1% 폭으로 흔들린다. 기준
  시점만 다른 같은 원자료라면 이 비율이 상수여야 한다. 출처가 적혀
  있지 않아 어느 자료인지 특정하지 못했고, c0712 는 꼬리 라벨이
  'Untitled 1'~'Untitled 10' 으로 깨진 채 멈춰 있었다. 알 수 없는
  기준에 새 값을 이어 붙이면 조용히 틀린 차트가 되므로, 출처가
  분명한 한 기준으로 전 구간을 다시 그린다.
  대신 c0712 가 갖고 있던 2008~2021년 구간은 버린다. 주간 지수는
  2021년 7월 표본 개편 앞뒤가 이어지지 않고, KOSIS 가 공개하는
  주간 자료도 개편 이후부터다.

검산.
  기존 값으로 대조할 수 없으므로 표 안에서 맞춘다.
    - 자치구 25개가 모두 왔는가
    - 주 간격이 7일로 고르게 이어지는가
    - 지수가 터무니없는 값이 아닌가
    - 서울 전체(a7)가 자치구 최솟값과 최댓값 사이에 있는가
  마지막 것이 핵심이다. 서울 전체는 자치구를 가중평균한 값이라 그
  범위를 벗어나면 축이나 코드가 어긋난 것이다.
"""
import argparse
import concurrent.futures as _cf
import subprocess as _sp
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

ORG = "408"

# ---- 한국부동산원 R-ONE ------------------------------------------
# KOSIS 는 부동산원 발표보다 며칠 늦는다. 목요일에 나온 주가 KOSIS 에
# 뜨기 전까지는 비어 보인다. 그래서 KOSIS 로 과거 전체를 받고, 그보다
# 최근 주가 R-ONE 에 있으면 거기서 받아 이어 붙인다.
#
# 두 자료가 같은 계열인지 검산 6이 본다. 2026년 11월 23일 서울 전체가
# KOSIS 103.3217978, R-ONE 103.321797841861 로 같았다.
#
# 인증키 없이도 부른다. 키가 없으면 한 번에 5건까지만 오므로 지역을
# 하나씩, 주를 다섯 주씩 끊어 부른다. 지역 26곳이라 호출이 26번이다.
RONE = ("https://www.reb.or.kr/r-one/openapi/SttsApiTblData.do"
        "?STATBL_ID=T244183132827305&DTACYCLE_CD=WK&ITM_ID=10001")
RGU = {"종로구": 50043, "중구": 50044, "용산구": 50045, "성동구": 50047,
       "광진구": 50048, "동대문구": 50049, "중랑구": 50050,
       "성북구": 50051, "강북구": 50052, "도봉구": 50053,
       "노원구": 50054, "은평구": 50056, "서대문구": 50057,
       "마포구": 50058, "양천구": 50060, "강서구": 50061,
       "구로구": 50062, "금천구": 50063, "영등포구": 50064,
       "동작구": 50065, "관악구": 50066, "서초구": 50067,
       "강남구": 50068, "송파구": 50069, "강동구": 50070}
RSEOUL = 50008
# R-ONE 으로 보탠 주를 쟁여 둔다. 깃허브 액션 환경에서 부동산원 호출이
# 막히면 KOSIS 만 남아 최신 주가 사라지는데, 캐시가 있으면 그 주를
# 지킨다. 실제로 그 일이 있었다. 2026년 12월 4일 액션이 11월 30일을
# 지우고 11월 23일까지로 되돌렸다.
#   {"20261130": {"종로구": 105.4, ..., "__seoul__": 103.3}}
RCACHE = "rone_gu.json"
BASE = "DT_304004_WEEK_002_"
SEOUL = "a7"
# (코드, 차트에 쓸 이름). KOSIS 이름에는 '구'가 빠져 있다.
GU = [("a7010101", "종로구"), ("a7010102", "중구"), ("a7010103", "용산구"),
      ("a7010201", "성동구"), ("a7010202", "광진구"),
      ("a7010203", "동대문구"), ("a7010204", "중랑구"),
      ("a7010205", "성북구"), ("a7010206", "강북구"),
      ("a7010207", "도봉구"), ("a7010208", "노원구"),
      ("a7010301", "은평구"), ("a7010302", "서대문구"),
      ("a7010303", "마포구"), ("a7020101", "양천구"),
      ("a7020102", "강서구"), ("a7020103", "구로구"),
      ("a7020104", "금천구"), ("a7020105", "영등포구"),
      ("a7020106", "동작구"), ("a7020107", "관악구"),
      ("a7020201", "서초구"), ("a7020202", "강남구"),
      ("a7020203", "송파구"), ("a7020204", "강동구")]
PICK7 = ["용산구", "성동구", "마포구", "양천구", "서초구", "강남구", "송파구"]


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


def pull(key, tbl, codes, tries=3):
    """{지역코드: {YYYYMMDD: 값}}."""
    p = {"method": "getList", "apiKey": key, "orgId": ORG, "tblId": tbl,
         "itmId": "T001+", "objL1": "+".join(codes) + "+",
         "format": "json", "jsonVD": "Y", "prdSe": "W",
         "startPrdDe": "20000101", "endPrdDe": "20301231"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(p, safe="+"))
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=120))
            if isinstance(d, dict):
                raise RuntimeError(f"KOSIS err {d.get('err')}")
            out = {}
            for r in d:
                if r.get("DT") in (None, "", "-"):
                    continue
                out.setdefault(r["C1"], {})[r["PRD_DE"]] = float(r["DT"])
            return out
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"{tbl} 를 받지 못했다: {last}")


def newest(key):
    """살아 있는 표를 고른다. 가장 최근 주를 가진 접미사가 이긴다."""
    best = None
    for sfx in "ABCDEFGHIJ":
        tbl = BASE + sfx
        try:
            v = pull(key, tbl, [SEOUL], tries=1)
        except Exception:                            # noqa: BLE001
            continue
        if not v.get(SEOUL):
            continue
        end = max(v[SEOUL])
        print(f"    {tbl}: {len(v[SEOUL])}주, 끝 {end}")
        if best is None or end > best[1]:
            best = (tbl, end)
    if not best:
        raise RuntimeError("주간 표를 하나도 열지 못했다")
    print(f"    -> {best[0]} 를 쓴다 (끝 {best[1]})")
    return best[0]


def rone_one(cls, wks):
    """{시점(YYYYMMDD): 값}. 못 받으면 빈 사전."""
    u = f"{RONE}&START_WRTTIME={wks[0]}&END_WRTTIME={wks[-1]}&Type=json"
    try:
        r = _sp.run(["curl", "-sSL", "--max-time", "30",
                     u + f"&CLS_ID={cls}"],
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
    except Exception:                                # noqa: BLE001
        return {}


def rone_weeks(after):
    """KOSIS 마지막 주 다음부터 R-ONE 이 가진 주를 찾는다.

    주차 번호(YYYYWW)와 날짜의 대응을 모르므로 서울 전체를 한 주씩
    찔러 보고 WRTTIME_DESC 로 날짜를 읽는다. 다섯 주면 넉넉하다.
    """
    y = int(after[:4])
    found = {}
    cand = [f"{y}{w:02d}" for w in range(1, 54)] + \
           [f"{y + 1}{w:02d}" for w in range(1, 6)]
    # 전부 찔러 볼 필요는 없다. 마지막 주의 주차를 먼저 찾는다.
    base = None
    with _cf.ThreadPoolExecutor(max_workers=12) as ex:
        for wk, got in zip(cand, ex.map(
                lambda w: rone_one(RSEOUL, [w]), cand)):
            if after in got:
                base = cand.index(wk)
                break
    if base is None:
        return None, []
    nxt = cand[base + 1:base + 6]
    with _cf.ThreadPoolExecutor(max_workers=6) as ex:
        for wk, got in zip(nxt, ex.map(
                lambda w: rone_one(RSEOUL, [w]), nxt)):
            for t in got:
                if t > after:
                    found[t] = wk
    return cand[base], sorted(found.items())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("KOSIS_API_KEY")
    if not key:
        print("KOSIS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    tbl = newest(key)
    v = pull(key, tbl, [c for c, _ in GU] + [SEOUL])

    # ---- R-ONE 으로 뒤를 잇는다 ----------------------------------
    kend = max(w for c, _ in GU for w in v.get(c, {}))
    rcp = os.path.join(DATA, RCACHE)
    rcache = {}
    if os.path.exists(rcp):
        try:
            rcache = json.load(open(rcp, encoding="utf-8"))
        except Exception:                            # noqa: BLE001
            rcache = {}

    kwk, newer = rone_weeks(kend)
    if newer:
        wmap = {t: wk for t, wk in newer}
        # KOSIS 의 마지막 주까지 함께 받아 두 자료가 같은지 본다.
        wks = sorted({kwk} | set(wmap.values()))
        tgt = {**{n: c for n, c in RGU.items()}, "__seoul__": RSEOUL}
        name2code = {n: c for c, n in GU}
        with _cf.ThreadPoolExecutor(max_workers=10) as ex:
            got = dict(zip(tgt, ex.map(lambda c: rone_one(c, wks),
                                       tgt.values())))
        # 검산 6. 겹치는 주에서 두 자료가 같은가
        same, gaps = 0, []
        for n, c in RGU.items():
            kc = name2code.get(n)
            if not kc:
                continue
            for t, val in (got.get(n) or {}).items():
                if t not in v.get(kc, {}):
                    continue
                same += 1
                if abs(v[kc][t] - val) > 0.0005:
                    gaps.append((n, t, v[kc][t], val))
        if gaps or same < 20:
            print(f"  검산 실패: KOSIS 와 R-ONE 이 겹치는 주에서 다르다 "
                  f"(대조 {same}칸, 어긋남 {len(gaps)}칸) {gaps[:4]}. "
                  f"이어 붙일 수 없다")
            return 1
        for n, c in RGU.items():
            kc = name2code.get(n)
            if kc and got.get(n):
                for t, val in got[n].items():
                    if t > kend:
                        v.setdefault(kc, {})[t] = val
                        rcache.setdefault(t, {})[n] = val
        if got.get("__seoul__"):
            for t, val in got["__seoul__"].items():
                if t > kend:
                    v.setdefault(SEOUL, {})[t] = val
                    rcache.setdefault(t, {})["__seoul__"] = val
        added = sorted({t for t, _ in newer})
        print(f"    R-ONE 으로 {len(added)}주 보탬 {added} "
              f"(KOSIS 는 {kend}까지, 겹치는 주 {same}칸 일치)")
    else:
        # R-ONE 을 부르지 못했거나 새 주가 없다. 캐시에 KOSIS 보다
        # 새 주가 있으면 그걸로 메운다.
        name2code = {n: c for c, n in GU}
        used = []
        for t in sorted(rcache):
            if t <= kend:
                continue
            row = rcache[t]
            if not all(n in row for n in RGU):
                continue
            for n, val in row.items():
                if n == "__seoul__":
                    v.setdefault(SEOUL, {})[t] = val
                elif name2code.get(n):
                    v.setdefault(name2code[n], {})[t] = val
            used.append(t)
        if used:
            print(f"    R-ONE 을 부르지 못했다. 캐시로 {len(used)}주 "
                  f"메움 {used} (KOSIS 는 {kend}까지)")
        else:
            print(f"    R-ONE 에 KOSIS({kend}) 보다 새 주가 없다")

    # 검산 1. 자치구가 다 왔는가
    miss = [n for c, n in GU if not v.get(c)]
    if miss:
        print(f"  검산 실패: 받지 못한 자치구 {miss}")
        return 1

    weeks = sorted(set().union(*[set(v[c]) for c, _ in GU]))
    full = [w for w in weeks if all(w in v[c] for c, _ in GU)]
    if len(full) < 100:
        print(f"  검산 실패: 25개 구가 모두 있는 주가 {len(full)}주뿐이다")
        return 1

    # 검산 2. 주 간격이 7일인가. 설과 추석 연휴 주에는 조사를 쉬어서
    # 14일 틈이 생긴다. 그건 받아 주되 드물어야 한다.
    ds = [datetime.date(int(w[:4]), int(w[4:6]), int(w[6:])) for w in full]
    gaps = [(b - x).days for x, b in zip(ds, ds[1:])]
    odd = [g for g in gaps if g not in (7, 14)]
    skips = [g for g in gaps if g == 14]
    if odd or len(skips) > len(gaps) * 0.03:
        print(f"  검산 실패: 주 간격이 고르지 않다 "
              f"(7일도 14일도 아닌 틈 {odd[:6]}, 14일 틈 {len(skips)}개)")
        return 1
    holi = [f"{ds[i].year}-{ds[i].month:02d}-{ds[i].day:02d}"
            for i, g in enumerate(gaps) if g == 14]

    # 검산 3. 지수가 터무니없지 않은가
    allv = [v[c][w] for c, _ in GU for w in full]
    if not (30 < min(allv) and max(allv) < 300):
        print(f"  검산 실패: 지수 범위가 {min(allv):.1f}~{max(allv):.1f}")
        return 1

    # 검산 4. 서울 전체가 자치구 범위 안에 있는가
    out_of = []
    for w in full:
        s = v.get(SEOUL, {}).get(w)
        if s is None:
            continue
        lo = min(v[c][w] for c, _ in GU)
        hi = max(v[c][w] for c, _ in GU)
        if not lo - 0.01 <= s <= hi + 0.01:
            out_of.append(w)
    if len(out_of) > len(full) * 0.02:
        print(f"  검산 실패: 서울 전체가 자치구 범위를 벗어난 주 "
              f"{len(out_of)}개 {out_of[:5]}")
        return 1
    print(f"    검산 통과: 자치구 25개, {len(full)}주 "
          f"{full[0]}~{full[-1]}, 지수 {min(allv):.1f}~{max(allv):.1f}, "
          f"서울 전체가 범위를 벗어난 주 {len(out_of)}개")

    labs = [f"{w[2:4]}.{w[4:6]}.{w[6:]}" for w in full]
    base = full[0]

    def pack(names):
        return [[round(v[dict((n, c) for c, n in GU)[n]][w], 3)
                 for w in full] for n in names]

    def notes(names):
        mv = [(n, v[dict((n, c) for c, n in GU)[n]][full[-1]]
               - v[dict((n, c) for c, n in GU)[n]][full[0]]) for n in names]
        up = max(mv, key=lambda x: x[1])
        dn = min(mv, key=lambda x: x[1])
        return [
            f"{labs[-1]} 주까지입니다. {full[0][:4]}년 "
            f"{int(full[0][4:6])}월 {int(full[0][6:])}일 이후 지수가 가장 "
            f"많이 오른 곳은 {up[0]}({up[1]:+.1f}), 가장 덜 오른 곳은 "
            f"{dn[0]}({dn[1]:+.1f})입니다.",
            "지수는 기준 시점을 100으로 둔 상대값입니다. 자치구 사이의 "
            "선 높이는 집값의 높낮이가 아니라 기준 시점 대비 변동 폭을 "
            "뜻합니다. 강남구 선이 위에 있다고 강남이 더 비싸다는 말이 "
            "아닙니다.",
            "주간 조사는 표본이 작아 월간 조사보다 흔들립니다. 한두 주의 "
            "움직임으로 방향을 단정하면 안 됩니다.",
            "한국부동산원은 2021년 7월 표본을 크게 개편했습니다. 그 전과 "
            "뒤는 이어지지 않아 이 차트는 개편 이후만 담았습니다. "
            "KOSIS 가 공개하는 주간 자료도 개편 이후부터입니다.",
            "실거래가 아니라 조사원이 매긴 호가와 거래 사례를 섞어 만든 "
            "지수입니다. 거래가 드문 주에는 호가 쪽에 끌립니다.",
            ("설과 추석 연휴가 든 주에는 조사를 쉽니다. "
             + ", ".join(holi) + " 다음 주가 비어 있어 그 자리만 "
             "2주 간격입니다." if holi else
             "조사를 쉰 주는 없습니다."),
            "한국부동산원은 기준 시점을 바꿀 때마다 새 표를 만들고 옛 "
            "표를 멈춥니다. 이 차트는 살아 있는 표를 찾아 쓰기 때문에 "
            "기준이 바뀌면 과거 값도 함께 다시 계산됩니다.",
        ]

    src = (f"한국부동산원 전국주택가격동향조사 주간 아파트 매매가격지수"
           f"(KOSIS {ORG}/{tbl}). 서울 자치구별, "
           f"{full[0][:4]}-{full[0][4:6]}-{full[0][6:]}~"
           f"{full[-1][:4]}-{full[-1][4:6]}-{full[-1][6:]}. "
           f"기준 시점은 표의 지수 기준을 그대로 따릅니다.")
    url = (f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={tbl}")

    out = {
        "c0710": {
            "labels": labs, "series": pack(PICK7),
            "seriesNames": list(PICK7),
            "unit": "지수", "vizType": "line", "spanGaps": True,
            "source": src, "sourceUrl": url,
            "notes": notes(PICK7), "updated": ymd,
        },
        "c0712": {
            "labels": labs, "series": pack([n for _, n in GU]),
            "seriesNames": [n for _, n in GU],
            "unit": "지수", "vizType": "line", "spanGaps": True,
            "source": src, "sourceUrl": url,
            "notes": notes([n for _, n in GU]) + [
                "자치구 25개를 한 장에 겹쳤습니다. 개별 구의 움직임을 "
                "읽기보다 전체가 어떻게 벌어지고 모이는지를 보는 "
                "차트입니다. 특정 구만 보려면 범례를 눌러 나머지를 "
                "끄면 됩니다.",
                "전에는 2008년부터 그려져 있었지만 출처가 적혀 있지 "
                "않고 꼬리 라벨이 깨진 채 멈춰 있었습니다. 출처가 "
                "분명한 한 기준으로 다시 그렸습니다.",
            ],
            "updated": ymd,
        },
    }

    # ---- 변동률 두 장 --------------------------------------------
    # 지수만 보면 기울기가 완만해지는 것이 눈에 잘 안 띈다. 주간
    # 변동률로 바꾸면 상승이 멎는 자리가 바로 보인다.
    sv = v.get(SEOUL, {})
    sw = [w for w in full if w in sv]
    RECENT = 104                       # 최근 2년만. 전 구간은 막대가 뭉갠다.
    use = sw[-(RECENT + 1):]
    chg = [round((sv[use[i]] / sv[use[i - 1]] - 1) * 100, 2)
           for i in range(1, len(use))]
    clab = [f"{w[2:4]}.{w[4:6]}.{w[6:]}" for w in use[1:]]
    last, prev = full[-1], full[-2]
    gu = sorted(((n, round((v[c][last] / v[c][prev] - 1) * 100, 2))
                 for c, n in GU), key=lambda t: t[1])
    down = [n for n, x in gu if x < 0]
    flat = [n for n, x in gu if abs(x) < 0.005]
    wlab = f"{last[:4]}년 {int(last[4:6])}월 {int(last[6:])}일"

    # 검산 5. 변동률이 상식 범위인가
    wild = [(c, x) for c, x in zip(clab, chg) if abs(x) > 3]
    if wild:
        print(f"  검산 실패: 주간 변동률이 터무니없다 {wild[:4]}")
        return 1
    print(f"    검산 통과: 최근 {len(chg)}주 변동률이 모두 ±3% 안 "
          f"(끝 주 {chg[-1]:+.2f}%)")

    mitems = [
        {"slide": "manual-apt-seoul-weekly",
         "category": "부동산",
         "title": "서울 아파트값 주간 변동률",
         "labels": clab, "series": [chg],
         "seriesNames": ["전주 대비"],
         "signColors": {"plus": "#2a5ca8", "minus": "#c0322f"},
         "unit": "%", "vizType": "column",
         "source": (f"한국부동산원 주간 아파트 매매가격지수"
                    f"(KOSIS {ORG}/{tbl}). 서울 전체, 전주 대비 변동률, "
                    f"최근 {len(chg)}주. 단위: %."),
         "sourceUrl": url,
         "notes": [
             f"끝 주인 {wlab}는 {chg[-1]:+.2f}%입니다. 넉 주 전에는 "
             f"{chg[-5]:+.2f}%, 석 달 전에는 {chg[-13]:+.2f}%였습니다.",
             "지수 차트로는 기울기가 완만해지는 것이 잘 보이지 "
             "않습니다. 변동률로 바꾸면 상승이 멎는 자리가 드러납니다.",
             "전주 대비입니다. 한 주치 변화라 작은 숫자로 보이지만 "
             "0.1%가 한 해로는 5%가 넘습니다.",
             "설과 추석 연휴 주에는 조사를 쉬어 두 주치가 한 칸에 "
             "담깁니다. 그 주의 막대는 다른 주보다 큽니다.",
             "서울 전체 지수는 자치구를 가중평균한 값입니다. 전체가 "
             "보합이어도 안에서는 오르는 구와 내리는 구가 갈릴 수 "
             "있습니다.",
         ],
         "updated": ymd},
        {"slide": "manual-apt-gu-weekly",
         "category": "부동산",
         "title": "서울 자치구별 아파트값 주간 변동률",
         "labels": [n for n, _ in gu], "series": [[x for _, x in gu]],
         "seriesNames": [wlab],
         "signColors": {"plus": "#2a5ca8", "minus": "#c0322f"},
         "unit": "%", "vizType": "bar",
         "source": (f"한국부동산원 주간 아파트 매매가격지수"
                    f"(KOSIS {ORG}/{tbl}). 자치구별 전주 대비 변동률, "
                    f"{wlab} 기준. 단위: %."),
         "sourceUrl": url,
         "notes": [
             (f"{wlab} 기준입니다. 내린 곳이 {len(down)}곳이고 "
              f"가장 많이 내린 곳은 {gu[0][0]} {gu[0][1]:+.2f}%, "
              f"가장 많이 오른 곳은 {gu[-1][0]} {gu[-1][1]:+.2f}%"
              f"입니다."),
             (("내린 곳은 " + ", ".join(down) + "입니다.")
              if down else "내린 곳이 없습니다."),
             "서울 전체가 보합이어도 안에서는 갈립니다. 한 주치 "
             "숫자라 다음 주에 뒤집힐 수 있으니 추세로 읽으려면 몇 "
             "주를 이어 봐야 합니다.",
             "같은 구 안에서도 단지에 따라 다릅니다. 자치구 지수는 "
             "표본 단지를 가중평균한 값입니다.",
         ],
         "updated": ymd},
    ]

    print()
    print(f"  manual-apt-seoul-weekly {len(chg)}주, 끝 {chg[-1]:+.2f}%")
    print(f"  manual-apt-gu-weekly 25구, 하락 {len(down)}곳 "
          f"({gu[0][0]} {gu[0][1]:+.2f}% ~ {gu[-1][0]} {gu[-1][1]:+.2f}%)")
    for cid, x in out.items():
        print(f"  {cid} {len(x['seriesNames'])}계열 {len(x['labels'])}주 "
              f"{x['labels'][0]}~{x['labels'][-1]}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    if rcache:
        # 캐시는 최근 열두 주만 남긴다. KOSIS 가 따라잡으면 쓸모가 없다.
        keep = dict(sorted(rcache.items())[-12:])
        with open(rcp, "w", encoding="utf-8") as fh:
            json.dump(keep, fh, ensure_ascii=False, indent=1)
            fh.write("\n")

    ovp = os.path.join(DATA, "overrides.json")
    o = json.load(open(ovp, encoding="utf-8"))
    for cid, x in out.items():
        o.setdefault(cid, {}).update(x)
        o[cid].pop("revised", None)
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(o, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in mitems:
        prev2 = idx.get(it["slide"])
        if prev2:
            keep = {k: prev2[k] for k in ("id",) if k in prev2}
            prev2.clear()
            prev2.update(it)
            prev2.update(keep)
        else:
            doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> overrides.json 에 {len(out)}장, manual.json 에 "
          f"{len(mitems)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

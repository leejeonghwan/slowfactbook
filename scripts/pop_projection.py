#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""장래인구추계(2025~2075년) 기반 인구 차트 묶음.

  KOSIS_API_KEY=... python3 scripts/pop_projection.py --fetch   # 원자료 받기
  KOSIS_API_KEY=... python3 scripts/pop_projection.py           # 미리보기
  KOSIS_API_KEY=... python3 scripts/pop_projection.py --apply

국가데이터처 장래인구추계(2025~2075년, 2026-12-10 공표)를 받아 전국편
인구 차트를 한꺼번에 다시 세운다. 받는 표는 넷이다.

  DT_1BPA002  주요 인구지표 — 총인구, 3대 연령군, 부양비
  DT_1BPA001  성 및 연령별 추계인구(1세별)
  DT_1BPA003  주요 연령계층별 추계인구
  DT_1BPA004  장래 인구변동요인 — 출생아 수, 사망자 수

추계는 5년마다 새로 나오고 그때마다 끝 연도와 경로가 바뀐다. 2022년
기준 추계는 2072년까지였고 인구 정점을 2020년으로 봤다. 이번 추계는
2075년까지이고 정점을 2030년으로 본다. 외국인 유입이 늘어난 것을
반영한 결과여서, 옛 추계로 그린 차트는 모두 경로가 다르다.

대조해서 어긋나면 아무것도 쓰지 않고 멈춘다.
"""
import argparse, datetime, json, os, re, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(DATA, "pop_projection.json")
KST = datetime.timezone(datetime.timedelta(hours=9))

ORG = "101"
URL2 = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1BPA002"
URL1 = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1BPA001"
URL4 = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1BPA004"

# 가정별 코드. 1 중위, 2 고위, 3 저위.
VARIANT = {"1": "중위", "2": "고위", "3": "저위"}
BASE_Y, END_Y = 2025, 2075   # 이번 추계의 기준 연도와 끝 연도


def call(tbl, itm, o1, o2=None, o3=None, s="1960", e=str(END_Y), key=None):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": tbl, "prdSe": "Y",
         "startPrdDe": s, "endPrdDe": e, "itmId": itm, "objL1": o1}
    if o2:
        q["objL2"] = o2
    if o3:
        q["objL3"] = o3
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=200).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS {tbl}: {str(d)[:160]}")
    return d


def fetch(key):
    out = {"fetched": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
           "base": BASE_Y, "end": END_Y}

    # 1) 주요 인구지표 — 가정 세 개를 한꺼번에
    d = call("DT_1BPA002", "T10+", "1+2+3+", "10+21+22+23+31+32+33+40+41+42+", key=key)
    ind = {}
    for r in d:
        if r.get("DT") in (None, ""):
            continue
        ind.setdefault(r["C1"], {}).setdefault(r["C2"], {})[r["PRD_DE"]] = float(r["DT"])
    out["indicator"] = ind

    # 2) 인구변동요인 — 출생아 수, 사망자 수(천명). 추계 구간만 있다.
    d = call("DT_1BPA004", "T10+", "1+2+3+", "20+30+", s=str(BASE_Y), key=key)
    vit = {}
    for r in d:
        if r.get("DT") in (None, ""):
            continue
        vit.setdefault(r["C1"], {}).setdefault(r["C2"], {})[r["PRD_DE"]] = float(r["DT"])
    out["vital"] = vit

    # 3) 1세별 추계인구(중위, 남녀 전체). 양이 많아 20년씩 끊어 받는다.
    one, agg80 = {}, {}
    for a in range(1960, END_Y + 1, 20):
        b = min(a + 19, END_Y)
        d = call("DT_1BPA001", "T10+", "1+", "0+", "ALL", s=str(a), e=str(b), key=key)
        for r in d:
            if r.get("DT") in (None, ""):
                continue
            # 연령 코드는 등차가 아니다(040=0-4세, 070=10-14세). 이름에서 읽는다.
            nm = str(r["C3_NM"]).replace(" ", "")
            # 1999년 이전은 80세 이상이 1세별로 나뉘어 있지 않고 집계만 있다.
            # 어느 차트도 81세 이상을 따로 쓰지 않으므로 80세 이상은 한 칸으로 묶는다.
            if nm == "80세이상":
                agg80.setdefault(r["PRD_DE"], 0.0)
                agg80[r["PRD_DE"]] += float(r["DT"])
                continue
            if nm == "100세이상":
                age = 100
            else:
                m = re.fullmatch(r"(\d{1,2})세", nm)
                if not m:
                    continue   # 계와 5세 구간은 집계라 건너뛴다
                age = int(m.group(1))
            if age >= 80:
                one.setdefault(r["PRD_DE"], {}).setdefault(80, 0.0)
                one[r["PRD_DE"]][80] += float(r["DT"])
            else:
                one.setdefault(r["PRD_DE"], {})[age] = float(r["DT"])
        print(f"  1세별 {a}~{b} 받음")
    # 1세별이 없는 해는 80세 이상 집계값으로 채운다.
    for y, v in agg80.items():
        one.setdefault(y, {}).setdefault(80, v)
    out["one"] = {y: [v.get(i) for i in range(81)] for y, v in one.items()}

    with open(CACHE, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    print(f"-> {os.path.relpath(CACHE, ROOT)} ({os.path.getsize(CACHE)/1024:.0f}KB)")
    return out



# 2022년 기준 추계(옛 추계)의 중위 총인구. 새 추계와 경로를 견주려고 떠 둔다.
OLD_MID = {
 "2022": 5167.3, "2023": 5171.3, "2024": 5175.1, "2025": 5168.4, "2026": 5160.9,
 "2027": 5153.4, "2028": 5146.0, "2029": 5138.4, "2030": 5130.5, "2031": 5122.4,
 "2032": 5113.5, "2033": 5104.0, "2034": 5093.8, "2035": 5082.5, "2036": 5070.0,
 "2037": 5056.7, "2038": 5041.7, "2039": 5024.7, "2040": 5005.9, "2041": 4985.2,
 "2042": 4962.5, "2043": 4937.9, "2044": 4911.8, "2045": 4883.5, "2046": 4853.2,
 "2047": 4820.7, "2048": 4786.3, "2049": 4749.6, "2050": 4710.7, "2051": 4669.8,
 "2052": 4626.7, "2053": 4581.9, "2054": 4535.1, "2055": 4486.7, "2056": 4437.2,
 "2057": 4386.5, "2058": 4334.9, "2059": 4282.7, "2060": 4230.2, "2061": 4177.5,
 "2062": 4124.8, "2063": 4072.3, "2064": 4020.3, "2065": 3968.6, "2066": 3917.4,
 "2067": 3866.6, "2068": 3816.7, "2069": 3767.2, "2070": 3718.1, "2071": 3669.8,
 "2072": 3622.3}

LAST_OBS = 2024          # 추계표에서 실적으로 확정된 마지막 해
BANDS = ["0-9세", "10-19세", "20-29세", "30-39세", "40-49세",
         "50-59세", "60-69세", "70-79세", "80세 이상"]
BANDS93 = ["10대 미만", "10대", "20대", "30대", "40대",
           "50대", "60대", "70대", "80대 이상"]
SRC_TAIL = ("국가데이터처 장래인구추계(2025~2075년, 2026년 12월 공표). "
            "단위: %s.")
NOTE_BASE = ("2025년 기준 장래인구추계입니다. 2024년까지는 확정된 실적이고 "
             "2025년부터가 추계입니다.")
NOTE_VARIANT = ("추계는 출산율과 기대수명, 국제순이동을 각각 높게 보느냐 낮게 "
                "보느냐에 따라 중위, 고위, 저위로 갈립니다. 보통 인용하는 값은 "
                "중위입니다.")
NOTE_REVISION = ("추계는 5년마다 새로 나오고 그때마다 경로가 바뀝니다. "
                 "2022년 기준 옛 추계는 2072년까지였고 인구가 2020년에 정점을 "
                 "지나 줄어든다고 봤습니다. 이번 추계는 외국인 유입이 늘어난 "
                 "것을 반영해 정점을 2030년으로 열 해 미뤘습니다. 옛 추계로 그린 "
                 "차트와 숫자가 다른 것은 이 때문입니다.")


def bands10(one_year):
    """1세별 101칸(80세 이상은 한 칸)을 열 살 단위 아홉 칸으로."""
    return [sum(one_year[i:i + 10]) for i in range(0, 80, 10)] + [one_year[80]]


def years_str(a, b):
    return [str(y) for y in range(a, b + 1)]


def pick(cur, name_i, labels):
    """기존 차트의 한 계열을 {연도: 값} 으로."""
    old = [str(x) for x in (cur.get("labels") or [])]
    ser = (cur.get("series") or [])[name_i] if len(cur.get("series") or []) > name_i else []
    return {old[i]: v for i, v in enumerate(ser) if i < len(old) and v is not None}


def check_observed(c, cur):
    """실적 구간(1960~2022)의 총인구가 기존 차트와 맞는지 본다."""
    mid = c["indicator"]["1"]["10"]
    old = pick(cur, 0, None)
    bad, diff = [], []
    for y, v in old.items():
        if not ("1960" <= y <= str(LAST_OBS)) or y not in mid:
            continue
        n = round(mid[y] / 1e4, 1)
        # 추계를 새로 낼 때 과거 실적도 총조사 결과로 보정한다. 0.1% 넘게
        # 벌어지면 같은 계열로 볼 수 없다고 보고 멈춘다.
        if abs(n - v) > n * 0.001:
            bad.append((y, v, n))
        elif n != v:
            diff.append((y, v, n))
    return bad, sum(1 for y in old if "1960" <= y <= str(LAST_OBS)), diff


def build_all(c):
    """차트별 {id: 덮어쓸 내용} 을 만든다."""
    ind = c["indicator"]
    mid, hi, lo = ind["1"], ind["2"], ind["3"]
    one = c["one"]
    vit = c["vital"]
    Y = years_str(1960, END_Y)
    out = {}

    def man(v, nd=1):
        return round(v / 1e4, nd)

    # ── 총인구 ─────────────────────────────────────────────────────────
    out["c0098"] = {
        "_labels": years_str(1925, END_Y),
        "_series": [("인구 수.", "obs", lambda y: man(mid["10"][y]) if y in mid["10"] else None),
                    ("장래추계 중위 시나리오.", "prj", lambda y: man(mid["10"][y])),
                    ("장래추계 고위 시나리오.", "prj", lambda y: man(hi["10"][y])),
                    ("장래추계 저위 시나리오.", "prj", lambda y: man(lo["10"][y]))],
        "title": "한국의 인구",
        "unit": "만 명",
        "source": ("국가데이터처 인구총조사와 장래인구추계(2025~2075년, "
                   "2026년 12월 공표). 단위: 만 명."),
        "notes": [NOTE_BASE, NOTE_VARIANT,
                  "1959년까지는 옛 인구 집계이고 1960년부터는 추계표의 실적입니다.",
                  "2030년 5194만 명으로 정점을 지나고, 2046년에 5000만 명을 "
                  "밑돌고, 2075년에 3691만 명이 됩니다.",
                  NOTE_REVISION],
    }

    # ── 3대 연령군 인구 ────────────────────────────────────────────────
    out["c0104"] = {
        "_labels": Y, "_plain": True,
        "_series": [("0~14세.", lambda y: round(mid["21"][y])),
                    ("15~64세.", lambda y: round(mid["22"][y])),
                    ("65세 이상.", lambda y: round(mid["23"][y]))],
        "title": "연령별 인구 구조",
        "unit": "명",
        "source": SRC_TAIL % "명",
        "notes": [NOTE_BASE,
                  "15~64세 생산연령인구는 2025년 3599만 명에서 2075년 1733만 "
                  "명으로 절반 아래로 줄어듭니다.",
                  "65세 이상은 2025년 1053만 명에서 2075년 1710만 명으로 늘어, "
                  "2075년에는 생산연령인구와 거의 같아집니다.",
                  NOTE_REVISION],
    }
    out["c1961"] = {
        "_labels": Y, "_plain": True,
        "_series": [("0~14세.", lambda y: round(sum(one[y][:15]) / sum(one[y]), 6)),
                    ("15~64세.", lambda y: round(sum(one[y][15:65]) / sum(one[y]), 6)),
                    ("65세 이상.", lambda y: round(sum(one[y][65:]) / sum(one[y]), 6))],
        "title": "연령대별 구성 비율",
        "unit": "비율",
        "source": SRC_TAIL % "비율",
        "notes": [NOTE_BASE,
                  "2025년에 65세 이상이 20.3%로 전체의 5분의 1을 넘었습니다. "
                  "2075년에는 46.3%가 됩니다.",
                  "1세별 추계인구로 직접 나눈 비율입니다. 세 계열을 더하면 "
                  "1이 됩니다.",
                  NOTE_REVISION],
    }

    # ── 연령대별(열 살 단위) ───────────────────────────────────────────
    out["c1523"] = {
        "_labels": Y, "_plain": True,
        "_series": [(b, (lambda i: (lambda y: round(bands10(one[y])[i] / 1e4, 4)))(i))
                    for i, b in enumerate(BANDS)],
        "title": "연령대별 인구",
        "unit": "만 명",
        "source": SRC_TAIL % "만 명",
        "notes": [NOTE_BASE,
                  "1세별 추계인구를 열 살 단위로 더한 값입니다. 더한 값이 표의 "
                  "총인구와 맞는 것을 1960년부터 2075년까지 모든 해에서 "
                  "확인했습니다.",
                  "마지막 계열은 80세 이상입니다. 1999년까지는 원자료가 80세 "
                  "이상을 한 칸으로만 주기 때문에 그 위를 나누지 않았습니다.",
                  NOTE_REVISION],
    }
    out["c0093"] = {
        "_labels": Y, "_plain": True,
        "_series": [(b, (lambda i: (lambda y: round(bands10(one[y])[i]
                                                    / sum(one[y]) * 100, 2)))(i))
                    for i, b in enumerate(BANDS93)],
        "title": "연령대별 인구구조",
        "unit": "%",
        "source": SRC_TAIL % "%",
        "notes": [NOTE_BASE,
                  "1세별 추계인구를 열 살 단위로 더해 전체 인구로 나눈 "
                  "구성비입니다. 아홉 계열을 더하면 100%가 됩니다.",
                  "마지막 계열은 80세 이상입니다. 1960년 0.24%에서 2075년 "
                  "22.69%로, 아흔 배 넘게 커집니다.",
                  NOTE_REVISION],
    }
    out["c1508"] = {
        "_labels": Y, "_plain": True,
        "_series": [(("80세이상" if i == 80 else f"{i}세"),
                     (lambda i: (lambda y: round(one[y][i] / 1e4)))(i))
                    for i in range(81)],
        "title": "연령대별 인구",
        "unit": "만 명",
        "source": SRC_TAIL % "만 명",
        "notes": [NOTE_BASE,
                  "한 살 단위로 그린 차트입니다. 마지막 계열만 80세 이상을 "
                  "묶었습니다.",
                  "만 명 단위로 반올림한 값이어서 한 해 차이는 크게 보지 않는 "
                  "편이 낫습니다.",
                  NOTE_REVISION],
    }
    out["c0587"] = {
        "_labels": years_str(1970, END_Y), "_plain": True,
        "_series": [("20대.", lambda y: round(sum(one[y][20:30]) / 1e4, 4)),
                    ("70대.", lambda y: round(sum(one[y][70:80]) / 1e4, 4))],
        "title": "20대와 70대 인구 비교",
        "unit": "만 명",
        "source": SRC_TAIL % "만 명",
        "notes": [NOTE_BASE,
                  "70대가 20대보다 많아지는 것은 2029년입니다. 그 뒤로는 차이가 "
                  "계속 벌어져 2075년에는 609만 명 대 280만 명이 됩니다.",
                  "80세 이상은 들어 있지 않습니다. 70대만 따로 센 값입니다.",
                  NOTE_REVISION],
    }

    # ── 부양비 ─────────────────────────────────────────────────────────
    out["c0112"] = {
        "_labels": Y, "_plain": True,
        "_series": [("노년 부양비.", lambda y: mid["42"][y])],
        "title": "노년 부양비",
        "unit": "%",
        "source": SRC_TAIL % "%",
        "notes": [NOTE_BASE,
                  "생산연령인구(15~64세) 100명이 떠받치는 65세 이상 인구입니다. "
                  "2025년 29.3명에서 2075년 98.7명이 됩니다.",
                  "부양비는 나이로만 가른 지표입니다. 실제로 일하는 사람과 "
                  "일하지 않는 사람의 비율은 아닙니다.",
                  NOTE_REVISION],
    }
    # c0110 노년 부양비율은 c0112 와 겹쳐서 2026년 10월에 사이트에서 내렸다
    # (overrides 의 drop). 그래서 여기서는 손대지 않는다.

    # ── 출생아와 사망자 ────────────────────────────────────────────────
    def bir(y):
        return round(vit["1"]["20"][y] / 10, 2)

    def dea(y):
        return round(vit["1"]["30"][y] / 10, 2)

    out["c0100"] = {
        "_labels": years_str(1925, END_Y), "_keep_obs": True,
        "_series": [("출생아 수.", "join", bir), ("사망자 수.", "join", dea)],
        "title": "한국 출생아 수와 사망자 수",
        "unit": "만 명",
        "source": ("국가데이터처 인구동향조사와 장래인구추계(2025~2075년, "
                   "2026년 12월 공표). 단위: 만 명."),
        "notes": [NOTE_BASE,
                  "사망자가 출생아보다 많아진 것은 2020년입니다. 그 뒤로는 "
                  "인구가 자연 감소합니다.",
                  "2025년 이후 출생아 수는 새 추계에서 꽤 올라갔습니다. 옛 "
                  "추계는 2025년 21.7만 명으로 봤는데 이번에는 28.0만 명입니다.",
                  NOTE_REVISION],
    }
    out["c0101"] = {
        "_labels": years_str(1925, END_Y), "_keep_obs": True,
        "_series": [("사망자 수.", "obs_keep", None),
                    ("장래추계 중위 시나리오.", "prj", dea)],
        "title": "한국 사망자 수",
        "unit": "만 명",
        "source": ("국가데이터처 인구동향조사와 장래인구추계(2025~2075년, "
                   "2026년 12월 공표). 단위: 만 명."),
        "notes": [NOTE_BASE,
                  "사망자 수는 2059년 75.4만 명으로 가장 많아지고 그 뒤로는 "
                  "인구 자체가 줄어 완만하게 내려옵니다.",
                  NOTE_REVISION],
    }
    out["c2231"] = {
        "_labels": years_str(1925, END_Y), "_keep_obs": True,
        "_series": [("출생아 수.", "obs_keep", None),
                    ("장래추계 중위 시나리오.", "prj", bir),
                    ("장래추계 고위 시나리오.", "prj",
                     lambda y: round(vit["2"]["20"][y] / 10, 2)),
                    ("장래추계 저위 시나리오.", "prj",
                     lambda y: round(vit["3"]["20"][y] / 10, 2))],
        "title": "한국 출생아 수",
        "unit": "만 명",
        "source": ("국가데이터처 인구동향조사와 장래인구추계(2025~2075년, "
                   "2026년 12월 공표). 단위: 만 명."),
        "notes": [NOTE_BASE, NOTE_VARIANT,
                  "출산율 반등을 반영해 추계가 올라갔습니다. 다만 고위와 저위의 "
                  "폭이 꽤 넓어서, 중위 하나만 보고 단정하기는 어렵습니다.",
                  NOTE_REVISION],
    }
    out["c0102"] = {
        "_labels": years_str(1970, END_Y), "_keep_obs": True,
        "_series": [("사망자 수.", "obs_keep", None),
                    ("출생아 수.", "obs_keep", None),
                    ("사망자 추계.", "prj", lambda y: round(vit["1"]["30"][y] * 1000)),
                    ("출생아 추계.", "prj", lambda y: round(vit["1"]["20"][y] * 1000))],
        "title": "한국 사망자 수와 출생아 수 추계",
        "unit": "명",
        "source": ("국가데이터처 인구동향조사와 장래인구추계(2025~2075년, "
                   "2026년 12월 공표). 단위: 명."),
        "notes": [NOTE_BASE,
                  "실적과 추계를 따로 그렸습니다. 2024년까지가 실적입니다. "
                  "실적값은 같은 내용을 만 명으로 그린 차트에서 가져와 명 단위로 "
                  "바꾼 것입니다.",
                  "같은 내용을 만 명 단위로 그린 차트가 따로 있습니다.",
                  NOTE_REVISION],
    }
    return out


NEW_CHARTS = ["총부양비", "인구 정점"]


def build_new(c):
    """새로 만드는 두 장."""
    ind = c["indicator"]
    mid = ind["1"]
    Y = years_str(1960, END_Y)
    dep = {
        "title": "생산연령인구 100명이 떠받치는 인구",
        "category": "인구 구조",
        "vizType": "line",
        "labels": Y,
        "series": [[mid["40"][y] for y in Y],
                   [mid["41"][y] for y in Y],
                   [mid["42"][y] for y in Y]],
        "seriesNames": ["총부양비.", "유소년 부양비.", "노년 부양비."],
        "unit": "명",
        "source": SRC_TAIL % "명",
        "notes": [NOTE_BASE,
                  "생산연령인구(15~64세) 100명이 떠받치는 0~14세와 65세 이상 "
                  "인구입니다. 2025년 44.0명에서 2061년 100.9명으로 넘어서고 "
                  "2075년에는 113.0명이 됩니다. 떠받치는 쪽이 떠받쳐지는 쪽보다 "
                  "적어지는 것입니다.",
                  "1960년에는 82.6명이었습니다. 그때는 유소년이 많아서 높았고 "
                  "앞으로는 노인이 많아서 높아집니다. 숫자는 비슷해도 성격이 "
                  "다릅니다.",
                  "나이로만 가른 지표입니다. 실제로 일하는 사람의 비율은 "
                  "아닙니다. 65세 이상 고용률이 한국은 다른 나라보다 높습니다.",
                  NOTE_REVISION],
    }
    YP = years_str(2022, END_Y)
    peak = {
        "title": "장래인구추계가 바뀌며 인구 정점도 밀렸다",
        "category": "인구 구조",
        "vizType": "line",
        "labels": YP,
        "series": [[OLD_MID.get(y) for y in YP],
                   [round(mid["10"][y] / 1e4, 1) for y in YP]],
        "seriesNames": ["2022년 기준 옛 추계.", "2025년 기준 새 추계."],
        "unit": "만 명",
        "source": ("국가데이터처 장래인구추계 2022년 기준(2023년 12월 공표)과 "
                   "2025년 기준(2026년 12월 공표), 중위 추계. 단위: 만 명."),
        "notes": ["두 추계의 중위 시나리오를 겹쳐 그렸습니다. 같은 나라의 같은 "
                  "인구를 세 해 차이로 내다본 결과입니다.",
                  "옛 추계는 2022년이 기준 연도여서 2022년부터가 추계입니다. "
                  "새 추계 계열의 2022~2024년은 확정된 실적입니다. 그래서 두 선이 "
                  "출발점부터 갈립니다.",
                  "옛 추계는 인구가 2020년에 정점을 지나 계속 줄어든다고 봤습니다. "
                  "새 추계는 2030년 5194만 명까지 늘었다가 줄어든다고 봅니다. "
                  "정점이 열 해 밀렸습니다.",
                  "달라진 가장 큰 이유는 국제순이동입니다. 외국인 유입이 추계보다 "
                  "훨씬 많았습니다. 출산율도 2024년부터 반등했습니다.",
                  "끝 연도가 2075년으로 세 해 늘어난 것도 함께 반영했습니다. "
                  "2072년을 보면 옛 추계 3622만 명, 새 추계 3824만 명입니다.",
                  "추계는 예측이 아니라 가정에 따른 계산입니다. 가정이 바뀌면 "
                  "이만큼 달라집니다. 먼 미래의 숫자를 확정된 사실처럼 쓰지 "
                  "않는 편이 좋습니다."],
    }
    return dep, peak


def apply_one(cid, spec, cur):
    """사양 하나를 overrides 에 넣을 모양으로."""
    labels = spec["_labels"]
    old_obs = pick(cur, 0, None)          # 기존 실적 계열(첫 계열)
    names, series = [], []
    for i, item in enumerate(spec["_series"]):
        if spec.get("_plain"):
            nm, fn = item
            mode = "plain"
        elif len(item) == 3:
            nm, mode, fn = item
        else:
            nm, fn = item
            mode = "plain"
        col = []
        for y in labels:
            v = None
            yi = int(y)
            if mode == "plain":
                try:
                    v = fn(y)
                except (KeyError, TypeError):
                    v = None
            elif mode == "obs":
                if yi <= LAST_OBS:
                    try:
                        v = fn(y)
                    except (KeyError, TypeError):
                        v = None
                    if v is None:
                        v = old_obs.get(y)
            elif mode == "obs_keep":
                if yi <= LAST_OBS:
                    v = pick(cur, i, None).get(y)
            elif mode == "prj":
                if yi >= LAST_OBS:
                    try:
                        v = fn(y)
                    except (KeyError, TypeError):
                        v = None
                    if v is None and yi == LAST_OBS:
                        # 변동요인 표는 2025년부터다. 연결점은 실적값을 쓴다.
                        v = pick(cur, 0, None).get(y)
            elif mode == "join":
                if yi <= LAST_OBS:
                    v = pick(cur, i, None).get(y)
                else:
                    try:
                        v = fn(y)
                    except (KeyError, TypeError):
                        v = None
            col.append(v)
        names.append(nm)
        series.append(col)
    o = {"id": cid, "title": spec["title"], "labels": labels,
         "series": series, "seriesNames": names, "unit": spec["unit"],
         "source": spec["source"], "notes": spec["notes"],
         "sourceUrl": URL2,
         "updated": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")}
    return o


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if args.fetch:
        if not key:
            raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
        fetch(key)
        return 0
    if not os.path.exists(CACHE):
        raise SystemExit("먼저 --fetch 로 원자료를 받으세요.")
    c = json.load(open(CACHE, encoding="utf-8"))
    ind, one, mid = c["indicator"], c["one"], c["indicator"]["1"]
    ys = sorted(mid["10"])
    print(f"장래인구추계 {c['base']}~{c['end']} (받은 때 {c['fetched']})")
    print(f"  총인구 {ys[0]}~{ys[-1]} ({len(ys)}개), 1세별 {len(one)}개 연도")

    # 검산 1. 1세별 합이 총인구와 맞아야 한다.
    bad = [y for y in ys
           if not one.get(y) or any(v is None for v in one[y])
           or abs(sum(one[y]) - mid["10"][y]) > 1]
    if bad:
        raise SystemExit(f"1세별 합이 총인구와 어긋납니다: {bad[:6]}")
    print("  1세별 합 vs 총인구 — 116개 해 모두 일치")

    # 검산 2. 세 연령군의 합과 부양비 재계산.
    for y in ys:
        if abs(mid["21"][y] + mid["22"][y] + mid["23"][y] - mid["10"][y]) > 1:
            raise SystemExit(f"연령군 합이 총인구와 어긋납니다: {y}")
        d = (mid["21"][y] + mid["23"][y]) / mid["22"][y] * 100
        if abs(d - mid["40"][y]) > 0.15:
            raise SystemExit(f"총부양비 재계산이 어긋납니다: {y} {d:.2f} vs {mid['40'][y]}")
    print("  연령군 합과 부양비 재계산 — 일치")

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = {i["id"]: i for i in
            json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))["items"]
            if i.get("id")}

    # 검산 3. 실적 구간의 총인구가 기존 차트와 맞는지.
    cur98 = {**full.get("c0098", {}), **(ov.get("c0098") or {})}
    bad, n, diff = check_observed(c, cur98)
    if bad:
        raise SystemExit(f"실적 구간이 기존 차트와 어긋납니다: {bad[:8]}")
    print(f"  c0098 실적 구간 대조 — 일치 ({n}개 해, 허용 0.1% 안)")
    if diff:
        print(f"    과거 실적 보정 {len(diff)}곳: "
              + ", ".join(f"{y} {o}->{nv}" for y, o, nv in diff[:6]))

    specs = build_all(c)
    built = {}
    for cid, spec in specs.items():
        cur = {**full.get(cid, {}), **(ov.get(cid) or {})}
        if not cur:
            raise SystemExit(f"{cid} 를 찾을 수 없습니다.")
        built[cid] = apply_one(cid, spec, cur)

    # c0102 의 실적 계열은 2021년에서 끊겨 있었다(그 뒤가 옛 추계였다).
    # 같은 내용을 만 명으로 그린 c0100 의 실적값을 명으로 바꿔 채운다.
    o102, o100 = built["c0102"], built["c0100"]
    l100 = {y: i for i, y in enumerate(o100["labels"])}
    for dst, src in ((0, 1), (1, 0)):      # 사망자<-사망자, 출생아<-출생아
        for i, y in enumerate(o102["labels"]):
            if int(y) > LAST_OBS:
                continue
            v = o100["series"][src][l100[y]] if y in l100 else None
            if v is not None:
                o102["series"][dst][i] = round(v * 1e4)
    # 추계 계열의 연결점도 2024년 실적으로 맞춘다.
    for dst, src in ((2, 1), (3, 0)):
        i = o102["labels"].index(str(LAST_OBS))
        v = o100["series"][src][l100[str(LAST_OBS)]]
        if v is not None:
            o102["series"][dst][i] = round(v * 1e4)

    dep, peak = build_new(c)

    print()
    for cid in sorted(built):
        o = built[cid]
        ends = [s[-1] for s in o["series"]]
        print(f"  {cid} {o['title'][:26]:28} {o['labels'][0]}~{o['labels'][-1]} "
              f"계열 {len(o['series'])} 끝값 {ends[:4]}")
    print(f"  신규 2장: {dep['title']} / {peak['title']}")

    if not args.apply:
        print("\n  (--apply 를 붙이면 overrides.json 과 manual.json 에 씁니다)")
        return 0

    for cid, o in built.items():
        ov[cid] = {**(ov.get(cid) or {}), **o}
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"-> data/overrides.json ({len(built)}장)")

    mnp = os.path.join(DATA, "manual.json")
    mn = json.load(open(mnp, encoding="utf-8"))
    items = mn["items"]
    bykey = {it.get("title"): it for it in items}
    nxt = max([int(str(it["slide"]).split("-")[-1]) for it in items
               if str(it.get("slide", "")).startswith("m-")] or [0])
    for new in (dep, peak):
        exist = bykey.get(new["title"])
        if exist:
            exist.update(new)
            print(f"   manual 갱신: {exist['slide']} {new['title']}")
        else:
            nxt += 1
            new["slide"] = "m-%04d" % nxt
            items.append(new)
            print(f"   manual 추가: {new['slide']} {new['title']}")
    with open(mnp, "w", encoding="utf-8") as fh:
        json.dump(mn, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print("-> data/manual.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

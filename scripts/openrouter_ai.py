#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OpenRouter State of AI 2026 에서 네 장.

  python3 scripts/openrouter_ai.py            # 미리보기
  python3 scripts/openrouter_ai.py --apply
  python3 scripts/openrouter_ai.py --fetch    # 원자료를 다시 받는다

  에이전트가 쓰는 비중
  1M 토큰당 가격
  토큰 가격이 내린 이유
  오픈웨이트 모델의 점유율

자료.
  OpenRouter 가 연례 보고서와 함께 공개하는 차트 원자료다. 본문에
  적힌 수치가 아니라 그래프를 그리는 데 쓰인 계열을 그대로 받는다.
  전체 파일이 1.9MB 라 네 장에 쓰는 계열만 추려
  data/openrouter_2026.json 에 둔다. --fetch 로 다시 만든다.

무엇을 집계한 수치인가.
  OpenRouter 를 거쳐 간 요청만이다. 이 회사는 여러 모델을 한 창구로
  중개하는 곳이라 시장 전체가 아니다. 모델 제공사의 API 를 직접
  쓰는 대형 고객은 여기 잡히지 않는다. 비중과 가격의 방향을 읽는
  자료이지 시장 규모를 재는 자료가 아니다.

에이전트 구분.
  사람이 썼는지 에이전트가 썼는지를 API 키의 행동으로 가른다.
  도구를 부르는 비율, 요청 사이 간격, 대화 턴 수 같은 일곱 가지
  신호로 0에서 1 사이 점수를 매겨 0.5 이상을 에이전트로 본다.
  실제로 누가 썼는지 확인한 것이 아니다.
"""
import argparse
import datetime
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

SRC = os.path.join(DATA, "openrouter_2026.json")
RAW = "https://openrouter.ai/state-of-ai-2026.json"
PAGE = "https://openrouter.ai/state-of-ai/2026"
CAT = "기술"
UP, DN = "#2a5ca8", "#c0322f"

S_AG = "manual-or-agentic-share"
S_PRICE = "manual-or-token-price"
S_WHY = "manual-or-price-drivers"
S_OPEN = "manual-or-openweight"

AG_KO = {"Tokens": "토큰", "Spend": "지출", "API keys": "API 키",
         "Generations": "요청 생성"}
PR_KO = {"Blended price": "전체", "Open-weight": "오픈웨이트",
         "Closed-weight": "클로즈드"}
STEP_KO = {"Caching": "캐시 활용",
           "Shift to open-weight": "오픈웨이트로 이동",
           "Input-heavy mix": "입력 중심 사용",
           "Newer models": "새 모델로 교체",
           "List price cuts": "표시 가격 인하",
           "Billed vs list price": "청구와 표시 가격 차이"}


def fetch():
    """원자료를 받아 네 장에 쓰는 계열만 추린다."""
    r = subprocess.run(["curl", "-sSL", "--max-time", "120", RAW],
                       capture_output=True, timeout=150)
    d = json.loads(r.stdout.decode("utf-8"))

    def g(cid):
        return next(x for x in d["chart_data"] if x.get("id") == cid)

    out = {"note": "OpenRouter State of AI 2026 의 차트 원자료에서 네 "
                   "장에 쓰는 계열만 추렸다.",
           "source": d.get("source"), "data_through": d.get("data_through"),
           "page": d["urls"]["page"], "json": d["urls"]["json"],
           "agentic": {s["name"]: s["pts"] for s in g("I.2")["series"]},
           "price": {}, "price_steps": {}, "openweight": {}}
    for v in g("III.1")["views"]:
        for s in v["series"]:
            out["price"][s["name"]] = s["pts"]
    c = g("III.2")
    out["price_steps"] = {"start": c["start"], "end": c["end"],
                          "steps": c["steps"], "sub": c.get("sub", "")[:400]}
    for v in g("II.1")["views"]:
        for s in v["series"]:
            if s["name"] == "Open-weight":
                out["openweight"][v["label"]] = s["pts"]
    with open(SRC, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False)
        fh.write("\n")
    print(f"  -> {SRC}")
    return out


def ym(t):
    """2026-11 -> 2026-11, 2026-11-23 -> 26.11.23"""
    return t if len(t) == 7 else f"{t[2:4]}.{t[5:7]}.{t[8:]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--fetch", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    if a.fetch or not os.path.exists(SRC):
        d = fetch()
    else:
        d = json.load(open(SRC, encoding="utf-8"))
    base = (f"OpenRouter 'State of AI 2026' 차트 원자료. OpenRouter 를 "
            f"거쳐 간 요청 기준, {d.get('data_through')}까지.")
    limit = ("OpenRouter 를 거쳐 간 요청만 센 수치입니다. 여러 모델을 "
             "한 창구로 중개하는 곳이라 시장 전체가 아니고, 모델 "
             "제공사의 API 를 직접 쓰는 대형 고객은 빠집니다.")

    # ---- 검산 1. 네 묶음이 다 있는가 -----------------------------
    need = {"agentic": 4, "price": 3, "openweight": 2}
    for k, n in need.items():
        if len(d.get(k) or {}) != n:
            print(f"  검산 실패: {k} 계열이 {len(d.get(k) or {})}개다 "
                  f"({n}개여야 한다)")
            return 1
    if not (d.get("price_steps") or {}).get("steps"):
        print("  검산 실패: 가격 요인 분해가 비었다")
        return 1
    print("    검산 통과: 네 묶음이 모두 있다")

    # ---- 1. 에이전트 비중 ----------------------------------------
    ks = [t for t, _ in d["agentic"]["Tokens"]]
    for nm, pts in d["agentic"].items():
        if [t for t, _ in pts] != ks:
            print(f"  검산 실패: {nm} 의 달이 다르다")
            return 1
    ag = {AG_KO[k]: [round(v * 100, 1) for _, v in p]
          for k, p in d["agentic"].items()}
    order = ["토큰", "지출", "API 키", "요청 생성"]
    it_ag = {
        "slide": S_AG, "category": CAT,
        "title": "에이전트가 쓰는 비중",
        "labels": ks, "series": [ag[k] for k in order],
        "seriesNames": order,
        "seriesColors": ["#c0322f", "#e0a765", "#5b8bc9", "#2a5ca8"],
        "unit": "%", "vizType": "line",
        "source": base + " 에이전트 키가 차지하는 몫. 단위: %.",
        "sourceUrl": PAGE,
        "notes": [
            f"{ks[-1]}에 토큰의 {ag['토큰'][-1]:.1f}%를 에이전트가 "
            f"썼습니다. {ks[0]}에는 {ag['토큰'][0]:.1f}%였습니다.",
            f"같은 달 지출 비중은 {ag['지출'][-1]:.1f}%이고 요청 생성 "
            f"비중은 {ag['요청 생성'][-1]:.1f}%입니다. 요청 수는 적은데 "
            f"토큰은 많이 쓴다는 뜻입니다.",
            "사람이 썼는지 에이전트가 썼는지는 API 키의 행동으로 "
            "갈랐습니다. 도구를 부르는 비율과 요청 사이 간격, 대화 턴 "
            "수 같은 일곱 가지 신호로 점수를 매긴 것이고 실제로 누가 "
            "썼는지 확인한 것이 아닙니다.",
            limit,
        ],
        "updated": ymd,
    }

    # ---- 2. 1M 토큰당 가격 ---------------------------------------
    pk = [t for t, _ in d["price"]["Blended price"]]
    pr = {PR_KO[k]: [round(v, 4) for _, v in p] for k, p in d["price"].items()}
    po = ["전체", "오픈웨이트", "클로즈드"]
    it_pr = {
        "slide": S_PRICE, "category": CAT,
        "title": "1M 토큰당 가격",
        "labels": [ym(t) for t in pk], "series": [pr[k] for k in po],
        "seriesNames": po,
        "seriesColors": ["#2a5ca8", "#1f7a4d", "#c0322f"],
        "unit": "달러", "vizType": "line",
        "source": base + " 주간 지출을 유료 토큰으로 나눈 값. "
                         "단위: 달러.",
        "sourceUrl": PAGE,
        "notes": [
            f"{ym(pk[0])} 주 {pr['전체'][0]:.2f}달러에서 {ym(pk[-1])} 주 "
            f"{pr['전체'][-1]:.2f}달러로 "
            f"{(1 - pr['전체'][-1] / pr['전체'][0]) * 100:.0f}% "
            f"내렸습니다.",
            f"같은 기간 오픈웨이트는 {pr['오픈웨이트'][0]:.2f}달러에서 "
            f"{pr['오픈웨이트'][-1]:.3f}달러로, 클로즈드는 "
            f"{pr['클로즈드'][0]:.2f}달러에서 {pr['클로즈드'][-1]:.2f}"
            f"달러로 내렸습니다.",
            "표시 가격이 아니라 실제로 치른 값입니다. 주간 지출을 그 "
            "주의 유료 토큰으로 나눴습니다. 무료 모델과 자체 키 사용은 "
            "빠집니다.",
            "값이 내려간 이유를 나눠 본 차트가 따로 있습니다.",
            limit,
        ],
        "updated": ymd,
    }

    # ---- 3. 가격이 내린 이유 -------------------------------------
    st = d["price_steps"]
    names = [STEP_KO.get(n, n) for n, _, _ in st["steps"]]
    vals = [round(v * 100, 1) for _, v, _ in st["steps"]]
    why = [w for _, _, w in st["steps"]]
    it_why = {
        "slide": S_WHY, "category": CAT,
        "title": "토큰 가격이 내린 이유",
        "labels": names, "series": [vals],
        "seriesNames": ["가격에 미친 몫"],
        "signColors": {"plus": UP, "minus": DN},
        "unit": "%", "vizType": "column",
        "source": (base + f" 1M 토큰당 가격이 {st['start'][0]} "
                          f"{st['start'][1]:.2f}달러에서 {st['end'][0]} "
                          f"{st['end'][1]:.2f}달러로 내린 몫을 요인별로 "
                          f"나눈 값. 단위: %."),
        "sourceUrl": PAGE,
        "notes": [
            f"가격이 {st['start'][0]}에서 {st['end'][0]} 사이에 "
            f"{st['start'][1]:.2f}달러에서 {st['end'][1]:.2f}달러로 "
            f"내렸습니다. 그 낙폭을 요인별로 쪼갠 것입니다.",
            f"가장 큰 몫은 {names[0]}로 {abs(vals[0]):.1f}%입니다. "
            f"{why[0]}.",
            f"{names[1]}가 {abs(vals[1]):.1f}%로 다음입니다. {why[1]}.",
            "막대가 아래로 뻗으면 가격을 끌어내린 요인이고 위로 뻗으면 "
            "끌어올린 요인입니다.",
            "같은 모델을 같은 제공사에서 쓸 때의 표시 가격 인하는 "
            "오히려 가격을 밀어올렸습니다. 값이 내린 것은 대부분 쓰는 "
            "방식이 바뀐 결과입니다.",
            "Shapley 분해입니다. 요인을 적용하는 순서를 모두 평균 내 "
            "각 요인의 몫을 매깁니다.",
            limit,
        ],
        "updated": ymd,
    }

    # ---- 4. 오픈웨이트 점유율 ------------------------------------
    ok = [t for t, _ in d["openweight"]["Tokens"]]
    ow = {("토큰" if k == "Tokens" else "지출"):
          [round(v * 100, 1) for _, v in p]
          for k, p in d["openweight"].items()}
    oo = ["토큰", "지출"]
    gap = ow["토큰"][-1] - ow["지출"][-1]
    it_ow = {
        "slide": S_OPEN, "category": CAT,
        "title": "오픈웨이트 모델의 점유율",
        "labels": [ym(t) for t in ok], "series": [ow[k] for k in oo],
        "seriesNames": oo,
        "seriesColors": ["#2a5ca8", "#c0322f"],
        "unit": "%", "vizType": "line",
        "source": base + " 가중치를 공개한 모델이 차지하는 몫. 단위: %.",
        "sourceUrl": PAGE,
        "notes": [
            f"{ym(ok[-1])} 주 오픈웨이트 모델이 토큰의 "
            f"{ow['토큰'][-1]:.1f}%를 가져갔지만 지출은 "
            f"{ow['지출'][-1]:.1f}%에 그칩니다. 차이가 {gap:.1f}%포인트"
            f"입니다.",
            f"{ym(ok[0])} 주에는 토큰 {ow['토큰'][0]:.1f}%, 지출 "
            f"{ow['지출'][0]:.1f}%였습니다.",
            "토큰은 많이 쓰이는데 돈은 적게 든다는 뜻입니다. 값이 싼 "
            "모델로 많이 돌린다는 이야기입니다.",
            "가중치를 공개한 모델입니다. 누구나 받아서 돌릴 수 있는 "
            "모델이고, 그래도 여기 잡히는 건 OpenRouter 를 거친 "
            "요청뿐입니다.",
            limit,
        ],
        "updated": ymd,
    }

    items = [it_ag, it_pr, it_why, it_ow]
    for it in items:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점")
        for nm, s in zip(it["seriesNames"], it["series"]):
            print(f"    {nm:10} {s[0]} -> {s[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    for it in items:
        prev = idx.get(it["slide"])
        if prev:
            keep = {k: prev[k] for k in ("id",) if k in prev}
            prev.clear(); prev.update(it); prev.update(keep)
        else:
            doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1); fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""정부 연구개발 예산과 총지출에서 차지하는 몫(c23xx).

  KOSIS_API_KEY=... python3 scripts/govt_rnd.py            # 미리보기
  KOSIS_API_KEY=... python3 scripts/govt_rnd.py --apply

과학기술정보통신부 '국가연구개발사업의 총괄 투자 추이'(KOSIS 표 DT_127003_001)
한 표에서 정부 R&D 예산과 정부 총지출을 같이 받는다. 두 숫자를 다른 표에서
가져오면 회계 범위와 발표 시점이 어긋나 비중이 틀린다.

정부 R&D 예산은 '일반+특별+기금' 을 쓴다. 기금 사업이 R&D 의 큰 몫이라
일반회계만 보면 실제 규모를 놓친다.

KOSIS 표가 늦는다.
  이 표는 확정 결산이 난 해까지만 올라온다. 그 뒤 해는 과학기술정보통신부가
  예산 발표 때 내놓는 총액을 아래 PUB 에 손으로 적는다. 해마다 고쳐야 한다.

  뒤 해의 총지출은 이 표에 없으므로 c0300(정부 총지출)에서 가져온다. 서로
  다른 자료를 섞는 셈이라, 겹치는 해에서 두 값이 같은지를 검산 2가 본다.
  2015~2024년 전 구간이 소수점 한 자리까지 같아서 이어 붙여도 된다고 봤다.
"""
import argparse, datetime, json, os, sys, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

SLIDE = "manual-govt-rnd"
ORG, TBL = "127", "DT_127003_001"
URL = "https://kosis.kr/statHtml/statHtml.do?orgId=127&tblId=DT_127003_001"
RND, TOTAL = "일반+특별+기금", "총지출규모"
SRC_CID = "c0300"            # 뒤 해의 총지출을 가져올 차트

# KOSIS 표에 아직 없는 해. {연도: (조 원, 근거)}
#   해마다 손으로 고친다. 근거가 바뀌면 괄호 안도 함께 고친다.
PUB = {
    "2025": (29.6, "과학기술정보통신부 발표"),
    "2026": (35.5, "국회 확정, 정부안 35.3조에서 2천억 증액"),
    "2027": (39.5, "2027년도 예산안"),
}
PLAN = "2027"                # PUB 가운데 아직 심의 중인 해


def pull(key):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": TBL, "itmId": "ALL", "objL1": "ALL",
         "prdSe": "Y", "startPrdDe": "1990",
         "endPrdDe": str(datetime.datetime.now(KST).year)}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + "&".join(f"{a}={urllib.parse.quote(str(b), safe='+')}" for a, b in q.items()))
    d = json.loads(urllib.request.urlopen(u, timeout=90).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit("KOSIS: " + str(d)[:120])
    out = {}
    for r in d:
        out.setdefault(r["C1_NM"], {})[r["PRD_DE"]] = float(r["DT"])
    return out


def upsert(item):
    p = os.path.join(DATA, "manual.json")
    doc = json.load(open(p, encoding="utf-8"))
    cur = next((i for i in doc["items"] if i.get("slide") == SLIDE), None)
    if cur and cur.get("id"):
        item["id"] = cur["id"]
    else:
        ids = json.load(open(os.path.join(DATA, "ids.json"), encoding="utf-8"))
        key = "S\x1f%s\x1f%s" % (SLIDE, item["title"])
        if ids.get(key):
            item["id"] = ids[key]
    if cur:
        doc["items"][doc["items"].index(cur)] = item
    else:
        doc["items"].append(item)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")

    raw = pull(key)
    rnd, tot = raw.get(RND) or {}, raw.get(TOTAL) or {}
    # R&D 예산은 2011년부터, 총지출은 그보다 짧다. 막대는 끝까지 그리고
    # 몫은 총지출이 있는 해에만 둔다. 모자란 해를 다른 표에서 메우면
    # 회계 범위가 섞인다.
    ky = sorted(rnd)
    if len(set(rnd) & set(tot)) < 5:
        raise SystemExit("총지출과 겹치는 해가 너무 적습니다 — 쓰지 않습니다.")
    klast = ky[-1]

    # ---- c0300 에서 총지출을 가져온다 -----------------------------
    sys.path.insert(0, HERE)
    import generate_site as g
    its = g.load_items(DATA)
    g.assign_ids(its, os.path.join(DATA, "ids.json"))
    src = {i["id"]: i for i in its if i.get("id")}.get(SRC_CID)
    if not src:
        raise SystemExit(f"{SRC_CID} 을 찾지 못했습니다.")
    ext = {}
    for l, v in zip(src["labels"], src["series"][0]):
        if v is None:
            continue
        ext[str(l)[:4]] = v * 10000          # 조 원 -> 억 원

    # ---- 검산 1. PUB 이 KOSIS 구간을 침범하지 않는가 --------------
    bad = [y for y in PUB if y <= klast]
    if bad:
        raise SystemExit(f"검산 실패: PUB 에 KOSIS 가 이미 가진 해가 섞였다 "
                         f"{bad} (KOSIS 마지막 {klast}). PUB 를 지워라.")

    # ---- 검산 2. 두 자료의 총지출이 겹치는 해에서 같은가 ----------
    both = sorted(set(tot) & set(ext))
    gaps = [(y, round(tot[y] / 10000, 1), round(ext[y] / 10000, 1))
            for y in both if abs(tot[y] - ext[y]) > 600]
    if len(both) < 8 or gaps:
        raise SystemExit(f"검산 실패: KOSIS 총지출과 {SRC_CID} 가 다르다. "
                         f"겹치는 {len(both)}해 중 어긋남 {len(gaps)}개 "
                         f"{gaps[:5]}. 섞어 쓸 수 없다.")
    print(f"    검산 통과: KOSIS 총지출이 {SRC_CID} 와 {len(both)}해 일치")

    # ---- 검산 3. PUB 연도의 총지출이 c0300 에 있는가 --------------
    miss = [y for y in PUB if y not in ext]
    if miss:
        raise SystemExit(f"검산 실패: {miss} 의 총지출이 {SRC_CID} 에 없다. "
                         f"{SRC_CID} 를 먼저 늘려라.")
    print(f"    검산 통과: {sorted(PUB)} 의 총지출이 {SRC_CID} 에 있다")

    for y, (v, _) in PUB.items():
        rnd[y] = v * 10000
    tot = {**tot, **{y: ext[y] for y in PUB}}

    years = sorted(rnd)
    labels = [y + "(예산안)" if y == PLAN else y for y in years]
    # 억 원 -> 조 원.
    amt = [round(rnd[y] / 10000, 1) for y in years]
    share = [round(rnd[y] / tot[y] * 100, 2) if y in tot else None for y in years]
    last, prev = years[-1], years[-2]
    chg = (rnd[last] / rnd[prev] - 1) * 100

    print(f"KOSIS {TBL} — {ky[0]} ~ {klast}, 그 뒤 {sorted(PUB)} 는 발표값")
    print(f"{'해':6s}{'R&D(조원)':>12s}{'총지출(조원)':>14s}{'몫(%)':>9s}")
    for y, m, s in zip(labels, amt, share):
        t = tot.get(y[:4])
        print(f"{y:12s}{m:12.1f}" + (f"{t / 10000:14.1f}{s:9.2f}"
                                     if s is not None else
                                     f"{'-':>14s}{'-':>9s}"))
    print(f"  {last}년 전년 대비 {chg:+.1f}%")

    item = {
        "slide": SLIDE,
        "title": "정부 연구개발 예산",
        "category": "조세와 재정",
        "source": ("과학기술정보통신부 국가연구개발사업의 총괄 투자 추이"
                   f"(KOSIS 표 {TBL}). 정부 R&D 예산은 일반회계와 특별회계, 기금을 "
                   f"합한 값, {ky[0]}~{klast}년. 그 뒤는 "
                   + ", ".join(f"{y}년 {PUB[y][1]}"
                               for y in sorted(PUB))
                   + f". 몫의 분모인 정부 총지출은 {klast}년까지는 같은 표, "
                   f"그 뒤는 기획재정부 본예산. 단위: 조 원, %."),
        "sourceUrl": URL,
        "vizType": "combo", "unit": "조 원",
        "seriesKinds": ["bar", "line"], "seriesAxes": [0, 1],
        "labels": labels,
        "series": [amt, share],
        "seriesNames": ["정부 R&D 예산(조 원)", "정부 총지출에서 차지하는 몫(%)"],
        "seriesColors": ["#9aa7bd", "#c0322f"],
        "notes": [
            f"{PLAN}년은 국회에 제출된 예산안입니다. 심의 과정에서 "
            f"바뀝니다.",
            f"{ky[0]}~{klast}년은 R&D 예산과 정부 총지출을 같은 표에서 "
            f"받았습니다. 그 뒤 해는 표에 아직 없어서 R&D 는 "
            f"과학기술정보통신부 발표값을, 총지출은 기획재정부 본예산을 "
            f"썼습니다. 두 자료의 총지출은 {len(both)}해가 겹치고 그 구간이 "
            f"모두 같아서 이어 붙였습니다.",
            "R&D 예산은 일반회계와 특별회계, 기금을 모두 합한 값입니다. 기금 "
            "사업이 R&D 의 큰 몫이어서 일반회계만 보면 실제 규모를 놓칩니다. "
            f"{klast}년 기준 일반회계만 보면 "
            f"{raw['일반회계'][klast] / 10000:.1f}조 원이지만 기금까지 "
            f"더하면 {rnd[klast] / 10000:.1f}조 원입니다.",
            (f"2024년에 31.1조 원에서 26.5조 원으로 14.6% 깎였습니다. "
             f"이 표가 2011년부터 담은 해 가운데 금액이 줄어든 유일한 "
             f"해입니다. 2025년 29.6조 원으로 늘렸지만 깎기 전을 넘어선 "
             f"것은 2026년 35.5조 원부터입니다."),
            (f"몫으로 보면 2023년 4.87%에서 2024년 4.04%로 내려갔다가 "
             f"2026년 4.88%로 돌아왔습니다. 금액이 늘어도 정부 총지출이 "
             f"함께 늘면 몫은 그대로입니다. 막대와 선이 반대로 가는 "
             f"구간을 눈여겨볼 만합니다."),
            "예산이지 집행액이 아닙니다. 같은 표의 집행액은 해마다 예산과 "
            "조금씩 다릅니다. 불용과 이월 때문입니다.",
            "이 표는 2011년부터입니다. 그 전 자료는 집계 방식이 달라 이어 붙이지 "
            "않았습니다. 총지출은 이 표에 2015년부터만 있어서 앞의 네 해는 몫 "
            "선이 비어 있습니다. 모자란 해를 다른 표에서 메우면 회계 범위가 "
            "섞이므로 비워 두었습니다.",
            "민간 연구개발비는 들어 있지 않습니다. 한국은 연구개발비의 4분의 3 "
            "가까이를 기업이 씁니다. 나라 전체의 연구개발 규모를 보려면 "
            "다른 차트를 봐야 합니다.",
        ],
        "updated": datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M"),
    }
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0
    upsert(item)
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

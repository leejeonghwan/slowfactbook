#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""커피음료점 신규 사업자(m-0080).

  KOSIS_API_KEY=... python3 scripts/cafe_startup.py          # 미리보기
  KOSIS_API_KEY=... python3 scripts/cafe_startup.py --apply

왜 이 차트인가.
  팩트북에는 커피음료점이 지금 몇 개인지 보여 주는 차트(c2552)가 이미
  있다. 그런데 그 수가 늘고 주는 것이 새로 생겨서인지 덜 사라져서인지는
  거기서 알 수 없다. 해마다 몇이 새로 문을 여는지를 따로 본다.

  2002~2017년 서울 카페 개폐업을 그린 공개 시각화가 널리 쓰여 왔는데,
  그 그림이 끝나는 자리에서 이 계열이 시작된다.

출처.
  국세청 100대 생활밀접업종 신규 사업자 현황Ⅰ(지역, 업종),
  KOSIS DT_133001N_9825. 업종 '커피음료점', 지역 합계와 서울.
  2017년부터다.

왜 축이 둘인가.
  전국이 서울의 대여섯 배라 한 축에 놓으면 서울 선이 바닥에 깔린다.
  둘이 같은 해에 꺾이는지를 보려는 그림이라 축을 나눴다. 높낮이를
  곧바로 견주면 안 된다는 것을 비고에 적어 둔다.

검산.
  서울이 전국보다 많은 해가 없는지, 두 계열의 해가 같은지 본다.
  전국 대비 서울 몫이 10~30% 안에 있는지도 본다. 이 범위를 벗어나면
  업종이나 지역 코드가 바뀐 것이다.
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

ORG, TBL = "133", "DT_133001N_9825"
ITM = "16133T2008_0104"
BIZ = "1085"            # 커피음료점
AREA = [("전국", "10"), ("서울", "1001")]
URL = f"https://kosis.kr/statHtml/statHtml.do?orgId={ORG}&tblId={TBL}"
# 폐업 쪽은 지역별 표가 2024년부터라 차트로 세우지 못한다. 비고에만 적는다.
TBL_CLOSE = "DT_133001_9832"


def pull(key, tbl, itm, o1, o2):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": ORG, "tblId": tbl, "prdSe": "Y",
         "startPrdDe": "2010", "endPrdDe": "2035",
         "itmId": itm + "+", "objL1": o1 + "+", "objL2": o2 + "+"}
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=120).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS {tbl}: {str(d)[:200]}")
    return {int(r["PRD_DE"]): float(r["DT"]) for r in d
            if r.get("DT") not in ("", None)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    got = {nm: pull(key, TBL, ITM, code, BIZ) for nm, code in AREA}
    nat, seo = got["전국"], got["서울"]
    yrs = sorted(set(nat) & set(seo))
    print(f"    신규 사업자: {yrs[0]}~{yrs[-1]}년 {len(yrs)}해")

    # ---- 검산 1. 해가 끊기지 않는가 -----------------------------
    if yrs != list(range(yrs[0], yrs[-1] + 1)):
        print(f"  검산 실패: 빠진 해가 있다 "
              f"{[y for y in range(yrs[0], yrs[-1] + 1) if y not in yrs]}")
        return 1
    if set(nat) != set(seo):
        print("  검산 실패: 전국과 서울의 수록 연도가 다르다")
        return 1
    print(f"    검산 통과: {yrs[0]}년부터 {yrs[-1]}년까지 두 계열 모두 "
          f"빠진 해가 없다")

    # ---- 검산 2. 서울 몫이 그럴듯한가 ---------------------------
    share = [seo[y] / nat[y] * 100 for y in yrs]
    bad = [(yrs[i], round(share[i], 1)) for i in range(len(yrs))
           if not 10 <= share[i] <= 30]
    if bad:
        print(f"  검산 실패: 전국 대비 서울 몫이 10~30% 밖이다 {bad[:4]}")
        return 1
    print(f"    검산 통과: 서울 몫이 {min(share):.1f}~{max(share):.1f}% "
          f"로 모두 10~30% 안에 있다")

    close = pull(key, TBL_CLOSE, "T001", "A86", "B01")
    cy = sorted(close)
    print(f"    (참고) 폐업 전국: {cy[0]}~{cy[-1]}년 "
          + ", ".join(f"{y}년 {close[y]:,.0f}명" for y in cy))

    n = [round(nat[y]) for y in yrs]
    s = [round(seo[y]) for y in yrs]
    hi = max(range(len(yrs)), key=lambda i: n[i])
    shi = max(range(len(yrs)), key=lambda i: s[i])

    it = {
        "slide": "m-0080", "category": "소비와 물가",
        "title": "커피음료점 신규 사업자",
        "labels": [str(y) for y in yrs], "series": [n, s],
        "seriesNames": ["전국.", "서울."],
        "seriesColors": ["#9a9a9a", "#2a5ca8"],
        "seriesKinds": ["line", "line"],
        "seriesAxes": [0, 1],
        "unit": "명", "vizType": "combo", "yMin": 0, "y1Min": 0,
        "source": (f"국세청 100대 생활밀접업종 신규 사업자 현황, 업종 "
                   f"'커피음료점'. {yrs[0]}~{yrs[-1]}년. 왼쪽 축은 전국, "
                   f"오른쪽 축은 서울. 단위: 명."),
        "sourceUrl": URL,
        "notes": [
            f"{yrs[-1]}년 전국에서 커피음료점 사업자 {n[-1]:,}명이 새로 "
            f"문을 열었습니다. 서울은 {s[-1]:,}명입니다.",
            f"{yrs[hi]}년이 꼭지였습니다. 전국 {n[hi]:,}명에서 "
            f"{yrs[-1]}년 {n[-1]:,}명으로 "
            f"{(1 - n[-1] / n[hi]) * 100:.0f}% 줄었습니다. 서울도 "
            f"{yrs[shi]}년 {s[shi]:,}명에서 {s[-1]:,}명으로 "
            f"{(1 - s[-1] / s[shi]) * 100:.0f}% 줄었습니다. 세 해 "
            f"연속입니다.",
            f"{yrs[-1]}년 전국은 {yrs[0]}년 {n[0]:,}명과 거의 같은 자리로 "
            f"돌아왔고, 서울은 {s[0]:,}명이던 {yrs[0]}년보다 "
            f"{s[0] - s[-1]:,}명 적습니다. 여덟 해 동안 늘어난 몫이 "
            f"그대로 되감겼습니다.",
            f"서울이 전국에서 차지하는 몫은 {yrs[0]}년 {share[0]:.1f}%에서 "
            f"{yrs[-1]}년 {share[-1]:.1f}%입니다. 창업이 주는 것은 서울만의 "
            f"일이 아니라 전국에서 같은 해에 함께 일어났습니다.",
            "축이 둘입니다. 전국이 서울의 대여섯 배라 한 축에 놓으면 서울 "
            "선이 바닥에 깔립니다. 두 선이 같은 해에 꺾이는지를 보는 "
            "그림이고, 선의 높낮이를 곧바로 견주면 안 됩니다.",
            "새로 낸 사업자 등록을 센 것이라 자리를 옮겨 다시 낸 경우와 "
            "주인이 바뀐 경우도 들어 있습니다. 가게가 그만큼 늘었다는 "
            "뜻은 아닙니다.",
            f"폐업은 지역별 표가 2024년부터여서 함께 그리지 못했습니다. "
            f"전국 폐업은 "
            + ", ".join(f"{y}년 {close[y]:,.0f}명" for y in cy)
            + "입니다.",
            "국세청 사업자 등록 기준입니다. 지방자치단체 인허가 자료로 "
            "센 수치와는 다릅니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {it['slide']} {it['title']} {len(yrs)}점 "
          f"({yrs[0]}~{yrs[-1]})")
    for nm, sv in zip(it["seriesNames"], it["series"]):
        print(f"    {nm:6s} {sv[0]:>7,} -> {sv[-1]:>7,} (최대 {max(sv):,})")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    hit = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
    if hit:
        ex = items[hit[0]]
        # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
        # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
        # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
        same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
        if not same and ex.get("title") != it.get("title"):
            print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                  "골라라" % (it["slide"], ex.get("title")))
            return 1
        keep = {k: ex[k] for k in ("slide", "id") if k in ex}
        items[hit[0]] = {**it, **keep}
    else:
        items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {it['slide']} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

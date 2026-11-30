#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""가계부채 — 가계신용과 GDP 대비 비율(c0667, c0674).

  python3 scripts/household_debt.py            # 미리보기
  python3 scripts/household_debt.py --apply

어디서 가져왔는가.
  가계신용   한국은행 ECOS 151Y001 가계신용(업권별, 분기). 계정항목
             1000000(가계신용 = 가계대출 + 판매신용), 말잔, 십억 원.
  명목 GDP   한국은행 ECOS 200Y113 국내총생산과 지출. 항목 10106
             (국내총생산, 명목, 원계열), 연간, 십억 원.
  비율       가계신용(연말) ÷ 명목 GDP(당해연도) × 100.

기준을 확인한 방법.
  기존 두 차트에 적힌 24해의 가계신용과 비율을 위 공식으로 그대로
  다시 계산해 대조했다. 2016년까지는 소수점 한 자리까지 완전히
  일치하고, 2017년 이후 몇 해가 0.2~0.3 작은데 이는 한국은행이 뒤에
  소급 개정한 폭이다. 그래서 한 기준으로 전 구간을 다시 쓴다.

섞으면 안 되는 것.
  c0668(GDP 대비 정부부채와 가계부채)의 가계부채는 90~97% 로 여기의
  75~84% 와 기준이 다르다. 그쪽은 가계신용이 아니라 자금순환표의
  가계 및 비영리단체 부채(BIS 기준)여서 비영리단체와 정부 융자가
  더 들어간다. 여기서 건드리지 않는다.

c0675 는 전 구간을 다시 썼다.
  산업대출  한국은행 ECOS 131Y016 산업별대출금(예금취급기관, 전산업).
            항목 BDDE1, 연말 잔액, 십억 원.
  기존 차트의 산업대출은 이 표와 1.1~5.5% 어긋났다. 어긋남이 일정하지
  않아 다른 집계를 더한 것이 아니라 한국은행이 뒤에 소급 개정한
  결과로 보이는데, 출처에 표 번호가 적혀 있지 않아 어느 판인지
  특정하지 못했다. 가계신용만 갱신하면 한 차트 안에서 두 계열의
  판이 갈리므로 2008년부터 한 판으로 다시 받았다. 그래서 과거
  산업대출 값이 1~5% 낮아졌다.

마지막 점에 관하여.
  기존 c0674 의 가로축 끝은 '2025_3Q' 였다. 연간 계열에 그 해의
  분기 하나를 덧붙여 가장 최근 수준을 보여 주는 방식이다. 이 방식을
  그대로 이어 간다. 다만 비율은 분기 점에서 비우는데, 분기 말 잔액을
  한 해 GDP 로 나누면 연말 값과 기준이 달라져 추세를 잘못 읽게
  되기 때문이다.
"""
import argparse
import datetime
import json
import os
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))
URL = "https://ecos.bok.or.kr/#/StatisticsByTheme"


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


def ecos(key, stat, item, cyc, s, e, tries=3):
    u = (f"https://ecos.bok.or.kr/api/StatisticSearch/{key}/json/kr/"
         f"1/3000/{stat}/{cyc}/{s}/{e}/{item}")
    last = None
    for i in range(tries):
        try:
            d = json.load(urllib.request.urlopen(u, timeout=90))
            rows = d.get("StatisticSearch", {}).get("row", [])
            v = {r["TIME"]: float(r["DATA_VALUE"]) for r in rows
                 if r.get("DATA_VALUE") not in (None, "", "-")}
            if len(v) < 10:
                raise RuntimeError(f"{len(v)}개뿐이다")
            return v
        except Exception as e2:                      # noqa: BLE001
            last = e2
            time.sleep(2 + 2 * i)
    raise RuntimeError(f"ECOS {stat}/{item} 를 받지 못했다: {last}")


def gate(old, cid, want, idx, tol, floor=0.9):
    """기존 차트의 값이 같은 공식으로 재현되는가.

    want 는 라벨 -> 값이다. 완전 일치를 요구하지 않는다. 한국은행이
    뒤에 소급 개정하면 끝 몇 해가 조금씩 달라지는데, 그걸 불일치로
    보면 갱신이 영구히 막힌다. 대신 어긋난 라벨을 모두 찍어 둔다.
    """
    o = old.get(cid)
    if not o:
        return False, f"{cid} 를 찾지 못했다"
    hit = tot = 0
    gaps = []
    for l, x in zip([str(a) for a in o["labels"]], o["series"][idx]):
        if x is None or l not in want or want[l] is None:
            continue
        tot += 1
        if abs(want[l] - x) <= tol:
            hit += 1
        else:
            gaps.append(f"{l} {x}->{round(want[l], 2)}")
    if tot < 15 or hit / tot < floor:
        return False, f"{cid} 기존 {hit}/{tot} 만 일치 {gaps[:6]}"
    return True, (f"{cid} 기존 {tot}개 중 {hit}개 일치"
                  + (f", 어긋남 {gaps}" if gaps else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    key = envkey("ECOS_API_KEY")
    if not key:
        print("ECOS_API_KEY 가 없다")
        return 2
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    sys.path.insert(0, HERE)
    import generate_site as g
    items = g.load_items(DATA)
    g.assign_ids(items, os.path.join(DATA, "ids.json"))
    old = {i["id"]: i for i in items if i.get("id")}

    hc_a = ecos(key, "151Y001", "1000000", "A", "2002", "2026")
    hc_q = ecos(key, "151Y001", "1000000", "Q", "2002Q4", "2026Q4")
    gdp = ecos(key, "200Y113", "10106", "A", "2002", "2026")

    years = sorted(y for y in hc_a if y in gdp)
    if len(years) < 20:
        print(f"  검산 실패: 가계신용과 GDP 가 겹치는 해가 "
              f"{len(years)}해뿐이다")
        return 1
    cred = {y: round(hc_a[y] / 1000, 1) for y in years}
    ratio = {y: round(hc_a[y] / gdp[y] * 100, 1) for y in years}
    print(f"    가계신용 연간 {years[0]}~{years[-1]} "
          f"(끝해 {cred[years[-1]]:,.1f}조 원)")
    print(f"    명목 GDP  {years[0]}~{years[-1]} "
          f"(끝해 {gdp[years[-1]]/1000:,.1f}조 원)")

    # 비율은 단조롭지 않지만 범위는 벗어나지 않아야 한다.
    bad = [f"{y} {r}" for y, r in ratio.items() if not 30 < r < 150]
    if bad:
        print(f"  검산 실패: 비율이 터무니없다 {bad[:5]}")
        return 1

    qs = sorted(hc_q)
    lastq = qs[-1]
    qlab = f"{lastq[:4]}_{lastq[5]}Q"
    qval = round(hc_q[lastq] / 1000, 1)
    print(f"    가계신용 분기 끝 {lastq} {qval:,.1f}조 원")

    out = {}

    # ---- c0667 비율 한 계열 -------------------------------------
    ok, msg = gate(old, "c0667", ratio, 0, 0.35)
    if not ok:
        print(f"  검산 실패: {msg}")
        return 1
    print(f"    검산 재현: {msg}")
    peak = max(years, key=lambda y: ratio[y])
    out["c0667"] = {
        "labels": years,
        "series": [[ratio[y] for y in years]],
        "seriesNames": ["GDP 대비 가계부채 비율"],
        "unit": "%", "vizType": "line",
        "source": ("한국은행 가계신용(ECOS 151Y001)과 국민계정 명목 "
                   "국내총생산(ECOS 200Y113). 연말 가계신용을 그 해 "
                   f"명목 GDP 로 나눈 값, {years[0]}~{years[-1]}. "
                   "단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{years[-1]}년 가계신용은 명목 GDP 의 "
            f"{ratio[years[-1]]:.1f}% 입니다. 가장 높았던 {peak}년의 "
            f"{ratio[peak]:.1f}% 보다 "
            f"{ratio[peak] - ratio[years[-1]]:.1f}%p 낮습니다.",
            "비율이 내려간 것은 빚이 줄어서가 아닙니다. 가계신용 "
            f"자체는 {years[-1]}년에도 "
            f"{cred[years[-1]]:,.0f}조 원으로 사상 최대입니다. "
            "분모인 명목 GDP 가 물가 상승을 타고 더 빠르게 커진 "
            "결과입니다.",
            "가계신용은 가계대출에 판매신용(카드 외상)을 더한 것으로 "
            "연말 잔액입니다. 분모는 한 해 동안 쌓인 흐름이라 "
            "잔액을 흐름으로 나눈 비율입니다. 수준을 견주는 데는 "
            "쓸 수 있지만 그 자체로 상환 부담을 뜻하지는 않습니다.",
            "국제 비교에 쓰이는 BIS 기준은 이보다 높게 나옵니다. "
            "BIS 는 자금순환표의 가계 및 비영리단체 부채를 쓰는데 "
            "비영리단체와 정부 융자가 더 들어가기 때문입니다. 같은 "
            "'가계부채 비율'이라도 두 숫자를 섞으면 안 됩니다.",
            "한국은행은 가계신용을 뒤에 소급 개정합니다. 최근 몇 해는 "
            "예전에 발표된 값과 0.2~0.3%p 다를 수 있습니다.",
        ],
        "updated": ymd,
    }

    # ---- c0674 가계신용과 비율 --------------------------------
    ok, msg = gate(old, "c0674", cred, 0, 3.0)
    if not ok:
        print(f"  검산 실패: {msg}")
        return 1
    print(f"    검산 재현: {msg}")
    ok, msg = gate(old, "c0674", ratio, 1, 0.35)
    if not ok:
        print(f"  검산 실패: {msg}")
        return 1
    print(f"    검산 재현: {msg}")
    labs = list(years) + [qlab]
    out["c0674"] = {
        "labels": labs,
        "series": [[cred[y] for y in years] + [qval],
                   [ratio[y] for y in years] + [None]],
        "seriesNames": ["가계신용(가계대출과 판매신용)",
                        "GDP 대비 가계부채 비율"],
        "unit": "조 원, %", "vizType": "combo",
        "seriesKinds": ["bar", "line"], "seriesAxes": [0, 1],
        "source": ("한국은행 가계신용(ECOS 151Y001)과 국민계정 명목 "
                   "국내총생산(ECOS 200Y113). 막대는 연말 가계신용"
                   "(조 원), 선은 그 해 명목 GDP 대비 비율(%). "
                   f"{years[0]}~{labs[-1]}."),
        "sourceUrl": URL,
        "notes": [
            f"가장 오른쪽 {qlab} 는 {lastq[:4]}년 {lastq[5]}분기 말 "
            f"가계신용 {qval:,.1f}조 원입니다"
            + (f" 한국은행이 이 통계를 공표하기 시작한 {years[0]}년 "
               "이후 가계신용이 2,000조 원을 넘은 것은 처음입니다."
               if qval >= 2000 else ".")
            + " 한 해가 끝나지 않아 "
            "비율은 비웠습니다. 분기 말 잔액을 한 해 GDP 로 나누면 "
            "연말 값과 기준이 달라지기 때문입니다.",
            f"{years[-1]}년 말 가계신용은 {cred[years[-1]]:,.1f}조 "
            f"원으로 명목 GDP 의 {ratio[years[-1]]:.1f}% 입니다.",
            "가계신용은 가계대출에 판매신용을 더한 것입니다. "
            "판매신용은 카드 등으로 먼저 쓰고 나중에 갚는 외상이라 "
            "금융기관 대출과 성격이 다릅니다.",
            "비율이 2020년을 지나 내려오지만 액수는 계속 늘고 "
            "있습니다. 분모인 명목 GDP 가 더 빠르게 커진 탓이라 "
            "빚이 줄었다고 읽으면 안 됩니다.",
            "국제 비교에 쓰이는 BIS 기준 가계부채 비율은 이보다 "
            "15%p 가까이 높습니다. 자금순환표의 가계 및 비영리단체 "
            "부채를 쓰기 때문입니다.",
        ],
        "updated": ymd,
    }

    # ---- c0675 가계신용과 산업대출, GDP 대비 비율 -----------------
    ind = ecos(key, "131Y016", "BDDE1", "A", "2008", "2026")
    yr2 = sorted(y for y in ind if y in hc_a and y in gdp)
    if len(yr2) < 15:
        print(f"  검산 실패: 세 계열이 겹치는 해가 {len(yr2)}해뿐이다")
        return 1
    indv = {y: round(ind[y] / 1000, 2) for y in yr2}
    both = {y: round((hc_a[y] + ind[y]) / gdp[y] * 100, 2) for y in yr2}
    print(f"    산업대출 연간 {yr2[0]}~{yr2[-1]} "
          f"(끝해 {indv[yr2[-1]]:,.1f}조 원)")

    # 산업대출은 해마다 늘기만 했다. 줄어든 해가 있으면 축이 틀렸다.
    drops = [y for x, y in zip(yr2, yr2[1:]) if indv[y] < indv[x]]
    if drops:
        print(f"  검산 실패: 산업대출이 줄어든 해가 있다 {drops}")
        return 1
    # 합산 비율은 가계만 본 비율보다 반드시 커야 한다.
    bad2 = [y for y in yr2 if both[y] <= ratio[y]]
    if bad2:
        print(f"  검산 실패: 합산 비율이 가계 비율보다 작다 {bad2[:5]}")
        return 1
    # 가계신용은 기존 차트와 그대로 맞아야 한다. 산업대출은 판이
    # 달라 맞지 않으므로 대조하지 않고, 어긋난 폭만 찍어 둔다.
    ok, msg = gate(old, "c0675", cred, 0, 3.0)
    if not ok:
        print(f"  검산 실패: {msg}")
        return 1
    print(f"    검산 재현: c0675 가계신용 {msg.split(' ', 1)[1]}")
    o675 = old.get("c0675")
    diff = []
    for l, x in zip([str(a) for a in o675["labels"]], o675["series"][1]):
        if x and l in indv:
            diff.append((indv[l] / x - 1) * 100)
    if diff:
        print(f"    산업대출 판 차이: 기존 대비 {min(diff):+.1f}~"
              f"{max(diff):+.1f}% (전 구간 다시 씀)")

    out["c0675"] = {
        "labels": yr2,
        "series": [[cred[y] for y in yr2],
                   [indv[y] for y in yr2],
                   [both[y] for y in yr2]],
        "seriesNames": ["가계신용", "산업대출", "GDP 대비 비율"],
        "unit": "조 원, %", "vizType": "combo",
        "seriesKinds": ["bar", "bar", "line"], "seriesAxes": [0, 0, 1],
        "stacked": True,
        "source": ("한국은행 가계신용(ECOS 151Y001), 산업별대출금"
                   "(예금취급기관 전산업, ECOS 131Y016), 명목 국내총생산"
                   "(ECOS 200Y113). 막대는 연말 잔액(조 원), 선은 둘을 "
                   f"합쳐 그 해 명목 GDP 로 나눈 비율(%). "
                   f"{yr2[0]}~{yr2[-1]}."),
        "sourceUrl": URL,
        "notes": [
            f"{yr2[-1]}년 말 가계신용 {cred[yr2[-1]]:,.1f}조 원, "
            f"산업대출 {indv[yr2[-1]]:,.1f}조 원으로 둘을 합치면 명목 "
            f"GDP 의 {both[yr2[-1]]:.1f}% 입니다.",
            ("산업대출이 가계신용보다 많아진 해는 "
             + "년과 ".join(y for y in yr2 if indv[y] > cred[y])
             + "년입니다." if any(indv[y] > cred[y] for y in yr2)
             else "산업대출이 가계신용보다 많아진 해는 아직 없습니다."),
            "두 계열은 빌린 쪽이 다르고 집계 기관도 달라 단순히 더한 "
            "값입니다. 가계신용은 모든 금융기관과 카드사를 포함하지만 "
            "산업대출은 예금취급기관만 집계합니다. 그래서 합계는 "
            "나라 전체 민간 빚보다 작습니다.",
            "산업대출은 업종별로 빌린 돈이고 기업이 아닌 자영업자 "
            "대출도 들어 있습니다. 가계신용에 잡히는 자영업자의 "
            "가계대출과 겹치는 부분이 있어 둘을 더할 때 일부 중복이 "
            "생깁니다.",
            "전에 적혀 있던 산업대출은 이 표와 1.1~5.5% 어긋났고 "
            "어느 판인지 특정하지 못했습니다. 한 차트 안에서 두 계열의 "
            "판이 갈리지 않도록 2008년부터 한 판으로 다시 받았습니다. "
            "그래서 과거 값이 전보다 조금 낮습니다.",
            "비율의 분모는 한 해 동안 쌓인 흐름이고 분자는 연말 "
            "잔액입니다. 수준을 견주는 데는 쓸 수 있지만 그 자체로 "
            "상환 부담을 뜻하지는 않습니다.",
        ],
        "updated": ymd,
    }

    print()
    for cid, x in out.items():
        print(f"  {cid} {len(x['labels'])}점 {x['labels'][0]}~"
              f"{x['labels'][-1]}")
    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    ovp = os.path.join(DATA, "overrides.json")
    o = json.load(open(ovp, encoding="utf-8"))
    for cid, x in out.items():
        o.setdefault(cid, {}).update(x)
        o[cid].pop("revised", None)
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(o, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))
    print(f"-> data/overrides.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

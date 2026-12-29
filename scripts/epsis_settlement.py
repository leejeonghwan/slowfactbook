#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""전력거래소 발전원별 정산단가 추이(m-0035).

  python3 scripts/epsis_settlement.py            # 미리보기
  python3 scripts/epsis_settlement.py --apply

출처.
  전력거래소 전력통계정보시스템(EPSIS)의 '정산단가' 화면이 쓰는 데이터를
  그대로 받는다. 화면은 selectEkmaUpsBftChart.do 이고 숫자는 같은 이름의
  .ajax 에 selDate=year 를 POST 해서 받는다. 돌아오는 것은 자바스크립트
  조각이라 정규식으로 뽑는다. 2001년부터 있다.

계열.
  Value 부터 Value8 까지가 차례로 원자력, 유연탄, 무연탄, 유류, LNG, 양수,
  신재생, 기타다. 이 순서는 화면의 범례 문자열
  '원자력/유연탄/무연탄/유류/LNG/양수/신재생/기타' 에서 확인했다. 차트에는
  덩치가 큰 원자력과 유연탄과 LNG와 신재생 넷만 그린다.

정산단가가 무엇인가.
  발전사업자가 전력시장에서 실제로 정산받은 금액을 판 전력량으로 나눈
  값이다. 발전 원가가 아니다. 신재생은 공급인증서(REC) 같은 RPS 이행비용이
  빠져 있어 사업자가 실제로 받는 돈보다 낮다. 원자력은 건설비를 이미 회수한
  설비가 많아 신규 설비의 원가와 다르다. 비고에 적는다.

올해는 빼는 이유.
  해가 끝나지 않으면 연간 정산단가가 확정되지 않는다. 지난 해까지만 쓴다.

검산.
  2001년부터 빈 해 없이 이어지는지, 원자력이 내내 가장 싼지, 2022년에
  LNG 가 크게 뛰었는지를 본다.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

PAGE = ("https://epsis.kpx.or.kr/epsisnew/selectEkmaUpsBftChart.do"
        "?menuId=040701")
AJAX = "https://epsis.kpx.or.kr/epsisnew/selectEkmaUpsBftChart.ajax"
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Chrome/131.0"
COLS = ["원자력", "유연탄", "무연탄", "유류", "LNG", "양수", "신재생", "기타"]
SHOW = [("원자력", "원자력", "#8a6fb0"), ("유연탄", "유연탄", "#8a8a8a"),
        ("LNG", "LNG", "#c87d3f"), ("신재생", "신재생", "#4f8a4a")]


def fetch():
    """{해: {발전원: 원/kWh}}"""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        jar = os.path.join(d, "jar.txt")
        subprocess.run(["curl", "-sSL", "--max-time", "70", "-A", UA,
                        "-c", jar, "-o", os.path.devnull, PAGE],
                       capture_output=True, timeout=90)
        r = subprocess.run(["curl", "-sS", "--max-time", "70", "-A", UA,
                            "-b", jar, "-e", PAGE, "-X", "POST",
                            "-d", "selDate=year&selRegion=1", AJAX],
                           capture_output=True, timeout=90)
    txt = r.stdout.decode("utf-8", "replace")
    out = {}
    for m in re.finditer(r'\{"Date":"(\d{4})",(.*?)\}', txt, re.S):
        vals = re.findall(r'Number\("([\d.]*)"\)', m.group(2))
        if len(vals) < 8:
            continue
        out[int(m.group(1))] = {
            COLS[i]: (float(vals[i]) if vals[i] else None)
            for i in range(8)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    D = fetch()
    if not D:
        print("  전력거래소에서 값을 받지 못했다")
        return 1
    now = datetime.datetime.now(KST).year
    cut = [y for y in sorted(D) if y < now]
    if not cut:
        print("  지난 해 자료가 없다")
        return 1
    yrs = cut
    last = yrs[-1]
    print(f"    받음: {len(D)}해, 쓰는 것은 {yrs[0]}~{last} "
          f"({now}년은 아직 안 끝나 뺌)")

    # ---- 검산 1. 빈 해가 없는가 ---------------------------------
    gap = [y for y in range(yrs[0], last + 1) if y not in D]
    if gap:
        print(f"  검산 실패: 빠진 해 {gap}")
        return 1
    miss = [(y, k) for y in yrs for k, _, _ in SHOW if D[y][k] is None]
    if miss:
        print(f"  검산 실패: 값이 빈 칸 {miss[:5]}")
        return 1
    print(f"    검산 통과: {yrs[0]}~{last} 가 빈 곳 없이 이어진다")

    # ---- 검산 2. 원자력이 거의 내내 가장 싼가 --------------------
    # 2003년에는 유연탄(42.91원)이 원자력(43.12원)보다 0.2원 쌌다.
    # 실제 값이므로 두 해까지는 역전을 허용한다.
    notlow = [y for y in yrs
              if D[y]["원자력"] > min(D[y][k] for k, _, _ in SHOW)]
    if len(notlow) > 2:
        print(f"  검산 실패: 원자력이 가장 싸지 않은 해가 "
              f"{len(notlow)}개다 {notlow}")
        return 1
    if any(D[y]["원자력"] > D[y]["LNG"] for y in yrs):
        print("  검산 실패: 원자력이 LNG 보다 비싼 해가 있다")
        return 1
    print("    검산 통과: 원자력이 LNG 보다 내내 싸다"
          + (f" (유연탄에 뒤진 해 {notlow})" if notlow else ""))

    # ---- 검산 3. 2022년에 LNG 가 뛰었는가 ------------------------
    if 2022 in D and 2021 in D:
        j = D[2022]["LNG"] / D[2021]["LNG"] - 1
        if j < 0.5:
            print(f"  검산 실패: 2022년 LNG 가 {j:+.1%} 밖에 안 올랐다")
            return 1
        print(f"    검산 통과: 2022년 LNG 가 {j:+.0%} 뛰었다")

    labels = [str(y) for y in yrs]
    nuc = [round(D[y]["원자력"], 2) for y in yrs]
    lng = [round(D[y]["LNG"], 2) for y in yrs]
    coal = [round(D[y]["유연탄"], 2) for y in yrs]
    re_ = [round(D[y]["신재생"], 2) for y in yrs]
    peak = max(yrs, key=lambda y: D[y]["LNG"])

    it = {
        "slide": "m-0035", "category": "기후와 에너지",
        "title": "발전원별 정산단가",
        "labels": labels,
        "series": [[round(D[y][k], 2) for y in yrs] for k, _, _ in SHOW],
        "seriesNames": [n + "." for _, n, _ in SHOW],
        "seriesColors": [c for _, _, c in SHOW],
        "unit": "원", "vizType": "line",
        "source": (f"전력거래소 전력통계정보시스템(EPSIS) 정산단가. "
                   f"{yrs[0]}~{last}년. 단위: 원/kWh."),
        "sourceUrl": PAGE,
        "notes": [
            f"{last}년 정산단가는 원자력 {nuc[-1]}원, 유연탄 {coal[-1]}원, "
            f"LNG {lng[-1]}원, 신재생 {re_[-1]}원입니다. 1킬로와트시당 "
            f"입니다.",
            f"{peak}년에 LNG가 {D[peak]['LNG']:.0f}원까지 뛰었습니다. "
            f"러시아의 우크라이나 침공으로 국제 가스값이 오른 해입니다. "
            f"유연탄과 신재생도 같이 올랐습니다.",
            f"원자력은 {yrs[0]}년 이래 내내 가장 낮습니다. {last}년 "
            f"{nuc[-1]}원으로 LNG의 "
            f"{nuc[-1] / lng[-1] * 100:.0f}% 수준입니다. 다만 2022년 "
            f"{D[2022]['원자력']:.1f}원에서 오르는 중입니다. 2003년에는 "
            f"유연탄이 42.91원으로 원자력 43.12원보다 쌌던 적이 "
            f"있습니다.",
            "정산단가는 발전사업자가 전력시장에서 실제로 정산받은 금액을 "
            "판 전력량으로 나눈 값입니다. 발전 원가가 아닙니다.",
            "신재생은 공급인증서(REC) 같은 RPS 이행비용이 빠져 있습니다. "
            "사업자가 실제로 받는 돈은 이 값보다 큽니다. 원자력은 건설비를 "
            "이미 회수한 설비가 많아 새로 짓는 설비의 원가와 다릅니다. "
            "이 차트로 발전원별 원가를 견주면 안 됩니다.",
            f"올해 값은 해가 끝나지 않아 뺐습니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {it['title']} {len(labels)}점 {labels[0]}~{labels[-1]}")
    for n, s in zip(it["seriesNames"], it["series"]):
        print(f"    {n:8s} {s[0]:7.2f} -> {s[-1]:7.2f}")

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
    sys.exit(main())

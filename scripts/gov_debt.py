#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""일반정부 부채와 공공부문 부채(m-0050 m-0051).

  python3 scripts/gov_debt.py            # 미리보기
  python3 scripts/gov_debt.py --apply

무엇을 담나.
  m-0050  일반정부 부채와 공공부문 부채, 2021~2025년
  m-0051  일반정부 부채비율 국제비교, 2025년

출처.
  기획예산처 보도자료 「2025회계연도 일반정부부채 및 공공부문부채 집계
  결과」(2026년 12월 18일)의 별첨이다. 연도별 추이 표와 참고 5의 IMF
  재정점검보고서(Fiscal Monitor 2026년 10월호) 기준 국가별 부채비율을
  옮겼다.

D1 과 D2 와 D3.
  국가채무(D1)는 중앙과 지방정부의 회계와 기금만 센다. 일반정부 부채
  (D2)는 거기에 비영리공공기관을 더하고, 공공부문 부채(D3)는 비금융
  공기업까지 더한다. 범위가 넓어질수록 금액이 커진다. 팩트북에 이미
  있는 '국가채무'와 'GDP 대비 국가채무 비율' 차트는 D1 이라 이 차트와
  숫자가 다르다. 비고에 적는다.

왜 다섯 해뿐인가.
  이 통계는 2011회계연도부터 해마다 나오지만 보도자료 별첨의 연도별
  추이 표는 최근 다섯 해만 싣는다. 2020년 이전을 채우려면 옛 보도자료를
  해마다 찾아 모아야 한다. 지금은 별첨에 실린 다섯 해만 담는다.

왜 캐시가 아니라 상수인가.
  해마다 한 번, 보도자료 PDF 로만 나온다. 숫자가 스무 개 남짓이라 받아
  올 거리가 없다. 다음 해 보도자료가 나오면 아래 표에 열을 하나 더하고
  국제비교 값을 갈아 끼우면 된다.

검산.
  일반정부 부채가 공공부문 부채보다 작은지, 금액과 GDP 대비 비율로
  역산한 GDP 가 해마다 비슷하게 커지는지, 보도자료 본문이 적은 증감액과
  표의 차이가 맞는지를 본다.
"""
import argparse
import datetime
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

URL = ("https://www.mpb.go.kr/bbs/view.do?key=2607150016"
       "&pstSn=7001010064")
BOOK = ("기획예산처 「2025회계연도 일반정부부채 및 공공부문부채 집계 "
        "결과」(2026년 12월 18일) 별첨")

YEARS = [2021, 2022, 2023, 2024, 2025]
D2 = [1066.2, 1157.2, 1217.3, 1270.8, 1427.0]      # 일반정부 부채, 조원
D2R = [47.9, 49.7, 50.6, 49.6, 53.3]               # GDP 대비 %
D3 = [1427.3, 1588.7, 1673.3, 1738.6, 1912.3]      # 공공부문 부채, 조원
D3R = [64.2, 68.2, 69.5, 67.8, 71.4]
# 보도자료 본문이 적은 2025년 증감
UP_D2, UP_D3, UP_D3R = 156.2, 173.7, 3.6

# 참고 5. IMF Fiscal Monitor 2026년 10월호 기준 일반정부 부채비율(2025년).
# 한국은 정부 발표치. 보도자료가 실은 나라를 모두 옮겼다.
IMF25 = [
    ("일본", 204.8), ("싱가포르", 165.7), ("그리스", 146.6),
    ("이탈리아", 137.1), ("미국", 124.4), ("프랑스", 115.5),
    ("캐나다", 113.6), ("벨기에", 107.9), ("영국", 102.1),
    ("스페인", 100.5), ("포르투갈", 89.7), ("핀란드", 88.4),
    ("이스라엘", 67.9), ("슬로베니아", 65.1), ("독일", 62.7),
    ("슬로바키아", 61.4), ("아이슬란드", 56.7), ("크로아티아", 56.3),
    ("키프로스", 55.0), ("뉴질랜드", 54.7), ("노르웨이", 54.0),
    ("한국", 53.3), ("호주", 51.9), ("라트비아", 46.9),
    ("몰타", 46.2), ("네덜란드", 44.7), ("체코", 44.2),
    ("스위스", 40.1), ("리투아니아", 39.5), ("아일랜드", 34.8),
    ("스웨덴", 34.5), ("안도라", 30.3), ("덴마크", 27.4),
    ("룩셈부르크", 26.5), ("에스토니아", 24.0), ("홍콩", 12.1),
]
ADV = 108.2          # 선진국 평균


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    # ---- 검산 1. 길이 -------------------------------------------
    for nm, v in (("D2", D2), ("D2 비율", D2R), ("D3", D3),
                  ("D3 비율", D3R)):
        if len(v) != len(YEARS):
            print(f"  검산 실패: {nm} 가 {len(v)}개로 해 수와 다르다")
            return 1
    print(f"    검산 통과: 네 계열 모두 {len(YEARS)}개로 해 수와 같다")

    # ---- 검산 2. 일반정부 < 공공부문 ------------------------------
    bad = [YEARS[i] for i in range(len(YEARS))
           if not (D2[i] < D3[i] and D2R[i] < D3R[i])]
    if bad:
        print(f"  검산 실패: 일반정부가 공공부문보다 크거나 같은 해 {bad}")
        return 1
    print("    검산 통과: 해마다 일반정부 부채 < 공공부문 부채")

    # ---- 검산 3. 역산한 GDP 가 서로 맞는가 ------------------------
    g2 = [D2[i] / D2R[i] * 100 for i in range(len(YEARS))]
    g3 = [D3[i] / D3R[i] * 100 for i in range(len(YEARS))]
    off = [(YEARS[i], round(g2[i]), round(g3[i])) for i in range(len(YEARS))
           if abs(g2[i] / g3[i] - 1) > 0.01]
    if off:
        print(f"  검산 실패: 두 계열에서 역산한 GDP 가 다르다 {off}")
        return 1
    drop = [YEARS[i] for i in range(1, len(YEARS)) if g2[i] < g2[i - 1]]
    print(f"    검산 통과: 역산 GDP {round(g2[0]):,}~{round(g2[-1]):,}조원, "
          f"두 계열이 1% 안에서 같다"
          + (f" (줄어든 해 {drop})" if drop else ", 해마다 커진다"))

    # ---- 검산 4. 보도자료 본문의 증감과 맞는가 --------------------
    chk = [("일반정부 금액", D2[-1] - D2[-2], UP_D2),
           ("공공부문 금액", D3[-1] - D3[-2], UP_D3),
           ("공공부문 비율", D3R[-1] - D3R[-2], UP_D3R)]
    for nm, got, want in chk:
        if abs(got - want) > 0.15:
            print(f"  검산 실패: {nm} 증감이 {got:.1f} 로 보도자료의 "
                  f"{want} 와 다르다")
            return 1
    print("    검산 통과: 2025년 증감액이 보도자료 본문과 같다")

    # ---- 검산 5. 국제비교가 내림차순이고 한국이 맞는가 ------------
    vals = [v for _, v in IMF25]
    if vals != sorted(vals, reverse=True):
        order = sorted(IMF25, key=lambda x: -x[1])
        print(f"  검산 실패: 국제비교가 내림차순이 아니다 "
              f"{[n for n, _ in order[:4]]}")
        return 1
    kr = dict(IMF25).get("한국")
    if kr is None or abs(kr - D2R[-1]) > 0.05:
        print(f"  검산 실패: 국제비교의 한국 {kr} 가 D2 비율 "
              f"{D2R[-1]} 와 다르다")
        return 1
    print(f"    검산 통과: 국제비교 {len(IMF25)}개국이 내림차순이고 "
          f"한국 {kr}% 가 D2 비율과 같다")

    labels = [str(y) for y in YEARS]
    out = []

    # ---- m-0050 추이 --------------------------------------------
    out.append({
        "slide": "m-0050", "category": "조세와 재정",
        "title": "일반정부 부채와 공공부문 부채",
        "labels": labels,
        "series": [D3R, D2R],
        "seriesNames": ["공공부문 부채(D3).", "일반정부 부채(D2)."],
        "seriesColors": ["#c0322f", "#c87d3f"],
        "unit": "%", "vizType": "line",
        "source": (f"{BOOK}, 연도별 부채 추이. GDP 대비 비율, "
                   f"{YEARS[0]}~{YEARS[-1]}년. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{YEARS[-1]}년 일반정부 부채는 {D2[-1]:,.1f}조 원으로 GDP의 "
            f"{D2R[-1]}%, 공공부문 부채는 {D3[-1]:,.1f}조 원으로 "
            f"{D3R[-1]}% 입니다.",
            f"한 해 만에 일반정부 부채가 {UP_D2}조 원, 공공부문 부채가 "
            f"{UP_D3}조 원 늘었습니다. GDP 대비 비율은 각각 "
            f"{D2R[-1] - D2R[-2]:+.1f}%포인트, {UP_D3R:+.1f}%포인트 "
            f"입니다. 정부는 중앙정부 국고채 증가(+113.2조 원)를 까닭으로 "
            f"들었습니다.",
            f"{YEARS[-2]}년에는 두 비율이 모두 내려갔습니다. 부채가 줄어서가 "
            f"아니라 GDP 가 더 빨리 늘어서입니다. 금액은 그해에도 "
            f"늘었습니다.",
            "국가채무(D1)와 다릅니다. D1 은 중앙과 지방정부의 회계와 "
            "기금만 세고, 일반정부 부채(D2)는 거기에 비영리공공기관을, "
            "공공부문 부채(D3)는 비금융공기업까지 더합니다. 팩트북의 "
            "'국가채무'와 'GDP 대비 국가채무 비율' 차트는 D1 입니다.",
            "2011회계연도부터 해마다 나오는 통계인데 보도자료 별첨의 "
            "연도별 추이 표가 최근 다섯 해만 실어 이 차트도 다섯 "
            "해입니다.",
            "발생주의 회계기준에 따른 결산치이고 공공부문 안의 내부거래를 "
            "지운 값입니다. 현금주의로 집계하는 국가채무와 셈법 자체가 "
            "다릅니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0051 국제비교 ----------------------------------------
    names = [n for n, _ in IMF25]
    vv = [v for _, v in IMF25]
    ki = names.index("한국")
    out.append({
        "slide": "m-0051", "category": "조세와 재정",
        "title": "일반정부 부채비율 국제비교",
        "labels": names, "series": [vv],
        "seriesNames": [f"{YEARS[-1]}년 GDP 대비."],
        "seriesColors": ["#9a9a9a"],
        "labelColors": {"한국": "#c0322f"},
        "unit": "%", "vizType": "bar",
        "source": (f"{BOOK} 참고 5, IMF 재정점검보고서(Fiscal Monitor "
                   f"2026년 10월호) 기준 일반정부 부채비율. "
                   f"{YEARS[-1]}년, 한국은 정부 발표치. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"한국은 {kr}% 로 {len(IMF25)}개국 가운데 {ki + 1}번째입니다. "
            f"선진국 평균 {ADV}% 의 절반 수준입니다.",
            f"가장 높은 곳은 {names[0]} {vv[0]}%, 가장 낮은 곳은 "
            f"{names[-1]} {vv[-1]}% 입니다.",
            f"주요국을 보면 미국 {dict(IMF25)['미국']}%, 프랑스 "
            f"{dict(IMF25)['프랑스']}%, 영국 {dict(IMF25)['영국']}%, 독일 "
            f"{dict(IMF25)['독일']}% 입니다. 한국보다 낮은 나라는 "
            f"{len(IMF25) - ki - 1}곳입니다.",
            "IMF 가 나라를 견줄 때 쓰는 기준이 일반정부 부채(D2)입니다. "
            "한국의 국가채무(D1)는 이보다 낮게 나오므로 국제비교에 D1 을 "
            "쓰면 안 됩니다.",
            "부채비율이 낮다고 재정이 튼튼한 것도, 높다고 위태로운 것도 "
            "아닙니다. 기축통화 여부와 연금과 의료의 공적 부담 정도, "
            "고령화 속도에 따라 같은 비율이 다른 뜻을 갖습니다.",
            "한국은 정부 발표치이고 나머지는 IMF 추계라 집계 시점이 "
            "다를 수 있습니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점")
        for n, s in zip(it["seriesNames"], it["series"]):
            print(f"    {n:22s} {s[0]} -> {s[-1]}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    for it in out:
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
    print(f"-> data/manual.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

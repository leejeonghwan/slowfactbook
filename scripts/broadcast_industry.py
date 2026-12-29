#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""방송산업 실태조사 시계열 차트 네 장.

  python3 scripts/broadcast_industry.py            # 미리보기
  python3 scripts/broadcast_industry.py --apply

무엇을 담나.
  m-0028  지상파방송 수입 구조
  m-0029  매체별 방송사업매출액
  m-0030  유료방송 가입자
  m-0031  매체별 광고매출액

출처.
  방송미디어통신위원회 『2026년 방송산업 실태조사 보고서』(2026년 12월,
  연구기관 정보통신정책연구원) 부록 제1장 방송산업 시계열통계. 조사기준일은
  2025년 12월 31일이고 대상기간은 2025년 1월 1일부터 12월 31일까지다.
  방송사업자 전수조사이며 통계작성 승인을 받은 국가승인통계다.

왜 캐시를 읽나.
  이 통계는 해마다 한 번 PDF 보고서로만 나온다. 표를 기계가 읽을 수 있는
  형태로 내려받을 길이 없어 보고서에서 뽑은 값을 data/broadcast_industry.json
  에 넣어 두고 그것을 읽는다. 내년 보고서가 나오면 캐시만 갈아 끼우면 된다.
  캐시를 만들 때 매출은 '방송사업매출액 + 기타사업매출액 = 총매출액' 이,
  가입자는 '종합유선 + 중계유선 + 위성 + IPTV = 유료방송 전체' 가 열 해 모두
  맞는 것을 확인했다.

단위.
  보고서 원자료는 매출이 백만원, 가입자가 단자다. 매출은 억 원(/100)이나
  조 원(/1,000,000)으로, 가입자는 만 단자(/10,000)로 바꿔 적는다.

주의.
  매출은 방송사업매출액과 기타사업매출액으로 나뉜다. 기타사업매출액에는
  홈쇼핑 상품 판매와 IPTV 사업자의 통신사업 같은 것이 들어가 방송과 거리가
  멀다. 그래서 매체별 비교에는 방송사업매출액만 쓴다. 보고서의 총매출액
  61조는 이 기타사업매출액을 합친 수치다.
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
SRC = os.path.join(DATA, "broadcast_industry.json")
URL = ("https://www.kmcc.go.kr/user.do?mode=view&page=A02060100"
       "&dc=K02060100&boardId=1027&boardSeq=69924")
BOOK = ("방송미디어통신위원회 『2026년 방송산업 실태조사 보고서』"
        "(정보통신정책연구원) 부록 제1장 방송산업 시계열통계")

MEDIA = [                      # (캐시 키, 차트에 쓸 이름, 색)
    ("방송채널사용사업", "방송채널사용사업(PP)", "#c87d3f"),
    ("IPTV", "IPTV", "#4f8a4a"),
    ("지상파방송", "지상파방송", "#2a5ca8"),
    ("종합유선방송", "종합유선방송", "#9a9a9a"),
    ("위성방송", "위성방송", "#8a6fb0"),
]
TER = [                        # 지상파 수입 항목
    ("광고매출액", "광고", "#c0322f"),
    ("프로그램판매매출액", "프로그램 판매", "#4f8a4a"),
    ("텔레비전방송수신료매출액", "수신료", "#2a5ca8"),
    ("재송신매출액", "재송신", "#8a6fb0"),
    ("협찬매출액", "협찬", "#c87d3f"),
]
SUBS = [
    ("유료방송 전체", "유료방송 전체", "#333333"),
    ("IPTV", "IPTV", "#4f8a4a"),
    ("종합유선", "종합유선방송", "#9a9a9a"),
    ("위성방송", "위성방송", "#8a6fb0"),
]


def eok(v):                    # 백만원 -> 억 원
    return None if v is None else round(v / 100)


def jo(v):                     # 백만원 -> 조 원
    return None if v is None else round(v / 1e6, 2)


def man(v):                    # 단자 -> 만 단자
    return None if v is None else round(v / 1e4, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    if not os.path.exists(SRC):
        print(f"  {SRC} 가 없다")
        return 2
    d = json.load(open(SRC, encoding="utf-8"))
    yrs = d["years"]
    S, U = d["sales"], d["subscribers"]
    labels = [str(y) for y in yrs]
    y0, y1 = yrs[0], yrs[-1]
    print(f"    캐시: {len(yrs)}해 {y0}~{y1}")

    # ---- 검산 1. 매출 합이 맞는가 -------------------------------
    t = S["방송사업자 총 매출액"]
    bad = [i for i in range(len(yrs))
           if abs(t["방송사업매출액"][i] + t["기타사업매출액"][i]
                  - t["계"][i]) > 2]
    if bad:
        print(f"  검산 실패: 총매출이 방송사업과 기타사업의 합과 다른 해 "
              f"{[yrs[i] for i in bad]}")
        return 1
    print("    검산 통과: 총매출 = 방송사업 + 기타사업, 열 해 모두")

    # ---- 검산 2. 가입자 합이 맞는가 ------------------------------
    bad = [i for i in range(len(yrs))
           if abs(sum(U[k][i] for k in ("종합유선", "중계유선",
                                        "위성방송", "IPTV"))
                  - U["유료방송 전체"][i]) > 2]
    if bad:
        print(f"  검산 실패: 가입자 합이 전체와 다른 해 "
              f"{[yrs[i] for i in bad]}")
        return 1
    print("    검산 통과: 매체별 가입자 합 = 유료방송 전체, 열 해 모두")

    # ---- 검산 3. 매체별 방송사업매출 합이 전체를 넘지 않는가 ------
    over = []
    for i in range(len(yrs)):
        s = sum(S[k]["방송사업매출액"][i] for k, _, _ in MEDIA)
        if s > t["방송사업매출액"][i]:
            over.append((yrs[i], s, t["방송사업매출액"][i]))
    if over:
        print(f"  검산 실패: 매체별 합이 전체 방송사업매출을 넘는 해 "
              f"{over[:3]}")
        return 1
    share = (sum(S[k]["방송사업매출액"][-1] for k, _, _ in MEDIA)
             / t["방송사업매출액"][-1])
    print(f"    검산 통과: 다섯 매체가 {y1}년 방송사업매출의 "
          f"{share:.1%} 를 차지한다")

    out = []
    base = (f"{BOOK}. {y0}~{y1}년. 조사기준일 {y1}년 12월 31일.")
    warn = ("매출은 방송사업매출액입니다. 홈쇼핑 상품 판매나 IPTV 사업자의 "
            "통신사업 같은 기타사업매출액은 뺐습니다. 보고서가 적은 "
            "방송사업자 총매출액 61조 7,624억 원은 그 기타사업까지 합친 "
            "수치입니다.")

    # ---- m-0028 지상파 수입 구조 --------------------------------
    ter = S["지상파방송"]
    ad = [eok(v) for v in ter["광고매출액"]]
    sell = [eok(v) for v in ter["프로그램판매매출액"]]
    fee = [eok(v) for v in ter["텔레비전방송수신료매출액"]]
    out.append({
        "slide": "m-0028", "category": "미디어와 저널리즘",
        "title": "지상파방송 수입 구조",
        "labels": labels,
        "series": [[eok(v) for v in ter[k]] for k, _, _ in TER],
        "seriesNames": [n + "." for _, n, _ in TER],
        "seriesColors": [c for _, _, c in TER],
        "unit": "억 원", "vizType": "line",
        "source": f"{base} 지상파방송 방송사업매출액 구성. 단위: 억 원.",
        "sourceUrl": URL,
        "notes": [
            f"지상파 광고매출은 {y0}년 {ad[0]:,}억 원에서 {y1}년 "
            f"{ad[-1]:,}억 원으로 {(1 - ad[-1] / ad[0]) * 100:.0f}% "
            f"줄었습니다. 열 해 만에 절반 아래입니다.",
            f"{y1}년에는 프로그램 판매({sell[-1]:,}억 원)가 광고보다 "
            f"많습니다. 수신료는 {fee[-1]:,}억 원입니다.",
            f"수신료는 {y0}년 {fee[0]:,}억 원에서 2022년 "
            f"{eok(ter['텔레비전방송수신료매출액'][6]):,}억 원까지 오른 뒤 "
            f"내려왔습니다. 2023년 KBS 수신료 분리징수가 시행된 뒤의 "
            f"구간입니다.",
            "지상파방송사업자 전체입니다. KBS와 MBC와 SBS뿐 아니라 지역 "
            "라디오, 종교방송, 교통방송, 영어방송, 공동체라디오까지 "
            "들어갑니다.",
            warn,
        ],
        "updated": ymd,
    })

    # ---- m-0029 매체별 방송사업매출액 ---------------------------
    tot = [jo(v) for v in t["방송사업매출액"]]
    peak = max(range(len(yrs)), key=lambda i: t["방송사업매출액"][i])
    out.append({
        "slide": "m-0029", "category": "미디어와 저널리즘",
        "title": "매체별 방송사업매출액",
        "labels": labels,
        "series": ([tot] + [[jo(v) for v in S[k]["방송사업매출액"]]
                            for k, _, _ in MEDIA]),
        "seriesNames": (["전체."] + [n + "." for _, n, _ in MEDIA]),
        "seriesColors": (["#333333"] + [c for _, _, c in MEDIA]),
        "unit": "조 원", "vizType": "line",
        "source": f"{base} 매체별 방송사업매출액. 단위: 조 원.",
        "sourceUrl": URL,
        "notes": [
            f"방송사업매출액 전체는 {yrs[peak]}년 {tot[peak]}조 원을 찍고 "
            f"{y1}년 {tot[-1]}조 원까지 세 해 연속 줄었습니다.",
            f"{y1}년 기준으로 방송채널사용사업(PP)이 "
            f"{jo(S['방송채널사용사업']['방송사업매출액'][-1])}조 원으로 "
            f"가장 크고 IPTV "
            f"{jo(S['IPTV']['방송사업매출액'][-1])}조 원, 지상파방송 "
            f"{jo(S['지상파방송']['방송사업매출액'][-1])}조 원 "
            f"순입니다.",
            f"열 해 동안 늘어난 것은 IPTV뿐입니다. "
            f"{jo(S['IPTV']['방송사업매출액'][0])}조 원에서 "
            f"{jo(S['IPTV']['방송사업매출액'][-1])}조 원이 됐습니다. "
            f"같은 기간 종합유선방송은 "
            f"{jo(S['종합유선방송']['방송사업매출액'][0])}조 원에서 "
            f"{jo(S['종합유선방송']['방송사업매출액'][-1])}조 원으로 "
            f"줄었습니다.",
            f"다섯 매체를 더해도 전체가 되지 않습니다. 지상파DMB, "
            f"중계유선방송, IPTV콘텐츠사업자가 빠져 있어서 {y1}년 기준 "
            f"{share:.1%} 입니다.",
            warn,
        ],
        "updated": ymd,
    })

    # ---- m-0030 유료방송 가입자 ---------------------------------
    allv = [man(v) for v in U["유료방송 전체"]]
    speak = max(range(len(yrs)), key=lambda i: U["유료방송 전체"][i])
    out.append({
        "slide": "m-0030", "category": "미디어와 저널리즘",
        "title": "유료방송 가입자",
        "labels": labels,
        "series": [[man(v) for v in U[k]] for k, _, _ in SUBS],
        "seriesNames": [n + "." for _, n, _ in SUBS],
        "seriesColors": [c for _, _, c in SUBS],
        "unit": "만 단자", "vizType": "line",
        "source": f"{base} 유료방송 가입자, 연말 기준. 단위: 만 단자.",
        "sourceUrl": URL,
        "notes": [
            f"유료방송 가입자는 {yrs[speak]}년 {allv[speak]:,}만 단자로 "
            f"정점을 찍고 {y1}년 {allv[-1]:,}만 단자로 줄었습니다. "
            f"처음으로 뒷걸음한 구간입니다.",
            f"종합유선방송은 {y0}년 {man(U['종합유선'][0]):,}만에서 {y1}년 "
            f"{man(U['종합유선'][-1]):,}만으로 "
            f"{man(U['종합유선'][0]) - man(U['종합유선'][-1]):,.0f}만 "
            f"단자가 빠졌습니다. 한 해도 늘지 않았습니다.",
            f"IPTV도 증가세가 거의 멈췄습니다. 2016년부터 2022년까지는 "
            f"해마다 100만 단자 넘게 늘었는데 {y1}년에는 "
            f"{man(U['IPTV'][-1]) - man(U['IPTV'][-2]):,.1f}만 "
            f"단자 느는 데 그쳤습니다.",
            "가입자가 아니라 단자 기준입니다. 한 집에서 셋톱박스를 둘 "
            "쓰면 둘로 셉니다. 과학기술정보통신부 '유료방송사업 가입자 수 "
            "검증에 관한 고시' 기준입니다.",
            "넷플릭스나 티빙 같은 OTT는 유료방송이 아니라서 들어가지 "
            "않습니다. 이 숫자가 줄었다고 영상을 덜 본다는 뜻은 "
            "아닙니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0031 매체별 광고매출액 -------------------------------
    AD = [m for m in MEDIA if m[0] != "IPTV"]
    tad = [eok(v) for v in ter["광고매출액"]]
    pad = [eok(v) for v in S["방송채널사용사업"]["광고매출액"]]
    out.append({
        "slide": "m-0031", "category": "미디어와 저널리즘",
        "title": "매체별 방송 광고매출액",
        "labels": labels,
        "series": [[eok(v) for v in S[k]["광고매출액"]] for k, _, _ in AD],
        "seriesNames": [n + "." for _, n, _ in AD],
        "seriesColors": [c for _, _, c in AD],
        "unit": "억 원", "vizType": "line",
        "source": f"{base} 매체별 광고매출액. 단위: 억 원.",
        "sourceUrl": URL,
        "notes": [
            f"{y1}년 광고매출은 방송채널사용사업(PP) {pad[-1]:,}억 원, "
            f"지상파방송 {tad[-1]:,}억 원, 종합유선방송 "
            f"{eok(S['종합유선방송']['광고매출액'][-1]):,}억 원, "
            f"위성방송 {eok(S['위성방송']['광고매출액'][-1]):,}억 원 "
            f"입니다.",
            f"PP 광고는 2021년 {max(pad):,}억 원을 찍고 네 해 연속 "
            f"줄었습니다. 지상파는 2016년부터 거의 내내 줄어 "
            f"{(1 - tad[-1] / tad[0]) * 100:.0f}% 가 빠졌습니다.",
            "IPTV는 광고매출을 따로 집계하지 않아 뺐습니다.",
            "방송 광고만입니다. 협찬은 들어가지 않습니다. 지상파 협찬은 "
            f"{y1}년 {eok(ter['협찬매출액'][-1]):,}억 원으로 광고의 "
            f"{eok(ter['협찬매출액'][-1]) / tad[-1] * 100:.0f}% 에 "
            f"이릅니다.",
            "온라인 광고와는 견줄 수 없는 범위입니다. 이 표에는 방송사업자가 "
            "신고한 방송 광고만 들어갑니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} "
              f"{len(it['labels'])}점 {it['vizType']} ({it['unit']})")
        for n, s in zip(it["seriesNames"], it["series"]):
            vv = [x for x in s if x is not None]
            print(f"    {n:22s} {vv[0]:>10,} -> {vv[-1]:>10,}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man_ = json.load(open(mp, encoding="utf-8"))
    items = man_["items"]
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
        json.dump(man_, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

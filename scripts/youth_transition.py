#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""청년층 노동시장 이행기(m-0059 ~ m-0062).

  python3 scripts/youth_transition.py --fetch   # 보도자료 PDF 를 받는다
  python3 scripts/youth_transition.py           # 미리보기
  python3 scripts/youth_transition.py --apply

출처.
  국가데이터처 「2017~2024년 소득이동통계 청년층 노동시장 이행기 분석
  결과」(2026년 12월 21일). 행정자료 기반 소득이동통계와 취업활동
  통계등록부를 이어 붙여, 2017년에 만 22~39세였던 청년의 20% 표본을
  2024년까지 여덟 해 동안 같은 사람으로 따라간 종단면 분석이다.

  보도자료 본문의 그림은 그림 파일이라 글자가 없다. 숫자는 뒤쪽
  통계표에만 있다. 그 표를 읽는다.

무엇을 담나.
  m-0059 여덟 해 뒤에도 미취업인 비율을 지역이동형태별로.
  m-0060 미취업 탈출률과 취업 이탈률의 2018~2024년 추이.
  m-0061 미취업 상태가 해마다 얼마나 남는지(1~8년), 남녀로 나눠.
  m-0062 고소득계층과 양질의 일자리계층 진입률을 지역이동형태별로.

표를 어떻게 읽나.
  통계표는 지표마다 두 장이다. 앞장이 지역별(전국과 5극), 뒷장이
  지역이동형태별(합계와 여섯 형태)이고, 각각 전체와 남자와 여자가
  차례로 쌓여 있다. 줄에 붙은 이름이 두 줄로 쪼개져 있어서 이름으로
  찾지 않고 숫자 줄의 차례로 읽는다. 대신 줄 수를 못 박아 둔다.
  지역별은 3×6=18줄, 지역이동형태별은 3×7=21줄이다.

검산.
  같은 지표의 지역별 표 '전국' 줄과 지역이동형태별 표 '합계(전국)'
  줄은 같은 값이어야 한다. 세 성별 모두 맞는지 본다. 지속률 표는
  첫 칸이 모두 100.0 이어야 한다. 하나라도 어긋나면 멈춘다.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "mods")
KST = datetime.timezone(datetime.timedelta(hours=9))

BOARD = "https://mods.go.kr/board.es?mid=a10301010000&bid=0067&act=list&nPage=1"
VIEW = "https://mods.go.kr/board.es?mid=a10301010000&bid=0067&act=view&list_no=%s"
DOWN = "https://mods.go.kr/boardDownload.es?bid=0067&list_no=%s&seq=%s"
KEY = "청년층 노동시장 이행기"
PDF = os.path.join(CACHE, "youth_transition.pdf")
TXT = os.path.join(CACHE, "youth_transition.txt")
SRC_URL = "https://mods.go.kr/board.es?mid=a10301010000&bid=0067"

SEX = ["전체", "남자", "여자"]
# 여덟 해를 따라가는 지속률 표에는 이동경험자 두 칸이 더 있다. 한 해
# 간격으로 보는 탈출률과 진입률 표에는 그 두 칸이 없다(여덟 해 동안의
# 경로로 정의한 묶음이라 한 해짜리 비교에는 쓸 수 없다).
MOVE8 = ["전국 합계", "수도권 비이동자", "비수도권 비이동자",
         "수도권에 머문 이동경험자", "비수도권에 머문 이동경험자",
         "비수도권에서 수도권으로", "수도권에서 비수도권으로"]
MOVE1 = ["전국 합계", "수도권 비이동자", "비수도권 비이동자",
         "비수도권에서 수도권으로", "수도권에서 비수도권으로"]
COL3 = ["#5f5f5f", "#2a5ca8", "#c87d3f"]


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=240) as r:
        return r.read()


def fetch():
    os.makedirs(CACHE, exist_ok=True)
    html = get(BOARD).decode("utf-8", "replace")
    for no in dict.fromkeys(re.findall(r"list_no=(\d+)", html)):
        page = get(VIEW % no).decode("utf-8", "replace")
        if KEY not in page:
            continue
        for seq in re.findall(r"boardDownload\.es\?bid=0067&list_no=%s&seq=(\d+)"
                              % no, page):
            blob = get(DOWN % (no, seq))
            if blob.startswith(b"%PDF"):
                with open(PDF, "wb") as fh:
                    fh.write(blob)
                if os.path.exists(TXT):
                    os.remove(TXT) if os.access(TXT, os.W_OK) else None
                print(f"    보도자료 {no}번 글에서 PDF 를 받았다 "
                      f"({len(blob) / 1e6:.1f}MB)")
                return True
    print("    목록에서 해당 보도자료를 찾지 못했다")
    return False


def text():
    if not os.path.exists(PDF):
        return None
    if not os.path.exists(TXT):
        subprocess.run(["pdftotext", "-layout", PDF, TXT],
                       check=True, capture_output=True)
    return open(TXT, encoding="utf-8").read()


ANY_TAG = re.compile(r"\s*\d-\d\.\s")


def blocks(raw, tag):
    """'1-1.' 같은 꼬리표가 붙은 표 두 장을 차례로 돌려준다.

    표가 어디서 끝나는지는 다음 표의 머리글이 알려 준다. 자기 꼬리표만
    보고 끊으면 마지막 표가 파일 끝까지 늘어나 남의 표까지 삼킨다.
    """
    lines = raw.split("\n")
    allh = [i for i, l in enumerate(lines)
            if ANY_TAG.match(l) and "·" not in l]
    heads = [i for i in allh
             if re.match(r"\s*%s\s" % re.escape(tag), lines[i])]
    out = []
    for i in heads:
        nxt = [j for j in allh if j > i]
        end = nxt[0] if nxt else len(lines)
        rows = []
        for l in lines[i:end]:
            nums = re.findall(r"-?\d+\.\d", l)
            if len(nums) >= 13:
                rows.append([float(x) for x in nums])
        if rows:
            out.append(rows)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    if a.fetch:
        fetch()
    raw = text()
    if not raw:
        print("  PDF 가 없다. --fetch 로 먼저 받는다")
        return 2

    T = {}
    for tag, nreg, nmov in (("1-1.", 18, 21), ("1-2.", 18, 15),
                            ("1-3.", 18, 15), ("3-1.", 18, 15),
                            ("3-2.", 18, 15)):
        bs = blocks(raw, tag)
        if len(bs) < 2:
            print(f"  {tag} 표를 두 장 찾지 못했다({len(bs)}장)")
            return 1
        reg, mov = bs[0], bs[1]
        if len(reg) != nreg or len(mov) != nmov:
            print(f"  검산 실패: {tag} 줄 수가 {len(reg)}/{len(mov)} 이다 "
                  f"({nreg}/{nmov} 이어야 한다)")
            return 1
        T[tag] = (reg, mov)
    print(f"    다섯 표를 읽었다: {', '.join(sorted(T))}")

    # ---- 검산 1. 지역별 '전국' 과 이동형태별 '합계' 가 같은가 -----
    off = []
    for tag, (reg, mov) in T.items():
        step = len(mov) // 3
        for s in range(3):
            if reg[s * 6][:7] != mov[s * step][:7]:
                off.append((tag, SEX[s]))
    if off:
        print(f"  검산 실패: 두 표의 전국 줄이 다르다 {off[:4]}")
        return 1
    print("    검산 통과: 다섯 표 모두 지역별 전국 줄과 "
          "이동형태별 합계 줄이 세 성별에서 같다")

    # ---- 검산 2. 지속률 표의 첫 칸이 100 인가 --------------------
    bad = [(t, r[0]) for t in ("1-1.",) for r in T[t][0] + T[t][1]
           if abs(r[0] - 100.0) > 0.05]
    if bad:
        print(f"  검산 실패: 지속률 첫 칸이 100 이 아닌 줄 {bad[:3]}")
        return 1
    print("    검산 통과: 지속률 표 서른아홉 줄의 첫 칸이 모두 100.0 이다")

    out = []

    # ---- m-0059 이동형태별 여덟 해 지속률 ------------------------
    mov = T["1-1."][1]
    ser = [[mov[s * 7 + i][7] for i in range(7)] for s in range(3)]
    hi = max(range(7), key=lambda i: ser[0][i])
    lo = min(range(7), key=lambda i: ser[0][i])
    MOVE = MOVE8
    out.append({
        "slide": "m-0059", "category": "노동",
        "title": "여덟 해 뒤에도 일자리가 없는 청년",
        "labels": MOVE, "series": ser,
        "seriesNames": [s + "." for s in SEX], "seriesColors": COL3,
        "unit": "%", "vizType": "bar", "yMin": 0,
        "source": ("국가데이터처 「2017~2024년 소득이동통계 청년층 "
                   "노동시장 이행기 분석 결과」(2026년 12월 21일). "
                   "2017년 등록미취업 청년(만 22~39세) 가운데 2024년까지 "
                   "여덟 해 내내 등록미취업이었던 비율. 단위: %."),
        "sourceUrl": SRC_URL,
        "notes": [
            f"2017년에 일자리가 없던 청년 가운데 {ser[0][0]:.1f}%는 여덟 "
            f"해가 지난 2024년까지도 일자리가 없었습니다. 이때 나이는 "
            f"29~46세가 됩니다.",
            f"가장 높은 칸은 {MOVE[hi]}로 {ser[0][hi]:.1f}%이고 가장 낮은 "
            f"칸은 {MOVE[lo]}로 {ser[0][lo]:.1f}%입니다. "
            f"{ser[0][hi] / ser[0][lo]:.1f}배 차이입니다.",
            f"여자가 모든 칸에서 남자보다 높습니다. 전국으로 보면 남자 "
            f"{ser[1][0]:.1f}%, 여자 {ser[2][0]:.1f}%입니다.",
            "옮긴 사람이 낮게 나오는 것을 '옮기면 취업이 된다'로 읽으면 "
            "안 됩니다. 일자리를 얻었기 때문에 옮긴 쪽이 많습니다. "
            "원인과 결과가 뒤섞여 있습니다.",
            "국세청 기록에 한 해 동안 노동 관련 소득이 한 푼도 없으면 "
            "등록미취업자로 셉니다. 한 달만 소득이 있어도 취업자가 되고, "
            "경제활동인구조사의 실업자나 비경제활동인구와는 다릅니다.",
            "전체 청년의 20% 표본을 여덟 해 동안 같은 사람으로 "
            "따라갔습니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0060 탈출률과 이탈률 추이 ------------------------------
    esc = T["1-2."][0][0][:7]
    exi = T["1-3."][0][0][:7]
    yl = [f"{y}" for y in range(2018, 2025)]
    out.append({
        "slide": "m-0060", "category": "노동",
        "title": "청년 미취업 탈출률과 취업 이탈률",
        "labels": yl, "series": [esc, exi],
        "seriesNames": ["미취업 탈출률.", "취업 이탈률."],
        "seriesColors": ["#2a5ca8", "#c0322f"],
        "unit": "%", "vizType": "line", "yMin": 0,
        "source": ("국가데이터처 「2017~2024년 소득이동통계 청년층 "
                   "노동시장 이행기 분석 결과」(2026년 12월 21일). "
                   "전국, 만 22~39세. 탈출률은 전해 등록미취업 청년 가운데 "
                   "이듬해 등록취업자가 된 비율, 이탈률은 전해 등록취업 "
                   "청년 가운데 이듬해 등록미취업자가 된 비율. 단위: %."),
        "sourceUrl": SRC_URL,
        "notes": [
            f"미취업에서 빠져나오는 비율은 {yl[0]}년 {esc[0]:.1f}%에서 "
            f"{yl[-1]}년 {esc[-1]:.1f}%가 됐습니다. 취업 상태에서 "
            f"떨어져 나가는 비율은 {exi[0]:.1f}%에서 {exi[-1]:.1f}%로 "
            f"내려왔습니다.",
            f"탈출률은 {yl[esc.index(max(esc))]}년 {max(esc):.1f}%가 "
            f"가장 높았고 그 뒤로 조금 내려왔습니다.",
            "두 선의 뜻이 다릅니다. 탈출률은 미취업 청년을 100으로 놓고 "
            "세고, 이탈률은 취업 청년을 100으로 놓고 셉니다. 분모가 "
            "달라서 높낮이를 곧바로 견주면 안 됩니다.",
            "같은 사람을 한 해 간격으로 따라가 상태가 바뀌었는지 본 "
            "값입니다. 그해 취업자 수의 증감과는 다릅니다.",
            "국세청 기록에 노동 관련 소득이 한 해 동안 한 푼도 없으면 "
            "등록미취업자입니다. 한 달만 소득이 있어도 취업자가 됩니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0061 지속 곡선 ----------------------------------------
    reg = T["1-1."][0]
    cur = [reg[s * 6][:8] for s in range(3)]
    out.append({
        "slide": "m-0061", "category": "노동",
        "title": "청년 미취업이 얼마나 이어지나",
        "labels": [f"{i}년" for i in range(1, 9)], "series": cur,
        "seriesNames": [s + "." for s in SEX], "seriesColors": COL3,
        "unit": "%", "vizType": "line", "yMin": 0,
        "source": ("국가데이터처 「2017~2024년 소득이동통계 청년층 "
                   "노동시장 이행기 분석 결과」(2026년 12월 21일). "
                   "2017년 등록미취업 청년(만 22~39세)을 100으로 놓고 "
                   "해마다 남아 있는 비율. 전국. 단위: %."),
        "sourceUrl": SRC_URL,
        "notes": [
            f"2017년에 일자리가 없던 청년을 100으로 놓으면 이듬해에 "
            f"{cur[0][1]:.1f}%가 남고 여덟 해 뒤에 {cur[0][7]:.1f}%가 "
            f"남습니다.",
            f"첫해에 가장 많이 빠져나가고 그 뒤로는 더디게 줄어듭니다. "
            f"다섯 해째에 {cur[0][4]:.1f}%, 여덟 해째에 {cur[0][7]:.1f}% "
            f"입니다.",
            f"남녀 격차가 해마다 벌어집니다. 둘째 해에 남자 "
            f"{cur[1][1]:.1f}%와 여자 {cur[2][1]:.1f}%로 "
            f"{cur[2][1] - cur[1][1]:.1f}%포인트 차이였던 것이 여덟 해째 "
            f"남자 {cur[1][7]:.1f}%와 여자 {cur[2][7]:.1f}%가 됩니다.",
            "한 번 빠져나갔다가 다시 미취업이 된 사람은 빠집니다. 여덟 "
            "해 내내 한 번도 소득이 없던 사람만 남깁니다.",
            "국세청 기록에 노동 관련 소득이 한 해 동안 한 푼도 없으면 "
            "등록미취업자입니다.",
        ],
        "updated": ymd,
    })

    # ---- m-0062 진입률 -------------------------------------------
    inc = [T["3-1."][1][i][6] for i in range(5)]
    qual = [T["3-2."][1][i][6] for i in range(5)]
    ih = max(range(5), key=lambda i: inc[i])
    qh = max(range(5), key=lambda i: qual[i])
    out.append({
        "slide": "m-0062", "category": "노동",
        "title": "청년의 고소득과 양질의 일자리 진입률",
        "labels": MOVE1, "series": [inc, qual],
        "seriesNames": ["고소득계층 진입률.", "양질의 일자리계층 진입률."],
        "seriesColors": ["#2a5ca8", "#e0a63c"],
        "unit": "%", "vizType": "bar", "yMin": 0,
        "source": ("국가데이터처 「2017~2024년 소득이동통계 청년층 "
                   "노동시장 이행기 분석 결과」(2026년 12월 21일). "
                   "2023년에서 2024년 사이. 고소득은 그해 중위소득의 "
                   "1.5배를 넘는 등록취업자, 양질의 일자리는 고용이 "
                   "안정적이면서 고소득인 등록취업자. 단위: %."),
        "sourceUrl": SRC_URL,
        "notes": [
            f"2023년에 고소득이 아니던 청년 가운데 {inc[0]:.1f}%가 "
            f"2024년에 고소득계층으로 올라섰습니다. 양질의 일자리계층 "
            f"진입률은 {qual[0]:.1f}%입니다.",
            f"고소득 진입률이 가장 높은 칸은 {MOVE1[ih]}로 "
            f"{inc[ih]:.1f}%입니다. 양질의 일자리는 {MOVE1[qh]}가 "
            f"{qual[qh]:.1f}%로 가장 높습니다.",
            "일자리가 없던 청년에게 불리하게 나오는 지표와 방향이 "
            "엇갈립니다. 미취업에서 빠져나오기는 수도권으로 옮긴 쪽이 "
            "쉬웠지만, 이미 일하는 사람이 소득을 끌어올리는 데는 "
            "수도권을 떠난 쪽이 앞섰습니다.",
            "고소득은 그해 중위소득의 1.5배를 넘는 경우이고, 양질의 "
            "일자리는 여기에 고용 안정성까지 갖춘 경우입니다. 상시직이나 "
            "노무제공자가 아닌 자영업자를 안정적으로 봅니다.",
            "한 해 사이의 이동입니다. 2023년을 기준으로 지역을 "
            "갈랐습니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점")
        for n, s in zip(it["seriesNames"], it["series"]):
            print(f"    {n:26s} " +
                  "  ".join(f"{v:5.1f}" for v in s))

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
    raise SystemExit(main())

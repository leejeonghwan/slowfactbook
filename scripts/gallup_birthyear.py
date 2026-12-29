#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""출생 연도별 주관적 정치 성향(m-0057, m-0058).

  python3 scripts/gallup_birthyear.py --fetch   # 연간 통합 PDF 를 받는다
  python3 scripts/gallup_birthyear.py           # 미리보기
  python3 scripts/gallup_birthyear.py --apply

출처.
  한국갤럽 데일리 오피니언 연간 통합호다. 해마다 12월 말에 나오고
  그 해 조사에 참여한 사람 전부를 출생 연도 한 해 단위로 다시 묶어
  대통령 직무 평가와 정당 지지도와 주관적 정치 성향을 싣는다. 2025년
  통합호는 3만 8069명이 표본이다. 한 해 치를 다 모았기 때문에 한 살
  단위로 쪼개도 사례수가 수백 명씩 된다. 주간 조사로는 할 수 없는
  집계다.

  https://www.gallup.co.kr/dir/GallupKoreaDaily/
  GallupKoreaDailyOpinion_Monthly_YYYY12.pdf

무엇을 담나.
  m-0057 출생 연도별로 '보수'라고 답한 비율에서 '진보'라고 답한 비율을
         뺀 값이다. 양수면 그 해에 태어난 사람들 가운데 보수가 많다는
         뜻이다. 조사 연도마다 선을 하나씩 그려 같은 세대가 해마다 어디로
         움직였는지 본다.
  m-0058 그 해 19~29세에 해당하는 출생 연도들의 평균이다. 20대라는
         묶음이 해마다 한 살씩 밀려 나가는 것을 반영한다.
  m-0063 m-0057 과 같은 값을 축만 바꿔 그린 것이다. 출생 연도를 세로로
         세우고 순지수를 가로로 눕혀, 보수 우위면 오른쪽으로 진보 우위면
         왼쪽으로 뻗게 했다. 가장 최근 조사 한 해만 그린다. 선으로 겹쳐
         보면 해마다의 움직임이 보이고, 이렇게 누이면 한 해 안에서 세대가
         갈리는 자리가 보인다.

표를 어떻게 읽나.
  해마다 표의 생김새가 다르다. 2020년에는 성향 칸이 보수와 중도와 진보
  셋이었고, 2021~2023년에는 유보가 따로 떨어져 넷이 됐고, 2024년부터는
  중도와 유보를 합쳐 다시 셋이 됐다. 그래서 칸 위치를 못 박지 않는다.
  2021년부터는 표에 보수에서 진보를 뺀 Net Score 가 함께 적혀 있으므로,
  세 칸으로 읽은 값과 네 칸으로 읽은 값 가운데 Net 과 맞아떨어지는 쪽을
  고른다. 표가 또 바뀌어도 Net 이 있는 한 따라간다. Net 이 없는 2020년만
  세 칸으로 읽는다.

  남성과 여성을 따로 집계한 표가 뒤에 또 나온다. 제목에 [남성], [여성]이
  붙어 있어서 건너뛴다. 순지수 분포도도 건너뛴다.

검산.
  출생 연도와 나이를 더하면 조사 연도가 되는지 한 줄씩 본다. 어긋나면
  그 줄을 버린다. 보수와 진보가 모두 0~100 안인지도 본다.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "gallup")
KST = datetime.timezone(datetime.timedelta(hours=9))

PDF = ("https://www.gallup.co.kr/dir/GallupKoreaDaily/"
       "GallupKoreaDailyOpinion_Monthly_%d12.pdf")
HOME = "https://www.gallup.co.kr/gallupdb/report.asp"
FIRST = 2020

# '80세+' 는 세 뒤에 공백이 아니라 + 가 온다. 이걸 놓치면 그 줄이
# 두 기록을 한 덩어리로 읽어 왼쪽 나이 칸에 80세 이상 값이 들어간다.
AGE = re.compile(r"(\d{1,2})세\+?\s")
NET_YEAR = re.compile(r"(-?\d{1,3})\s+((?:19|20)\d{2})\s")
BARE_YEAR = re.compile(r"(?<![\d,])((?:19|20)\d{2})(?![\d%])")

# 조사 연도별 선 색. 오래된 해일수록 연하고 가장 최근 해만 빨강으로
# 세워 놓는다. 해가 늘어도 회색이 고르게 벌어지도록 그때그때 만든다.
def tones(n):
    if n <= 1:
        return ["#c0322f"]
    lo, hi = 0xd8, 0x3c                      # 연한 회색에서 짙은 회색으로
    out = []
    for i in range(n - 1):
        v = round(lo + (hi - lo) * i / max(n - 2, 1))
        out.append("#%02x%02x%02x" % (v, v, v))
    return out + ["#c0322f"]


def years_available():
    now = datetime.datetime.now(KST)
    last = now.year if now.month == 12 else now.year - 1
    return list(range(FIRST, last + 1))


def fetch(year):
    os.makedirs(CACHE, exist_ok=True)
    pdf = os.path.join(CACHE, "annual_%d.pdf" % year)
    if not os.path.exists(pdf):
        req = urllib.request.Request(
            PDF % year, headers={"User-Agent": "Mozilla/5.0 slowfactbook"})
        with urllib.request.urlopen(req, timeout=240) as r:
            blob = r.read()
        if not blob.startswith(b"%PDF"):
            return None
        with open(pdf, "wb") as fh:
            fh.write(blob)
    return pdf


def text_of(year):
    pdf = os.path.join(CACHE, "annual_%d.pdf" % year)
    txt = os.path.join(CACHE, "annual_%d.txt" % year)
    if not os.path.exists(pdf):
        return None
    if not os.path.exists(txt):
        subprocess.run(["pdftotext", "-layout", pdf, txt],
                       check=True, capture_output=True)
    return open(txt, encoding="utf-8").read()


def parse(year, raw):
    """{출생연도: (보수, 진보)}"""
    out, skip, picked = {}, False, []
    for line in raw.split("\n"):
        if "●" in line and "세별" in line:
            skip = ("[남성]" in line or "[여성]" in line or "순지수" in line)
            continue
        if skip or "세" not in line:
            continue
        # 2020년과 2021년 표는 두 쪽을 한 줄에 나란히 찍는다. 나이가
        # 나오는 자리마다 끊어서 한 줄에 든 두 행을 따로 읽는다.
        pos = [m.start() for m in AGE.finditer(line)]
        for i, p in enumerate(pos):
            seg = line[p:(pos[i + 1] if i + 1 < len(pos) else len(line))]
            m = AGE.match(seg)
            if not m:
                continue
            age = int(m.group(1))
            if not 18 <= age <= 90:
                continue
            pc = [int(x) for x in re.findall(r"(\d{1,3})%", seg)]
            if len(pc) < 3:
                continue
            born, net = None, None
            mm = NET_YEAR.search(seg)
            if mm and abs((year - age) - int(mm.group(2))) <= 1:
                net, born = int(mm.group(1)), int(mm.group(2))
            else:
                ys = [int(y) for y in BARE_YEAR.findall(seg)
                      if abs((year - age) - int(y)) <= 1]
                if ys:
                    born = ys[-1]
            if born is None:
                continue
            three = (pc[-3], pc[-1])
            four = (pc[-4], pc[-2]) if len(pc) >= 4 else None
            if net is None:
                pick, how = three, 3
            elif three[0] - three[1] == net:
                pick, how = three, 3
            elif four and four[0] - four[1] == net:
                pick, how = four, 4
            else:
                continue
            if not (0 <= pick[0] <= 100 and 0 <= pick[1] <= 100):
                continue
            out[born] = pick
            picked.append(how)
    return out, picked


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    yrs = years_available()
    if a.fetch:
        for y in yrs:
            if fetch(y):
                print(f"    {y}년 통합호 받음")
            else:
                print(f"    {y}년 통합호 없음(아직 안 나왔거나 주소가 바뀜)")

    data, used = {}, {}
    for y in yrs:
        raw = text_of(y)
        if not raw:
            continue
        d, how = parse(y, raw)
        if len(d) < 30:
            print(f"  {y}년 표에서 {len(d)}줄밖에 읽지 못했다 — 건너뛴다")
            continue
        data[y] = d
        used[y] = (len(d), sorted(set(how)))
    if len(data) < 2:
        print("  읽은 해가 둘이 안 된다. --fetch 로 PDF 를 먼저 받는다")
        return 2

    for y in sorted(data):
        n, how = used[y]
        k = sorted(data[y])
        print(f"    {y}년 통합: {n}개 출생 연도({k[0]}~{k[-1]}), "
              f"성향 칸 {'/'.join(str(h) for h in how)}개 짜리")

    # ---- 검산 1. 해마다 읽은 줄이 충분한가 ----------------------
    thin = [y for y in data if len(data[y]) < 50]
    if thin:
        print(f"  검산 실패: 읽은 줄이 쉰 개가 안 되는 해 {thin}")
        return 1
    print(f"    검산 통과: {len(data)}해 모두 쉰 개 넘는 출생 연도를 읽었다")

    # ---- 검산 2. 겹치는 구간에서 값이 튀지 않는가 ----------------
    ys = sorted(data)
    jump = []
    for i in range(1, len(ys)):
        a0, b0 = data[ys[i - 1]], data[ys[i]]
        for born in set(a0) & set(b0):
            d = (b0[born][0] - b0[born][1]) - (a0[born][0] - a0[born][1])
            if abs(d) > 45:
                jump.append((born, ys[i - 1], ys[i], d))
    if jump:
        print(f"  검산 실패: 한 해 만에 45%포인트 넘게 움직인 자리 "
              f"{len(jump)}군데 {jump[:3]}")
        return 1
    print("    검산 통과: 이웃한 두 해 사이에 45%포인트 넘게 튄 자리가 없다")

    # 한 해 안에서 이웃한 출생 연도끼리도 완만하게 움직인다. 양옆 모두와
    # 25%포인트 넘게, 그것도 같은 쪽으로 벌어진 칸은 읽기를 잘못한
    # 자리다. '80세+' 를 못 잡아 옆 기록을 집어 오던 버그가 이렇게 났다.
    spike = []
    for y in ys:
        dd = data[y]
        bs = sorted(dd)
        for i in range(1, len(bs) - 1):
            lo, mid, hi = (dd[bs[i - 1]][0] - dd[bs[i - 1]][1],
                           dd[bs[i]][0] - dd[bs[i]][1],
                           dd[bs[i + 1]][0] - dd[bs[i + 1]][1])
            if ((mid - lo > 25 and mid - hi > 25)
                    or (lo - mid > 25 and hi - mid > 25)):
                spike.append((y, bs[i], lo, mid, hi))
    if spike:
        print(f"  검산 실패: 양옆과 25%포인트 넘게 어긋난 칸 "
              f"{len(spike)}개 {spike[:3]}")
        return 1
    print("    검산 통과: 한 해 안에서 양옆과 크게 어긋난 출생 연도가 없다")

    # ---- 차트 1. 출생 연도별 순지수 ------------------------------
    lo = max(min(data[y]) for y in ys)
    hi = min(max(data[y]) for y in ys)
    labels = [str(b) for b in range(lo, hi + 1)]
    ser = [[(data[y][b][0] - data[y][b][1]) if b in data[y] else None
            for b in range(lo, hi + 1)] for y in ys]
    last = ys[-1]
    d_last = data[last]
    flip = [b for b in range(lo, hi + 1)
            if b in d_last and b - 1 in d_last
            and (d_last[b - 1][0] - d_last[b - 1][1]) <= 0
            < (d_last[b][0] - d_last[b][1])]
    top = max((b for b in d_last), key=lambda b: d_last[b][0] - d_last[b][1])

    one = {
        "slide": "m-0057", "category": "정치와 선거",
        "title": "출생 연도별 보수와 진보",
        "labels": labels, "series": ser,
        "seriesNames": [f"{y}년 조사." for y in ys],
        "seriesColors": tones(len(ys)),
        "unit": "%포인트", "vizType": "line",
        "source": (f"한국갤럽 데일리 오피니언 연간 통합, 출생 연도 한 해 "
                   f"단위 주관적 정치 성향. '보수' 응답 비율에서 '진보' "
                   f"응답 비율을 뺀 값. {ys[0]}~{ys[-1]}년 조사. "
                   f"단위: %포인트."),
        "sourceUrl": HOME,
        "notes": [
            f"0보다 위는 그 해에 태어난 사람들 가운데 보수가 많다는 뜻이고 "
            f"아래는 진보가 많다는 뜻입니다. {last}년 조사에서 가장 높은 "
            f"곳은 {top}년생으로 {d_last[top][0] - d_last[top][1]}%포인트 "
            f"입니다.",
            f"{ys[0]}년 조사에서는 {max(b for b in data[ys[0]] if data[ys[0]][b][0] <= data[ys[0]][b][1])}년생까지, "
            f"그러니까 당시 20대부터 50대 중반까지 모든 나이에서 진보가 "
            f"보수보다 많았습니다.",
            (f"{last}년 조사에서 보수가 진보를 넘어서는 경계는 "
             f"{flip[-1]}년생입니다." if flip else
             f"{last}년 조사에서는 경계가 뚜렷하지 않습니다."),
            "한 살 단위로 쪼갠 집계라 한 해 치 조사를 모두 모아야 합니다. "
            "한국갤럽이 12월 말에 내는 연간 통합호에만 실립니다. "
            f"{last}년 통합호의 표본은 3만 8000명대입니다.",
            "'귀하의 정치적 성향은 어떻습니까'라고 묻고 보수, 중도, 진보 "
            "가운데 고르게 한 결과입니다. 스스로 붙인 이름표이지 정책 "
            "태도를 재서 매긴 값이 아닙니다. 같은 사람이 같은 생각을 "
            "유지해도 시대에 따라 다르게 답할 수 있습니다.",
            "같은 사람을 따라간 조사가 아닙니다. 해마다 다른 사람을 뽑아 "
            "묻고 출생 연도로 다시 묶은 것이라 세대의 변화와 표본의 "
            "흔들림이 섞여 있습니다.",
            "표의 생김새가 해마다 달라서, 표에 함께 적힌 순지수와 맞는 "
            "칸을 골라 읽도록 했습니다.",
        ],
        "updated": ymd,
    }

    # ---- 차트 2. 그 해 19~29세의 평균 ----------------------------
    avg = []
    for y in ys:
        born = [y - a for a in range(19, 30)]
        v = [data[y][b][0] - data[y][b][1] for b in born if b in data[y]]
        avg.append(round(sum(v) / len(v), 1) if v else None)
    two = {
        "slide": "m-0058", "category": "정치와 선거",
        "title": "20대의 보수와 진보",
        "labels": [str(y) for y in ys], "series": [avg],
        "seriesNames": ["보수에서 진보를 뺀 값."],
        "seriesColors": ["#5f5f5f"],
        "signColors": {"plus": "#c0322f", "minus": "#2a5ca8"},
        # 세로 막대로 세우면 0 을 넘나드는 것이 위아래로 보인다. 눕히면
        # 보수 우위가 오른쪽, 진보 우위가 왼쪽으로 뻗어 m-0063 과 읽는
        # 방향이 같아진다.
        "unit": "%포인트", "vizType": "bar",
        "source": (f"한국갤럽 데일리 오피니언 연간 통합, 출생 연도 한 해 "
                   f"단위 주관적 정치 성향. 그 해 19~29세에 해당하는 "
                   f"열한 개 출생 연도의 평균. {ys[0]}~{ys[-1]}년 조사. "
                   f"단위: %포인트."),
        "sourceUrl": HOME,
        "notes": [
            f"{ys[0]}년 {avg[0]:+.1f}%포인트에서 {ys[-1]}년 "
            f"{avg[-1]:+.1f}%포인트가 됐습니다. 오른쪽으로 뻗으면 보수가 "
            f"많다는 뜻이고 왼쪽으로 뻗으면 진보가 많다는 뜻입니다.",
            "20대라는 묶음은 해마다 한 살씩 밀려 나갑니다. 같은 사람들을 "
            "따라간 것이 아니라 그 해에 20대였던 사람들을 본 것입니다. "
            "출생 연도별로 보려면 함께 있는 차트를 봅니다.",
            "열한 개 출생 연도를 단순 평균했습니다. 출생 연도마다 인구가 "
            "달라서 인구로 가중하면 값이 조금 달라집니다.",
            "'귀하의 정치적 성향은 어떻습니까'라고 묻고 보수, 중도, 진보 "
            "가운데 고르게 한 결과입니다. 스스로 붙인 이름표입니다.",
        ],
        "updated": ymd,
    }

    # ---- 차트 3. 같은 값을 눕혀, 조사 연도마다 한 장씩 -----------
    # 한 해 안에서 세대가 갈리는 자리를 보는 차트라 해를 겹쳐 그리면
    # 읽을 수가 없다. 조사 연도마다 따로 그린다. m-0063 은 가장 최근
    # 해이고 번호가 이미 붙어 있어 그대로 쓴다.
    SLIDES = {2026: "m-0063", 2020: "m-0095", 2021: "m-0096",
              2022: "m-0097", 2023: "m-0098", 2024: "m-0099",
              2025: "m-0100"}
    bars = []
    for yr in ys:
        slide = SLIDES.get(yr)
        if not slide:
            print(f"  건너뜀: {yr}년에 붙일 슬라이드 번호가 없다")
            continue
        dl = data[yr]
        bl = sorted(dl)
        net = [dl[b][0] - dl[b][1] for b in bl]
        pos = [b for b, v in zip(bl, net) if v > 0]
        neg = [b for b, v in zip(bl, net) if v < 0]
        tip = max(zip(net, bl))
        dip = min(zip(net, bl))
        bars.append({
            "slide": slide, "category": "정치와 선거",
            "title": f"출생 연도별 보수와 진보({yr})",
            "labels": [str(x) for x in bl], "series": [net],
            "seriesNames": ["보수에서 진보를 뺀 값."],
            "seriesColors": ["#5f5f5f"],
            "signColors": {"plus": "#c0322f", "minus": "#2a5ca8"},
            "unit": "%포인트", "vizType": "bar",
            "source": (f"한국갤럽 데일리 오피니언 {yr}년 연간 통합, 출생 "
                       f"연도 한 해 단위 주관적 정치 성향. '보수' 응답 "
                       f"비율에서 '진보' 응답 비율을 뺀 값. 단위: %포인트."),
            "sourceUrl": HOME,
            "notes": [
                f"오른쪽으로 뻗으면 그 해에 태어난 사람들 가운데 보수가 "
                f"많다는 뜻이고 왼쪽으로 뻗으면 진보가 많다는 뜻입니다. "
                f"{yr}년 조사에서 {bl[0]}년생부터 {bl[-1]}년생까지 "
                f"{len(bl)}개 출생 연도를 한 줄씩 그렸습니다.",
                f"가장 오른쪽은 {tip[1]}년생으로 {tip[0]:+d}%포인트, 가장 "
                f"왼쪽은 {dip[1]}년생으로 {dip[0]:+d}%포인트입니다. "
                f"보수가 많은 출생 연도가 {len(pos)}개, 진보가 많은 출생 "
                f"연도가 {len(neg)}개입니다.",
                "조사 연도마다 한 장씩 있습니다. 해마다 어떻게 움직였는지는 "
                "선으로 겹쳐 그린 차트가 낫고, 한 해 안에서 세대가 갈리는 "
                "자리는 이쪽이 낫습니다.",
                "한 살 단위로 쪼갠 집계라 한 해 치 조사를 모두 모아야 "
                "합니다. 한국갤럽이 12월 말에 내는 연간 통합호에만 "
                "실립니다.",
                "'귀하의 정치적 성향은 어떻습니까'라고 묻고 보수, 중도, "
                "진보 가운데 고르게 한 결과입니다. 스스로 붙인 이름표이지 "
                "정책 태도를 재서 매긴 값이 아닙니다.",
                "같은 사람을 따라간 조사가 아닙니다. 해마다 다른 사람을 "
                "뽑아 묻고 출생 연도로 다시 묶은 것입니다.",
            ],
            "updated": ymd,
        })

    for it in [one, two] + bars:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점")
        if it["slide"] in SLIDES.values():
            v = it["series"][0]
            lb = it["labels"]
            t = max(zip(v, lb))
            d = min(zip(v, lb))
            print(f"    보수 우위 {sum(1 for x in v if x > 0)}개, 진보 "
                  f"우위 {sum(1 for x in v if x < 0)}개 | 최대 "
                  f"{t[1]}년생 {t[0]:+d}, 최소 {d[1]}년생 {d[0]:+d}")
        elif it["slide"] == "m-0058":
            for lb, v in zip(it["labels"], avg):
                print(f"    {lb}  {v:+.1f}")
        else:
            for nm, s in zip(it["seriesNames"], it["series"]):
                v = [x for x in s if x is not None]
                print(f"    {nm:12s} {min(v):+3d} ~ {max(v):+3d}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    for it in [one, two] + bars:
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
    print("-> data/manual.json 에 3장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한국갤럽 연간 통합호에서 더 뽑아내는 세 장(c0399, m-0092, m-0093).

  python3 scripts/gallup_annual_extra.py --fetch   # 연간 통합 PDF 를 받는다
  python3 scripts/gallup_annual_extra.py           # 미리보기
  python3 scripts/gallup_annual_extra.py --apply

무엇을 담나.
  c0399 역대 대통령 지지율. 원래 손으로 관리하던 차트인데 김영삼부터
        여덟 명뿐이었고 출처에 시점이 섞여 있었다. 연간 통합호 앞쪽의
        '역대 대통령 직무 수행 평가 1988-2026' 표에서 노태우까지 아홉
        명을 통째로 읽어 다시 세운다.
  m-0092 무당층 비율. 정당 지지도 월별 통합표 '전체' 줄의 마지막 칸이다.
        c2071 이 두 당만 그리는 까닭은 세 계열을 한 축에 놓으면 선이
        눌리기 때문이다. 그래서 따로 세운다.
  m-0093 지역별 대통령 지지율. 대통령 직무 수행 평가 월별 통합표의
        지역별 줄에서 '잘하고 있다' 비율을 읽는다.

어디까지 거슬러 가나.
  연간 통합호는 2019년치부터 올라와 있다. 그 앞은 주소가 비어 있어
  월별 두 장(m-0092, m-0093)은 2019년 1월부터다. 역대 대통령 표는
  한 장에 1988년부터 다 들어 있어 구간 제한이 없다.

표를 어떻게 읽나.
  대통령 평가 표는 한 줄에 두 달이 나란히 찍힌다. 지역 이름이 나오는
  자리마다 끊어 한 줄에 든 두 달을 따로 읽는다. 정당 지지도 표는 한
  장에 한 달이라 그냥 읽는다.

검산.
  역대 표는 긍정과 부정을 더해 100을 넘는 자리가 없는지 본다. 지역별은
  같은 달 전국 긍정률이 c0380(갤럽 월별 대통령 긍정률)과 맞는지 본다.
  무당층은 0~60% 안인지와 달이 끊기지 않는지 본다.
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

ANNUAL = ("https://www.gallup.co.kr/dir/GallupKoreaDaily/"
          "GallupKoreaDailyOpinion_Monthly_%d12.pdf")
HOME = "https://www.gallup.co.kr/gallupdb/report.asp"
FIRST = 2019

REGIONS = ["서울", "인천/경기", "강원", "대전/세종/충청",
           "광주/전라", "대구/경북", "부산/울산/경남", "제주"]
# 제주는 사례수가 적어 '-' 로 비는 달이 잦다. 차트에서는 뺀다.
SHOW = [r for r in REGIONS if r != "제주"]
RCOL = {"서울": "#2a5ca8", "인천/경기": "#6e91c4", "강원": "#7a9a4a",
        "대전/세종/충청": "#c87d3f", "광주/전라": "#1f5c8b",
        "대구/경북": "#c0322f", "부산/울산/경남": "#8a6fb0"}

MONTH_RE = re.compile(r"(\d{1,2})월\([^)]*\)\s*통합")
# 같은 권역을 달마다 '광주/전라' 로도 '전남광주/전북' 으로도 적는다.
# 한쪽만 찾으면 그 달이 통째로 빈다. 둘 다 받아 하나로 모은다.
ALIAS = {"전남광주/전북": "광주/전라", "광주/전남/전북": "광주/전라"}
REG_RE = re.compile(
    r"(서울|인천/경기|강원|대전/세종/충청|광주/전라|전남광주/전북|"
    r"광주/전남/전북|대구/경북|부산/울산/경남|제주)"
    r"[^\S\n]+[\d,]+[^\S\n]+[\d,]+[^\S\n]+(\d+)%")
TOT_RE = re.compile(r"전체[^\S\n]+[\d,]+[^\S\n]+[\d,]+[^\S\n]+(\d+)%")
PRES_RE = re.compile(r"(\d{1,2})대[^\S\n]*(\S+)[^\S\n]+긍정"
                     r"((?:[^\S\n]+(?:\d+|-)){1,20})")


def years():
    now = datetime.datetime.now(KST)
    last = now.year if now.month == 12 else now.year - 1
    return list(range(FIRST, last + 1))


def fetch(y):
    os.makedirs(CACHE, exist_ok=True)
    pdf = os.path.join(CACHE, "annual_%d.pdf" % y)
    if not os.path.exists(pdf):
        req = urllib.request.Request(
            ANNUAL % y, headers={"User-Agent": "Mozilla/5.0 slowfactbook"})
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                blob = r.read()
        except Exception:
            return None
        if not blob.startswith(b"%PDF") or len(blob) < 100_000:
            return None
        open(pdf, "wb").write(blob)
    return pdf


def text(y):
    pdf = os.path.join(CACHE, "annual_%d.pdf" % y)
    txt = os.path.join(CACHE, "annual_%d.txt" % y)
    if not os.path.exists(pdf):
        return None
    if not os.path.exists(txt):
        subprocess.run(["pdftotext", "-layout", pdf, txt],
                       check=True, capture_output=True)
    return open(txt, encoding="utf-8").read()


def seg_of(raw, section):
    """'월별 통합 교차집계표' 가운데 그 지표의 구간만 돌려준다."""
    lines = raw.split("\n")
    hits = [i for i, l in enumerate(lines) if "월별 통합 교차집계표" in l]
    for n, i in enumerate(hits):
        end = hits[n + 1] if n + 1 < len(hits) else len(lines)
        cand = lines[i:end]
        if section not in "\n".join(cand[:10]):
            continue
        if any(MONTH_RE.search(l) for l in cand):
            return cand
    return None


def months_of(seg, year):
    """머리글이 나올 때마다 그 아래 줄들을 묶어 (달 목록, 줄 목록) 으로."""
    heads = [i for i, l in enumerate(seg) if MONTH_RE.search(l)]
    out = []
    for n, h in enumerate(heads):
        mos = [int(x) for x in MONTH_RE.findall(seg[h])]
        blk = seg[h: heads[n + 1] if n + 1 < len(heads) else len(seg)]
        out.append((mos, blk))
    return out


def regions_of(raw, year):
    seg = seg_of(raw, "대통령 직무 수행 평가")
    if seg is None:
        return {}
    out = {}
    for mos, blk in months_of(seg, year):
        got, tot = {}, []
        for line in blk:
            for m in REG_RE.finditer(line):
                name = ALIAS.get(m.group(1), m.group(1))
                got.setdefault(name, []).append(int(m.group(2)))
            for m in TOT_RE.finditer(line):
                tot.append(int(m.group(1)))
        for col, mo in enumerate(mos):
            row = {r: v[col] for r, v in got.items() if len(v) > col}
            if len(row) >= len(SHOW):
                row["전체"] = tot[col] if len(tot) > col else None
                out["%d-%02d" % (year, mo)] = row
    return out


def noparty_of(raw, year):
    seg = seg_of(raw, "정당 지지도")
    if seg is None:
        return {}
    out = {}
    for mos, blk in months_of(seg, year):
        # 2022년 4월부터 이 표도 한 줄에 두 달이 나란히 찍힌다. '전체' 가
        # 나오는 자리마다 끊어야 달마다 마지막 칸(무당층)을 바로 집는다.
        pct = []
        for line in blk:
            pos = [m.start() for m in
                   re.finditer(r"전체[^\S\n]+[\d,]+[^\S\n]+[\d,]+[^\S\n]",
                               line)]
            for k, i in enumerate(pos):
                piece = line[i: pos[k + 1] if k + 1 < len(pos) else len(line)]
                v = re.findall(r"(\d+(?:\.\d+)?)%", piece)
                if v:
                    pct.append(float(v[-1]))
        for col, mo in enumerate(mos):
            if len(pct) > col:
                out["%d-%02d" % (year, mo)] = pct[col]
    return out


def presidents(raw):
    out = {}
    for m in PRES_RE.finditer(raw):
        name = m.group(2)
        vals = [None if x == "-" else int(x) for x in m.group(3).split()]
        out[name] = vals
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")

    ys = years()
    if a.fetch:
        for y in ys:
            print(f"    {y}년 통합호 {'받음' if fetch(y) else '없음'}")

    raws = {}
    for y in ys:
        r = text(y)
        if r:
            raws[y] = r
    if not raws:
        print("  읽을 PDF 가 없다. --fetch 로 먼저 받는다")
        return 2
    print(f"    연간 통합호 {min(raws)}~{max(raws)} {len(raws)}개")

    out_ov, out_man = {}, []

    # ---------------- c0399 역대 대통령 지지율 ----------------
    newest = raws[max(raws)]
    pres = presidents(newest)
    if len(pres) < 9:
        print(f"  검산 실패: 역대 표에서 {len(pres)}명만 읽었다 {list(pres)}")
        return 1
    # 부정 줄도 읽어 합이 100 을 넘지 않는지 본다
    neg = {}
    for m in re.finditer(r"(\d{1,2})대[^\S\n]*(\S+)[^\S\n]+긍정"
                         r"((?:[^\S\n]+(?:\d+|-)){1,20})[^\S\n]*\n"
                         r"[^\S\n]*\S+[^\S\n]+부정"
                         r"((?:[^\S\n]+(?:\d+|-)){1,20})", newest):
        neg[m.group(2)] = [None if x == "-" else int(x)
                           for x in m.group(4).split()]
    bad = []
    for n, v in pres.items():
        for i, x in enumerate(v):
            w = (neg.get(n) or [None] * 20)
            if x is not None and i < len(w) and w[i] is not None \
                    and x + w[i] > 100:
                bad.append((n, i + 1, x, w[i]))
    if bad:
        print(f"  검산 실패: 긍정과 부정의 합이 100 을 넘는 자리 {bad[:3]}")
        return 1
    print(f"    검산 통과: 역대 {len(pres)}명 모두 긍정과 부정의 합이 "
          f"100 을 넘지 않는다")

    order = ["노태우", "김영삼", "김대중", "노무현", "이명박",
             "박근혜", "문재인", "윤석열", "이재명"]
    order = [n for n in order if n in pres] + \
            [n for n in pres if n not in order]
    qs = [f"{y}년차 {q}분기" for y in range(1, 6) for q in range(1, 5)]
    series = [[(pres[n][i] if i < len(pres[n]) else None) for i in range(20)]
              for n in order]
    COL = {"노태우": "#b0b0b0", "김영삼": "#8a8a8a", "김대중": "#2a5ca8",
           "노무현": "#4a7ab8", "이명박": "#c0322f", "박근혜": "#d4716e",
           "문재인": "#1f5c8b", "윤석열": "#8a2a28", "이재명": "#e0a63c"}
    last = order[-1]
    lastv = [x for x in series[-1] if x is not None]
    out_ov["c0399"] = {
        "id": "c0399", "labels": qs, "series": series,
        "seriesNames": [n + "." for n in order],
        "seriesColors": [COL.get(n, "#9a9a9a") for n in order],
        "unit": "%", "vizType": "line", "yMin": 0,
        "source": ("한국갤럽 데일리 오피니언 연간 통합, 역대 대통령 직무 "
                   "수행 평가 긍정률. 가로축은 취임 뒤 분기다. 1988~2011년은 "
                   "분기 안 여러 조사의 중위수이고 2012년부터는 데일리 "
                   "오피니언 주간 조사의 분기 평균이다. 단위: %."),
        "sourceUrl": HOME,
        "notes": [
            f"{last} 대통령은 {len(lastv)}분기째이고 가장 최근 분기가 "
            f"{lastv[-1]}%입니다. 첫 분기는 {lastv[0]}%였습니다.",
            "재임 연차별 1분기 기준이 대통령마다 다릅니다. 13~18대는 2월 "
            "취임이라 1~3월, 19대와 20대는 5월 취임이라 4~6월, 21대는 6월 "
            "취임이라 7~9월이 1년차 1분기입니다.",
            "박근혜 대통령은 4년차 4분기 뒤 직무가 정지돼 선이 끊깁니다. "
            "그 분기 긍정률 12%는 10월 4주간 24%와 11~12월 6주간 5%가 "
            "섞인 값입니다. 윤석열 대통령도 3년차 3분기 뒤 끊깁니다.",
            "빈 분기는 그때 조사가 없었던 것입니다. 노태우 대통령 구간에 "
            "특히 많습니다.",
            "질문은 아홉 명 모두 같습니다. 2점 척도로 묻고 답하지 않으면 "
            "한 번 다시 묻습니다.",
        ],
        "updated": ymd,
    }

    # ---------------- m-0092 무당층 ----------------
    npy = {}
    for y, raw in raws.items():
        npy.update(noparty_of(raw, y))
    ms = sorted(npy)
    if len(ms) < 24:
        print(f"  검산 실패: 무당층을 {len(ms)}달밖에 읽지 못했다")
        return 1
    gaps = [m for i, m in enumerate(ms[1:], 1)
            if (int(ms[i][:4]) * 12 + int(ms[i][5:]))
            - (int(ms[i - 1][:4]) * 12 + int(ms[i - 1][5:])) != 1]
    if gaps:
        print(f"  검산 실패: 무당층 달이 끊긴 자리 {gaps[:4]}")
        return 1
    off = [(m, npy[m]) for m in ms if not 0 < npy[m] < 60]
    if off:
        print(f"  검산 실패: 무당층이 0~60% 밖인 달 {off[:3]}")
        return 1
    print(f"    검산 통과: 무당층 {ms[0]}~{ms[-1]} {len(ms)}달이 끊기지 "
          f"않고 모두 0~60% 안에 있다")
    nv = [npy[m] for m in ms]
    hi = max(range(len(ms)), key=lambda i: nv[i])
    lo = min(range(len(ms)), key=lambda i: nv[i])
    out_man.append({
        "slide": "m-0092", "category": "정치와 선거",
        "title": "무당층 비율",
        "labels": ms, "series": [nv],
        "seriesNames": ["지지하는 정당 없음."],
        "seriesColors": ["#9a9a9a"],
        "unit": "%", "vizType": "line", "yMin": 0,
        "source": ("한국갤럽 데일리 오피니언 월별 통합, 정당 지지도에서 "
                   "'지지하는 정당 없음'과 모름, 응답거절을 합한 비율. "
                   f"{ms[0]}~{ms[-1]}. 단위: %."),
        "sourceUrl": HOME,
        "notes": [
            f"{ms[-1]} 무당층은 {nv[-1]:.0f}%입니다. 읽은 구간에서 가장 "
            f"높았던 달은 {ms[hi]}의 {nv[hi]:.0f}%, 가장 낮았던 달은 "
            f"{ms[lo]}의 {nv[lo]:.0f}%입니다.",
            "'현재 지지하는 정당 없음'에 모름과 응답거절을 더한 값입니다. "
            "정치에 관심이 없는 사람만이 아니라 어느 당도 마음에 들지 "
            "않는 사람이 함께 들어 있습니다.",
            "두 당의 지지율을 그린 차트와 함께 봐야 합니다. 한 축에 "
            "세 계열을 놓으면 움직임이 눌려서 따로 그렸습니다.",
            "월별 통합이라 그달 네댓 주 조사를 합친 값입니다. 주간 "
            "수치보다 덜 흔들립니다.",
        ],
        "updated": ymd,
    })

    # ---------------- m-0093 지역별 대통령 지지율 ----------------
    reg = {}
    for y, raw in raws.items():
        reg.update(regions_of(raw, y))
    rm = sorted(reg)
    if len(rm) < 24:
        print(f"  검산 실패: 지역별을 {len(rm)}달밖에 읽지 못했다")
        return 1
    # 전국 긍정률을 c0380 과 대조한다
    full = json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))
    ov = json.load(open(os.path.join(DATA, "overrides.json"), encoding="utf-8"))
    base = {i["id"]: i for i in full["items"] if i.get("id")}
    c380 = {**base.get("c0380", {}), **(ov.get("c0380") or {})}
    hit = miss = 0
    if c380.get("labels"):
        lab = [str(x) for x in c380["labels"]]
        s0 = c380["series"][0]
        for m in rm:
            if m in lab and reg[m].get("전체") is not None:
                v = s0[lab.index(m)]
                if v is not None:
                    if abs(v - reg[m]["전체"]) <= 1:
                        hit += 1
                    else:
                        miss += 1
    # 전국 긍정률은 지역별 값들 사이에 있어야 한다. 한 줄에 두 달이
    # 찍히는 표라 달을 잘못 집으면 이 검산이 먼저 걸린다.
    out_of = []
    for mo in rm:
        v = [reg[mo][r] for r in SHOW if reg[mo].get(r) is not None]
        t = reg[mo].get("전체")
        if t is not None and v and not (min(v) - 1 <= t <= max(v) + 1):
            out_of.append((mo, t, min(v), max(v)))
    if out_of:
        print(f"  검산 실패: 전국 긍정률이 지역별 범위 밖인 달 "
              f"{len(out_of)}개 {out_of[:3]}")
        return 1
    print(f"    검산 통과: {len(rm)}달 모두 전국 긍정률이 지역별 값들 "
          f"사이에 있다")
    if hit + miss:
        print(f"    참고: c0380 과 겹치는 {hit + miss}달 가운데 {hit}달이 "
              f"1%포인트 안에서 같다. 그쪽은 주간 값을 평균한 것이라 "
              f"월별 통합과 몇 점씩 다를 수 있다")

    # 대통령이 바뀌는 자리에서 선이 크게 뛰는 걸 피하려고 사람마다
    # 한 장씩 나눈다. 2022-05 와 2025-01~06 은 표에 없다. 탄핵 심판
    # 구간에는 직무 수행 평가 문항을 묻지 않았다.
    TERMS = [
        ("m-0093", "이재명", "2025-07", "2026-12"),
        ("m-0094", "윤석열", "2022-06", "2024-12"),
    ]
    for slide, who, lo, hi in TERMS:
        mm = [m for m in rm if lo <= m <= hi]
        if len(mm) < 12:
            print(f"  검산 실패: {who} 구간을 {len(mm)}달밖에 읽지 못했다")
            return 1
        ser = [[reg[m].get(r) for m in mm] for r in SHOW]
        last = reg[mm[-1]]
        pair = [(r, last.get(r)) for r in SHOW if last.get(r) is not None]
        pair.sort(key=lambda x: -x[1])
        gap = pair[0][1] - pair[-1][1]
        out_man.append({
            "slide": slide, "category": "정치와 선거",
            "title": f"지역별 대통령 지지율, {who}",
            "labels": mm, "series": ser,
            "seriesNames": [r + "." for r in SHOW],
            "seriesColors": [RCOL[r] for r in SHOW],
            "unit": "%", "vizType": "line", "yMin": 0,
            "source": ("한국갤럽 데일리 오피니언 월별 통합, 대통령 직무 "
                       f"수행 평가에서 '잘하고 있다'고 답한 비율. "
                       f"{mm[0]}~{mm[-1]}. 단위: %."),
            "sourceUrl": HOME,
            "notes": [
                f"{mm[-1]} 기준으로 "
                + ", ".join(f"{r} {v}%" for r, v in pair) + "입니다.",
                f"가장 높은 {pair[0][0]}와 가장 낮은 {pair[-1][0]}의 "
                f"차이가 {gap}%포인트입니다.",
                "제주는 한 달 사례수가 쉰 명 안팎이라 들쭉날쭉해서 "
                "뺐습니다. 강원도 백 명 안팎이라 주의해 봐야 합니다.",
                "월별 통합이라 그달 네댓 주 조사를 합친 값입니다. "
                "취임 달과 탄핵 심판 구간은 표에 없어 비어 있습니다.",
            ],
            "updated": ymd,
        })

    print(f"\n  c0399 역대 대통령 지지율 {len(order)}명")
    for n, s in zip(order, series):
        v = [x for x in s if x is not None]
        print(f"    {n:5s} {len(v):2d}분기  {v[0]:>3} -> {v[-1]:>3}")
    for it in out_man:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점 "
              f"({it['labels'][0]}~{it['labels'][-1]})")
        for n, s in zip(it["seriesNames"], it["series"]):
            v = [x for x in s if x is not None]
            print(f"    {n:14s} {v[0]:>5} -> {v[-1]:>5}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 씁니다)")
        return 0

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    for cid, body in out_ov.items():
        ov[cid] = {**(ov.get(cid) or {}), **body}
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(ovp, encoding="utf-8"))

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
    for it in out_man:
        h = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
        if h:
            ex = items[h[0]]
            # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
            # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
            # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
            same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
            if not same and ex.get("title") != it.get("title"):
                print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                      "골라라" % (it["slide"], ex.get("title")))
                return 1
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            items[h[0]] = {**it, **keep}
        else:
            items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"\n-> overrides 에 1장, manual 에 {len(out_man)}장을 "
          f"반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

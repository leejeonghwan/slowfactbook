#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한국갤럽 데일리 오피니언에서 성향별 대통령 직무 평가를 뽑는다.

  python3 scripts/gallup_ideology.py            # 미리보기
  python3 scripts/gallup_ideology.py --apply

realmeter_ideology.py 의 갤럽 짝이다. 두 차트를 나란히 놓고 보려고 라벨을
'2026-12-2주' 로 똑같이 맞췄다. 다만 두 기관은 질문도 척도도 달라서 같은
주의 숫자를 바로 견주면 안 된다. 갤럽은 긍부정 2점 척도에 재질문 한 번,
리얼미터는 4점 척도(매우 잘함부터 매우 잘못함)를 둘씩 묶는다.

PDF 를 받는 것은 gallup_weekly.py 다. 이 스크립트는 그것이 .cache/gallup
에 남긴 PDF 를 읽기만 한다. 워크플로에서 gallup_weekly.py 뒤에 둬야 한다.

표 찾는 법.
  직무 평가 교차표의 머리인 '전체' 행(사례수 두 번과 백분율 다섯)을 앵커로
  잡고, 그 뒤에 처음 나오는 보수와 중도와 진보 행을 쓴다. 같은 PDF 앞쪽
  응답자 구성표와 뒤쪽 정당 지지도 교차표에도 같은 이름의 행이 있어서
  앵커 없이 찾으면 엉뚱한 값을 집는다.

주차 매기는 법.
  파일 이름의 날짜는 발표일이지 조사일이 아니다. 왼쪽 주차별 추이에서
  교차표 전체 행과 사례수, 긍정률, 부정률이 모두 같은 줄을 찾아 그 줄의
  '12월 2주' 를 쓴다. 셋이 다 맞는 줄이 하나뿐일 때만 받아들인다.
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "gallup")
STORE = os.path.join(CACHE, "gallup_ideology.json")
KST = datetime.timezone(datetime.timedelta(hours=9))

SIDES = ["진보", "중도", "보수"]
COLORS = {"진보": "#2a5ca8", "중도": "#9a9a9a", "보수": "#c0322f"}
FIRST = (2025, 6, 2)           # 이번 정부 출범 뒤부터

FNAME = re.compile(r"GallupKoreaDailyOpinion_(\d+)\((\d{4})(\d{2})(\d{2})\)")
ANCH = re.compile(r"^\s*전\s*체\s+([\d,]+)\s+([\d,]+)\s+(\d+)%\s+(\d+)%"
                  r"\s+(\d+)%\s+(\d+)%\s*(\d+)%", re.M)
ROW = re.compile(r"(보수|중도|진보)\s+(\d[\d,]*)\s+(\d[\d,]*)"
                 r"\s+(\d+)%\s+(\d+)%\s+(\d+)%")
TREND = re.compile(r"(\d{1,2})월\s*(\d)주\(([^)]+)\)\s+([\d,]+)"
                   r"\s+(\d+)%\s+(\d+)%")


def load(path, dflt):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            pass
    return dflt


def num(s):
    return int(str(s).replace(",", ""))


def pdftext(path):
    with tempfile.TemporaryDirectory() as d:
        t = os.path.join(d, "a.txt")
        subprocess.run(["pdftotext", "-layout", path, t],
                       capture_output=True, timeout=90)
        return open(t, encoding="utf-8", errors="replace").read() \
            if os.path.exists(t) else None


def parse(txt, yy, mm):
    """{'week': (연,월,주), '전체': (긍정,부정,사례수), '성향': {...}}"""
    ms = list(ANCH.finditer(txt))
    if not ms:
        return None
    a = ms[0]
    n, pos, neg = num(a.group(1)), int(a.group(3)), int(a.group(4))
    out = {}
    for r in ROW.finditer(txt[a.end():]):
        k = r.group(1)
        if k not in out:
            out[k] = (int(r.group(4)), int(r.group(5)), num(r.group(2)))
        if len(out) == 3:
            break
    if len(out) != 3:
        return None
    hits = [t for t in TREND.findall(txt)
            if num(t[3]) == n and int(t[4]) == pos and int(t[5]) == neg]
    if len(hits) != 1:
        return None
    mo, wk = int(hits[0][0]), int(hits[0][1])
    # 1월에 낸 호가 12월 주차를 가리키면 해가 하나 앞이다.
    y = yy - 1 if mo == 12 and mm == 1 else yy
    return {"week": [y, mo, wk], "all": [pos, neg, n],
            "side": {k: list(v) for k, v in out.items()},
            "days": hits[0][2]}


def wkey(w):
    return f"{w[0]}-{w[1]:02d}-{w[2]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    store = load(STORE, {"note": "한국갤럽 데일리 오피니언에서 뽑은 성향별 "
                                 "대통령 직무 평가. 긍정률과 부정률, 사례수.",
                         "weeks": {}})
    done = store["weeks"]

    got = skip = 0
    for p in sorted(glob.glob(os.path.join(CACHE,
                                           "GallupKoreaDailyOpinion_*.pdf"))):
        m = FNAME.search(os.path.basename(p))
        if not m:
            continue
        yy, mm = int(m.group(2)), int(m.group(3))
        if (yy, mm) < (FIRST[0], FIRST[1]):
            continue
        t = pdftext(p)
        if not t:
            continue
        r = parse(t, yy, mm)
        if not r:
            skip += 1
            continue
        if tuple(r["week"]) < FIRST:
            continue
        key = wkey(r["week"])
        if key in done:
            continue
        done[key] = r
        got += 1
    if got or skip:
        print(f"    PDF 에서 {got}주를 읽었다"
              + (f" (표를 못 찾은 호 {skip}개)" if skip else ""))
    if got:
        os.makedirs(CACHE, exist_ok=True)
        json.dump(store, open(STORE, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)

    ks = sorted(done, key=lambda k: done[k]["week"])
    if len(ks) < 40:
        print(f"  검산 실패: 쓸 수 있는 주가 {len(ks)}개뿐이다")
        return 1
    print(f"    검산 통과: {len(ks)}주, {ks[0]}~{ks[-1]}")

    # ---- 검산 1. 보수 <= 전체 <= 진보 ----------------------------
    odd = []
    for k in ks:
        s, al = done[k]["side"], done[k]["all"][0]
        if not (s["보수"][0] <= al <= s["진보"][0]):
            odd.append((k, s["보수"][0], al, s["진보"][0]))
    if len(odd) > 2:
        print(f"  검산 실패: 보수 <= 전체 <= 진보 가 깨진 주가 "
              f"{len(odd)}개다 {odd[:4]}")
        return 1
    print(f"    검산 통과: 보수와 진보가 전체를 사이에 두고 갈린다"
          + (f" (예외 {len(odd)}주 {[o[0] for o in odd]})" if odd else ""))

    # ---- 검산 2. 성향 사례수 합이 전체의 70% 를 넘는가 ------------
    thin = [k for k in ks
            if sum(done[k]["side"][s][2] for s in SIDES)
            < done[k]["all"][2] * 0.7]
    if thin:
        print(f"  검산 실패: 성향 사례수 합이 너무 적은 주 {len(thin)}개 "
              f"{thin[:4]}")
        return 1
    print("    검산 통과: 세 성향 사례수 합이 전체의 70% 를 넘는다")

    # ---- 검산 3. 리얼미터와 방향이 같은가 ------------------------
    rp = os.path.join(ROOT, ".cache", "poll", "realmeter_ideology.json")
    rm = load(rp, {}).get("weeks", {})
    rnote = "리얼미터 대조는 이번에 하지 못했습니다."
    if rm:
        both = sorted(set(ks) & set(rm))
        agree = [k for k in both
                 if (done[k]["side"]["진보"][0] - done[k]["side"]["보수"][0])
                 * (rm[k]["side"]["진보"][0] - rm[k]["side"]["보수"][0]) > 0]
        if len(both) >= 30:
            print(f"    검산 통과: 리얼미터와 겹치는 {len(both)}주 가운데 "
                  f"{len(agree)}주에서 진보와 보수의 벌어짐 방향이 같다")
            rnote = (f"같은 기간 리얼미터 조사와 겹치는 {len(both)}주를 "
                     f"견줘 {len(agree)}주에서 진보와 보수가 갈리는 방향이 "
                     f"같은 것을 확인했습니다. 두 기관은 질문과 척도가 "
                     f"달라 수치 자체는 다릅니다.")

    lab = [f"{done[k]['week'][0]}-{done[k]['week'][1]:02d}-"
           f"{done[k]['week'][2]}주" for k in ks]
    ser = [[done[k]["side"][s][0] for k in ks] for s in SIDES]
    last = done[ks[-1]]
    f = lambda k: (f"{done[k]['week'][0]}년 {done[k]['week'][1]}월 "  # noqa
                   f"{done[k]['week'][2]}주")
    gap = last["side"]["진보"][0] - last["side"]["보수"][0]
    gmax = max(ks, key=lambda k: done[k]["side"]["진보"][0]
               - done[k]["side"]["보수"][0])
    gmin = min(ks, key=lambda k: done[k]["side"]["진보"][0]
               - done[k]["side"]["보수"][0])

    it = {
        "category": "정치",
        "title": "한국갤럽 성향별 대통령 지지율",
        "labels": lab, "series": ser,
        "seriesNames": [s + "." for s in SIDES],
        "seriesColors": [COLORS[s] for s in SIDES],
        "unit": "%", "vizType": "line",
        "source": (f"한국갤럽 데일리 오피니언, 대통령 직무 수행 평가의 "
                   f"성향별 긍정률('잘하고 있다'). {f(ks[0])}~{f(ks[-1])}, "
                   f"{len(ks)}주. 단위: %."),
        "sourceUrl": "https://www.gallup.co.kr/gallupdb/report.asp",
        "notes": [
            f"{f(ks[-1])} 기준으로 진보 {last['side']['진보'][0]}%, 중도 "
            f"{last['side']['중도'][0]}%, 보수 {last['side']['보수'][0]}% "
            f"입니다. 전체는 {last['all'][0]}%입니다.",
            f"진보와 보수의 차이는 {gap}%포인트입니다. 가장 벌어진 주는 "
            f"{f(gmax)}로 "
            f"{done[gmax]['side']['진보'][0] - done[gmax]['side']['보수'][0]}"
            f"%포인트, 가장 좁혀진 주는 {f(gmin)}로 "
            f"{done[gmin]['side']['진보'][0] - done[gmin]['side']['보수'][0]}"
            f"%포인트였습니다.",
            "응답자가 스스로 고른 성향입니다. 조사기관이 가른 것이 "
            "아닙니다. 같은 사람이 시기에 따라 다르게 답할 수 있어서, "
            "선이 움직인 것이 생각이 바뀐 결과인지 자기를 달리 분류한 "
            "결과인지는 이 자료만으로 가릅니다.",
            "'모름'이나 응답을 거절한 사람은 뺐습니다. 세 성향의 사례수를 "
            "더해도 전체와 맞지 않는 것은 그 때문입니다.",
            "갤럽은 긍정과 부정 2점 척도에 재질문을 한 번 합니다. "
            "리얼미터는 매우 잘함부터 매우 잘못함까지 4점 척도를 둘씩 "
            "묶습니다. 두 기관의 같은 주 숫자를 바로 견주면 안 됩니다.",
            "주마다 성향별 사례수가 달라집니다. 보수와 진보는 200~400명 "
            "선이라 표본오차가 전체보다 큽니다. 한 주의 오르내림보다 "
            "방향을 봐야 합니다.",
            rnote,
        ],
        "updated": ymd,
    }

    print(f"\n  {it['title']} {len(lab)}점 {lab[0]}~{lab[-1]}")
    for n2, s in zip(it["seriesNames"], ser):
        print(f"    {n2:8s} {s[0]:5.1f} -> {s[-1]:5.1f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    slide = os.environ.get("GALLUP_IDEOLOGY_SLIDE", "m-0027")
    it["slide"] = slide
    hit = [i for i, x in enumerate(items) if x.get("slide") == slide]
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
    print(f"-> data/manual.json 에 {slide} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

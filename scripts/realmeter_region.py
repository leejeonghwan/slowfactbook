#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""리얼미터 주간통계표에서 지역별 대통령 국정수행 평가를 뽑는다.

  python3 scripts/realmeter_region.py            # 미리보기
  python3 scripts/realmeter_region.py --apply
  python3 scripts/realmeter_region.py --fetch 20 # 원자료를 스무 주만 더 받는다

왜 따로 받나.
  realmeter_weekly.py 가 쌓아둔 캐시(.cache/poll/realmeter_weeks.json)
  에는 전국 수치만 있다. 지역별은 주간통계표 PDF 안에만 있어서 PDF 를
  한 번 더 읽어야 한다. PDF 한 개가 3MB 를 넘고 주마다 하나씩이라,
  읽은 결과는 data/realmeter_region.json 에 쌓아두고 새 주만 받는다.

지역 구분.
  여덟 개다. 서울, 인천/경기, 대전/세종/충청, 강원, 부산/울산/경남,
  대구/경북, 광주/전라, 제주. 표기는 주에 따라 흔들린다. 2026년
  들어 '광주/전라'가 '전남광주/전북'으로 바뀌었고 '인천/경기'와
  '경기/인천'이 섞인다. ALIAS 로 묶는다.

제주는 뺀다.
  사례수가 서른 명 안팎이다. 표본 서른 명이면 95% 신뢰수준에서
  오차가 ±18%포인트에 이르러 한 주의 값으로 읽을 것이 못 된다.
  강원도 예순 명에서 일흔 명으로 적은 편이라 비고에 적는다.

검산.
  PDF 에서 읽은 전국 긍정률이 realmeter_weekly 가 쓰는 전국 수치와
  같은지 본다. 다르면 표를 잘못 읽은 것이므로 그 주는 버린다.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "poll")
WEEKS = os.path.join(CACHE, "realmeter_weeks.json")
STORE = os.path.join(DATA, "realmeter_region.json")
KST = datetime.timezone(datetime.timedelta(hours=9))
SITE = "https://www.realmeter.net/"

REGIONS = ["서울", "인천/경기", "대전/세종/충청", "강원",
           "부산/울산/경남", "대구/경북", "광주/전라"]
DROP = {"제주"}                   # 표본이 서른 명 안팎이라 뺀다
ALIAS = {
    "서울": "서울",
    "인천/경기": "인천/경기", "경기/인천": "인천/경기",
    "대전/세종/충청": "대전/세종/충청", "대전/충청/세종": "대전/세종/충청",
    "강원": "강원", "강원/제주": None,
    "부산/울산/경남": "부산/울산/경남", "부산/경남/울산": "부산/울산/경남",
    "대구/경북": "대구/경북",
    "광주/전라": "광주/전라", "전남광주/전북": "광주/전라",
    "광주/전남/전북": "광주/전라", "전라/광주": "광주/전라",
    "제주": "제주",
}
COL = ["#2a5ca8", "#5b8bc9", "#7a9cc6", "#9b9b9b",
       "#c87d3f", "#c0322f", "#1f7a4d", "#8a6fb0"]
HEAD = "국정수행에 대하여 어떻게 평가"
ROW = re.compile(r"^\s*(\S[^\s(]*)\s*\((\d+)\)\s+"
                 + r"\s+".join([r"(-?[\d.]+)"] * 7))


def load(path, dflt):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:                            # noqa: BLE001
            pass
    return dflt


def parse(txt):
    """{'전체': 긍정, 지역명: (긍정, 부정, 사례수)}"""
    i = txt.find(HEAD)
    if i < 0:
        return None
    seg = txt[i:i + 4000]
    out, total = {}, None
    for line in seg.splitlines():
        if "◈ 전체 ◈" in line:
            m = re.findall(r"(-?[\d.]+)", line.replace(",", ""))
            if len(m) >= 8:
                total = float(m[5])
            continue
        m = ROW.match(line)
        if not m:
            continue
        raw = m.group(1).strip()
        key = ALIAS.get(raw, "" if raw in ("남성", "여성") else None)
        if not key:
            continue
        # 1 지역명, 2 사례수, 3~9 일곱 숫자.
        # 매우잘함 잘하는편 잘못하는편 매우잘못함 잘함 잘못함 잘모름
        out[key] = (float(m.group(7)), float(m.group(8)), int(m.group(2)))
    if total is None or len(out) < 6:
        return None
    return {"전체": total, "지역": out}


def pdftext(url):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "a.pdf")
        t = os.path.join(d, "a.txt")
        r = subprocess.run(["curl", "-sSL", "--max-time", "70", url,
                            "-o", p], capture_output=True, timeout=90)
        if r.returncode != 0 or not os.path.exists(p) \
                or os.path.getsize(p) < 10000:
            return None
        subprocess.run(["pdftotext", "-layout", p, t],
                       capture_output=True, timeout=90)
        if not os.path.exists(t):
            return None
        return open(t, encoding="utf-8", errors="replace").read()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--fetch", type=int, default=0,
                    help="원자료를 몇 주까지 더 받을지. 0이면 안 받는다")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    weeks = load(WEEKS, {})
    store = load(STORE, {"note": "리얼미터 주간통계표에서 뽑은 지역별 "
                                 "국정수행 평가. 긍정률과 부정률, 사례수.",
                         "weeks": {}})
    done = store["weeks"]

    todo = []
    for url, v in weeks.items():
        if not isinstance(v, dict) or "week" not in v:
            continue
        y, m, w = v["week"]
        key = f"{y}-{m:02d}-{w}"
        if key not in done:
            todo.append((key, url, v))
    todo.sort(key=lambda x: weeks[x[1]]["week"], reverse=True)

    if a.fetch and todo:
        print(f"  받을 것 {len(todo)}주 가운데 {min(a.fetch, len(todo))}주")
        for key, url, v in todo[:a.fetch]:
            t = pdftext(url)
            if not t:
                print(f"    {key}: 내려받기 실패")
                continue
            r = parse(t)
            if not r:
                print(f"    {key}: 표를 읽지 못했다")
                continue
            if abs(r["전체"] - v.get("approve", -1)) > 0.05:
                print(f"    {key}: 전국 긍정률이 어긋난다 "
                      f"(PDF {r['전체']} / 기존 {v.get('approve')})")
                continue
            done[key] = {"week": v["week"], "all": r["전체"],
                         "region": {k: list(x) for k, x in r["지역"].items()}}
            print(f"    {key} 전국 {r['전체']} | " + " ".join(
                f"{k} {x[0]}" for k, x in list(r["지역"].items())[:3]) + " …")
        with open(STORE, "w", encoding="utf-8") as fh:
            json.dump(store, fh, ensure_ascii=False)
            fh.write("\n")
        print(f"  -> {STORE} 에 {len(done)}주")
    elif todo:
        print(f"  아직 안 읽은 주가 {len(todo)}개 있다. "
              f"--fetch 20 처럼 붙여 받으라")

    if not done:
        print("  모은 주가 없다")
        return 1

    ks = sorted(done, key=lambda k: done[k]["week"])
    have = [r for r in REGIONS if r not in DROP
            and sum(1 for k in ks if r in done[k]["region"])
            >= len(ks) * 0.9]
    if len(have) < 7:
        print(f"  검산 실패: 모든 주에 걸쳐 있는 지역이 {len(have)}개뿐이다")
        return 1
    ks = [k for k in ks if all(r in done[k]["region"] for r in have)]
    print(f"    검산 통과: {len(ks)}주, 지역 {len(have)}개")

    # ---- 검산. 남긴 지역의 표본이 쉰 명을 넘는가 -----------------
    tiny = [(r, sum(1 for k in ks if done[k]["region"][r][2] < 50))
            for r in have]
    bad = [(r, n) for r, n in tiny if n > len(ks) * 0.5]
    if bad:
        print(f"  검산 실패: 표본 50명 미만인 주가 절반을 넘는 지역이 "
              f"있다 {bad}")
        return 1
    smin = min(min(done[k]["region"][r][2] for k in ks) for r in have)
    print(f"    검산 통과: 남긴 지역의 사례수가 모든 주에서 "
          f"{smin}명 이상")

    lab = [f"{done[k]['week'][0]}-{done[k]['week'][1]:02d}-"
           f"{done[k]['week'][2]}주" for k in ks]
    ser = [[done[k]["region"][r][0] for k in ks] for r in have]
    col = [COL[REGIONS.index(r)] for r in have]
    last = {r: done[ks[-1]]["region"][r][0] for r in have}
    hi = max(last, key=last.get)
    lo = min(last, key=last.get)
    nat = done[ks[-1]]["all"]

    # 첫 주 대비 낙폭. 전국보다 더 떨어진 지역을 짚는다.
    first = {r: done[ks[0]]["region"][r][0] for r in have}
    drop = {r: last[r] - first[r] for r in have}
    worst = min(drop, key=drop.get)
    natd = done[ks[-1]]["all"] - done[ks[0]]["all"]
    fall_note = (
        f"{lab[0]}과 견주면 전국이 {natd:+.1f}%포인트인데 {worst}는 "
        f"{drop[worst]:+.1f}%포인트로 가장 많이 내렸습니다. "
        f"{first[worst]:.1f}%에서 {last[worst]:.1f}%입니다.")

    it = {
        "slide": "manual-realmeter-region",
        "category": "정치와 정부",
        "title": "지역별 대통령 국정수행 긍정률(리얼미터)",
        "labels": lab, "series": ser, "seriesNames": have,
        "seriesColors": col, "unit": "%", "vizType": "line",
        "source": (f"리얼미터 주간통계표, 대통령 국정수행 평가의 "
                   f"지역별 긍정률(매우 잘함과 잘하는 편의 합). "
                   f"{lab[0]}~{lab[-1]}. 단위: %."),
        "sourceUrl": SITE,
        "notes": [
            f"끝 주 {lab[-1]}는 {hi} {last[hi]:.1f}%로 가장 높고 "
            f"{lo} {last[lo]:.1f}%로 가장 낮습니다. 전국은 "
            f"{nat:.1f}%입니다.",
            f"{hi}와 {lo}의 차이가 {last[hi] - last[lo]:.1f}%포인트"
            f"입니다.",
            fall_note,
            "매우 잘함과 잘하는 편을 더한 긍정률입니다. 부정률과 "
            "잘 모름을 합치면 100이 됩니다.",
            "제주는 뺐습니다. 사례수가 서른 명 안팎이라 한 주의 값을 "
            "읽을 것이 못 됩니다.",
            "강원은 남겼지만 사례수가 예순에서 일흔 명으로 적은 "
            "편입니다. 다른 지역보다 주마다 더 튑니다.",
            "지역 구분 표기가 주에 따라 바뀝니다. 광주/전라가 "
            "전남광주/전북으로 적힌 주가 있어 같은 지역으로 "
            "묶었습니다.",
            "여덟 주가 빠져 있습니다. 2025년 8월 4주와 11월 1주와 2주, "
            "12월 4주, 2026년 1월 1주와 5주, 2월 1주, 7월 3주입니다. "
            "리얼미터가 올렸던 PDF 가 지금은 사라져 지역별 수치를 받을 수 "
            "없습니다. 가로축이 이어져 보이지만 그 주들은 건너뛴 것입니다.",
            "한국갤럽 조사와는 조사 방식과 문항이 달라 숫자를 바로 "
            "견주면 안 됩니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {it['slide']} {len(lab)}주 {lab[0]}~{lab[-1]}")
    for r, s in zip(have, ser):
        print(f"    {r:14} {s[0]:5.1f} -> {s[-1]:5.1f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    idx = {i.get("slide"): i for i in doc["items"] if i.get("slide")}
    prev = idx.get(it["slide"])
    if prev:
        keep = {k: prev[k] for k in ("id",) if k in prev}
        prev.clear(); prev.update(it); prev.update(keep)
    else:
        doc["items"].append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1); fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("-> data/manual.json 에 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

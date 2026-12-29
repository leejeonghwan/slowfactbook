#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""리얼미터 주간통계표에서 이념성향별 대통령 국정수행 평가를 뽑는다.

  python3 scripts/realmeter_ideology.py                 # 미리보기
  python3 scripts/realmeter_ideology.py --fetch 8        # 없는 주 받기
  python3 scripts/realmeter_ideology.py --apply

realmeter_age.py 와 같은 PDF 를 읽는다. 저쪽은 연령, 이쪽은 이념성향이다.
응답자가 스스로 고른 보수와 중도와 진보다. 조사기관이 가른 것이 아니다.

표 위치.
  국정수행 평가 교차표 안에 '이념성향' 묶음으로 보수, 중도, 진보, 잘 모름
  네 행이 있다. 열은 사례수, 매우 잘함, 잘하는 편, 잘못하는 편, 매우
  잘못함, 긍정, 부정, 모름 순이다. 같은 PDF 뒤쪽 정당 지지도 교차표에도
  같은 이름의 행이 있으므로 먼저 나오는 것만 쓴다.

캐시.
  .cache/poll 에 이미 받아 둔 PDF 를 먼저 읽는다. 목록에는 있는데 로컬에
  없는 주만 --fetch 로 받는다. 읽은 결과는 .cache/poll/realmeter_ideology.json
  에 쌓아 두므로 다음부터는 PDF 를 다시 읽지 않는다.

검산.
  PDF 에서 읽은 전국 긍정률이 realmeter_weekly 가 쓰는 전국 수치와 같은지
  본다. 또 보수와 중도와 진보의 긍정률이 전국 긍정률을 가운데 두고 벌어져
  있는지, 곧 보수 <= 전국 <= 진보 인지 본다. 이 정부에서는 그래야 맞다.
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
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "poll")
LIST = os.path.join(CACHE, "realmeter_list.json")
WEEKS = os.path.join(CACHE, "realmeter_weeks.json")
STORE = os.path.join(CACHE, "realmeter_ideology.json")
KST = datetime.timezone(datetime.timedelta(hours=9))

SIDES = ["진보", "중도", "보수"]
COLORS = {"진보": "#2a5ca8", "중도": "#9a9a9a", "보수": "#c0322f"}
WPAT = re.compile(r"(\d{2})년\s*(\d{1,2})월\s*(\d)주")
# 교차표는 국정수행 평가 질문부터 정당 지지도 앞까지만 본다. 뒤쪽 정당
# 지지도 교차표에도 보수와 중도와 진보 행이 그대로 있기 때문이다.
HEAD = "국정수행에 대하여 어떻게 평가"
STOP = "정당 지지도"
ROW = re.compile(r"(보수|중도|진보)\s+\((\d[\d,]*)\)\s+([\d.]+)\s+([\d.]+)"
                 r"\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)")


def load(path, dflt):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            pass
    return dflt


def parse(txt):
    """{'전체': 긍정, '성향': {이름: (긍정, 부정, 사례수)}}"""
    i = txt.find(HEAD)
    if i < 0:
        return {"전체": None, "성향": {}}
    j = txt.find(STOP, i)
    seg = txt[i:j if j > i else i + 20000]
    out, total = {}, None
    for line in seg.splitlines():
        if "◈ 전체 ◈" in line and total is None:
            n = re.findall(r"(-?[\d.]+)", line.replace(",", ""))
            if len(n) >= 8:
                total = float(n[5])
            continue
        m = ROW.search(line)
        if not m or m.group(1) in out:
            continue
        out[m.group(1)] = (float(m.group(7)), float(m.group(8)),
                           int(m.group(2).replace(",", "")))
    return {"전체": total, "성향": out}


def pdftext_local(path):
    with tempfile.TemporaryDirectory() as d:
        t = os.path.join(d, "a.txt")
        subprocess.run(["pdftotext", "-layout", path, t],
                       capture_output=True, timeout=90)
        return open(t, encoding="utf-8", errors="replace").read() \
            if os.path.exists(t) else None


def pdftext_url(url):
    with tempfile.TemporaryDirectory() as d:
        p, t = os.path.join(d, "a.pdf"), os.path.join(d, "a.txt")
        r = subprocess.run(["curl", "-sSL", "--max-time", "70", url, "-o", p],
                           capture_output=True, timeout=90)
        if r.returncode != 0 or not os.path.exists(p) \
                or os.path.getsize(p) < 10000:
            return None
        subprocess.run(["pdftotext", "-layout", p, t],
                       capture_output=True, timeout=90)
        return open(t, encoding="utf-8", errors="replace").read() \
            if os.path.exists(t) else None


def wkey(wk):
    return f"{wk[0]}-{wk[1]:02d}-{wk[2]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--fetch", type=int, default=0)
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    store = load(STORE, {"note": "리얼미터 주간통계표에서 뽑은 이념성향별 "
                                 "국정수행 평가. 긍정률과 부정률, 사례수.",
                         "weeks": {}})
    done = store["weeks"]

    # ---- 1. 로컬에 있는 PDF 를 먼저 읽는다 -----------------------
    got = 0
    for p in sorted(glob.glob(os.path.join(CACHE, "*.pdf"))):
        m = WPAT.search(os.path.basename(p))
        if not m:
            continue
        wk = (2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if wk < (2025, 6, 2):          # 이번 정부 출범 전은 보지 않는다
            continue
        key = wkey(wk)
        if key in done:
            continue
        t = pdftext_local(p)
        if not t:
            continue
        r = parse(t)
        if len(r["성향"]) != 3:
            continue
        done[key] = {"week": list(wk), "all": r["전체"],
                     "side": {k: list(v) for k, v in r["성향"].items()}}
        got += 1
    if got:
        print(f"    로컬 PDF 에서 {got}주를 새로 읽었다")

    # ---- 2. 목록에는 있는데 없는 주 ------------------------------
    todo = []
    for url in load(LIST, []):
        m = WPAT.search(urllib.parse.unquote(url))
        if not m:
            continue
        wk = (2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if wk < (2025, 6, 2) or wkey(wk) in done:
            continue
        todo.append((wkey(wk), url, wk))
    todo.sort(key=lambda x: x[2], reverse=True)
    if todo:
        print(f"    로컬에 없는 주 {len(todo)}개 "
              + " ".join(k for k, _, _ in todo[:8]))
    if a.fetch and todo:
        for key, url, wk in todo[:a.fetch]:
            t = pdftext_url(url)
            if not t:
                print(f"    {key}: 내려받기 실패")
                continue
            r = parse(t)
            if len(r["성향"]) != 3:
                print(f"    {key}: 이념성향 표를 못 찾음 "
                      f"{sorted(r['성향'])}")
                continue
            done[key] = {"week": list(wk), "all": r["전체"],
                         "side": {k: list(v) for k, v in r["성향"].items()}}
            print(f"    {key}: "
                  + " ".join(f"{k} {r['성향'][k][0]}" for k in SIDES))
        os.makedirs(CACHE, exist_ok=True)
        json.dump(store, open(STORE, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    elif got:
        os.makedirs(CACHE, exist_ok=True)
        json.dump(store, open(STORE, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)

    ks = sorted(done, key=lambda k: done[k]["week"])
    if len(ks) < 40:
        print(f"  검산 실패: 쓸 수 있는 주가 {len(ks)}개뿐이다")
        return 1
    print(f"    검산 통과: {len(ks)}주, {ks[0]}~{ks[-1]}")

    # ---- 검산 1. 전국 긍정률이 realmeter_weekly 와 같은가 --------
    wk = load(WEEKS, {})
    byweek = {}
    for v in wk.values():
        if isinstance(v, dict) and "week" in v and v.get("approve"):
            byweek[wkey(tuple(v["week"]))] = v["approve"]
    both = [k for k in ks if k in byweek and done[k].get("all")]
    bad = [(k, done[k]["all"], byweek[k]) for k in both
           if abs(done[k]["all"] - byweek[k]) > 0.2]
    if len(both) < 30:
        print(f"  검산 실패: 전국 수치를 맞춰 볼 주가 {len(both)}개뿐이다")
        return 1
    if bad:
        print(f"  검산 실패: 전국 긍정률이 어긋나는 주 {len(bad)}개 "
              f"{bad[:4]}")
        return 1
    print(f"    검산 통과: {len(both)}주의 전국 긍정률이 주간 집계와 같다")

    # ---- 검산 2. 보수 <= 전국 <= 진보 ----------------------------
    odd = []
    for k in ks:
        s, al = done[k]["side"], done[k].get("all")
        if al is None:
            continue
        if not (s["보수"][0] <= al <= s["진보"][0]):
            odd.append((k, s["보수"][0], al, s["진보"][0]))
    if len(odd) > 2:
        print(f"  검산 실패: 보수 <= 전국 <= 진보 가 깨진 주가 "
              f"{len(odd)}개다 {odd[:4]}")
        return 1
    print(f"    검산 통과: 보수와 진보가 전국을 사이에 두고 갈린다"
          + (f" (예외 {len(odd)}주 {[o[0] for o in odd]})" if odd else ""))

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
        "title": "이념성향별 대통령 지지율",
        "labels": lab, "series": ser,
        "seriesNames": [s + "." for s in SIDES],
        "seriesColors": [COLORS[s] for s in SIDES],
        "unit": "%", "vizType": "line",
        "source": (f"리얼미터 주간통계표, 대통령 국정수행 평가의 이념성향별 "
                   f"긍정률(매우 잘함과 잘하는 편의 합). "
                   f"{f(ks[0])}~{f(ks[-1])}, {len(ks)}주. 단위: %."),
        "sourceUrl": "https://www.realmeter.net/",
        "notes": [
            f"{f(ks[-1])} 기준으로 진보 {last['side']['진보'][0]}%, 중도 "
            f"{last['side']['중도'][0]}%, 보수 {last['side']['보수'][0]}% "
            f"입니다. 전국은 {last['all']}%입니다.",
            f"진보와 보수의 차이는 {gap:.1f}%포인트입니다. 가장 벌어진 "
            f"주는 {f(gmax)}로 "
            f"{done[gmax]['side']['진보'][0] - done[gmax]['side']['보수'][0]:.1f}"
            f"%포인트, 가장 좁혀진 주는 {f(gmin)}로 "
            f"{done[gmin]['side']['진보'][0] - done[gmin]['side']['보수'][0]:.1f}"
            f"%포인트였습니다.",
            "응답자가 스스로 고른 성향입니다. 조사기관이 가른 것이 "
            "아닙니다. 같은 사람이 시기에 따라 다르게 답할 수 있어서, "
            "선이 움직인 것이 생각이 바뀐 결과인지 자기를 달리 분류한 "
            "결과인지는 이 자료만으로 가릅니다.",
            "'잘 모름'으로 답한 사람은 뺐습니다. 세 성향의 사례수를 "
            "더해도 전체와 맞지 않는 것은 그 때문입니다.",
            "주마다 성향별 사례수가 달라집니다. 보수와 진보는 400~700명 "
            "선이라 표본오차가 전국보다 큽니다. 한 주의 오르내림보다 "
            "방향을 봐야 합니다.",
            "리얼미터가 올렸다가 내린 주간통계표가 있어 빠진 주가 "
            "있습니다. 선은 있는 주만 이어 그렸습니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {it['title']} {len(lab)}점 {lab[0]}~{lab[-1]}")
    for n, s in zip(it["seriesNames"], ser):
        print(f"    {n:8s} {s[0]:5.1f} -> {s[-1]:5.1f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    slide = os.environ.get("IDEOLOGY_SLIDE", "m-0026")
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
        it.pop("id", None)
        items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {slide} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

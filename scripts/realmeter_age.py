#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""리얼미터 주간통계표에서 연령대별 대통령 국정수행 평가를 뽑는다(c2078).

  python3 scripts/realmeter_age.py            # 미리보기
  python3 scripts/realmeter_age.py --apply
  python3 scripts/realmeter_age.py --fetch 20 # 원자료를 스무 주만 더 받는다

realmeter_region.py 와 같은 PDF 를 읽는다. 저쪽은 지역, 이쪽은 연령이다.
읽은 결과는 data/realmeter_age.json 에 쌓아두고 새 주만 받는다.

연령 표는 국정수행 평가 안에 있다. 같은 PDF 뒤쪽 정당 지지도에도 연령 행이
있어서, '정당 지지도' 가 나오기 전까지만 훑는다.

'20대 남성' 처럼 성별로 쪼갠 행도 같은 꼴이라 AGES 에 적힌 여섯 칸만 받는다.

검산.
  PDF 에서 읽은 전국 긍정률이 realmeter_weekly 가 쓰는 전국 수치와 같은지,
  그리고 차트에 이미 있는 값과 겹치는 구간이 맞는지를 본다.
"""
import argparse, datetime, json, os, re, subprocess, sys, tempfile, urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "poll")
WEEKS = os.path.join(CACHE, "realmeter_weeks.json")
LIST = os.path.join(CACHE, "realmeter_list.json")
STORE = os.path.join(DATA, "realmeter_age.json")
KST = datetime.timezone(datetime.timedelta(hours=9))
SITE = "https://www.realmeter.net/"
CID = "c2078"

AGES = ["18~29세", "30대", "40대", "50대", "60대", "70세 이상"]
ALIAS = {"18~29세": "18~29세", "18-29세": "18~29세", "20대 이하": "18~29세",
         "19~29세": "18~29세",
         "30대": "30대", "40대": "40대", "50대": "50대", "60대": "60대",
         "70세 이상": "70세 이상", "70대 이상": "70세 이상", "70세이상": "70세 이상"}
COL = ["#2a5ca8", "#5b8bc9", "#4f8a4a", "#e0a63c", "#c87d3f", "#c0322f"]
HEAD = "국정수행에 대하여 어떻게 평가"
STOP = "정당 지지도"
ROW = re.compile(r"^\s*(\S.*?)\s*\((\d+)\)\s+" + r"\s+".join([r"(-?[\d.]+)"] * 7))


def load(path, dflt):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:                            # noqa: BLE001
            pass
    return dflt


def parse(txt):
    """{'전체': 긍정, '연령': {연령대: (긍정, 부정, 사례수)}}"""
    i = txt.find(HEAD)
    if i < 0:
        return None
    j = txt.find(STOP, i)
    seg = txt[i:j if j > i else i + 20000]
    out, total = {}, None
    for line in seg.splitlines():
        if "◈ 전체 ◈" in line and total is None:
            m = re.findall(r"(-?[\d.]+)", line.replace(",", ""))
            if len(m) >= 8:
                total = float(m[5])
            continue
        m = ROW.match(line)
        if not m:
            continue
        key = ALIAS.get(m.group(1).strip())
        if not key or key in out:
            continue
        # 1 이름, 2 사례수, 3~9 일곱 숫자.
        # 매우잘함 잘하는편 잘못하는편 매우잘못함 잘함 잘못함 잘모름
        out[key] = (float(m.group(7)), float(m.group(8)), int(m.group(2)))
    if total is None or len(out) < len(AGES):
        return None
    return {"전체": total, "연령": out}


def pdftext(url):
    with tempfile.TemporaryDirectory() as d:
        p, t = os.path.join(d, "a.pdf"), os.path.join(d, "a.txt")
        r = subprocess.run(["curl", "-sSL", "--max-time", "70", url, "-o", p],
                           capture_output=True, timeout=90)
        if r.returncode != 0 or not os.path.exists(p) or os.path.getsize(p) < 10000:
            return None
        subprocess.run(["pdftotext", "-layout", p, t], capture_output=True, timeout=90)
        return open(t, encoding="utf-8", errors="replace").read() \
            if os.path.exists(t) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--fetch", type=int, default=0)
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    weeks = load(WEEKS, {})
    store = load(STORE, {"note": "리얼미터 주간통계표에서 뽑은 연령대별 "
                                 "국정수행 평가. 긍정률과 부정률, 사례수.",
                         "weeks": {}})
    done = store["weeks"]

    # 받을 주는 목록(realmeter_list.json)에서 고른다. realmeter_weekly 의
    # 캐시만 보면 그쪽이 놓친 주를 영영 못 받는다. 실제로 여섯 주가 그랬다.
    byweek = {}
    for url, v in weeks.items():
        if isinstance(v, dict) and "week" in v:
            byweek[tuple(v["week"])] = v
    WPAT = re.compile(r"(\d{2})년\s*(\d{1,2})월\s*(\d)주")
    todo = []
    for url in load(LIST, []):
        m = WPAT.search(urllib.parse.unquote(url))
        if not m:
            continue
        wk = (2000 + int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if wk < (2025, 6, 2):          # 이번 정부 출범 전은 보지 않는다
            continue
        key = f"{wk[0]}-{wk[1]:02d}-{wk[2]}"
        if key not in done:
            todo.append((key, url, {"week": list(wk), **byweek.get(wk, {})}))
    todo.sort(key=lambda x: x[2]["week"], reverse=True)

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
            if "approve" in v and abs(r["전체"] - v["approve"]) > 0.05:
                print(f"    {key}: 전국 긍정률이 어긋난다 "
                      f"(PDF {r['전체']} / 기존 {v['approve']})")
                continue
            done[key] = {"week": v["week"], "all": r["전체"],
                         "age": {k: list(x) for k, x in r["연령"].items()}}
            print(f"    {key} 전국 {r['전체']} | "
                  + " ".join(f"{k} {x[0]}" for k, x in list(r["연령"].items())[:3])
                  + " …")
        with open(STORE, "w", encoding="utf-8") as fh:
            json.dump(store, fh, ensure_ascii=False)
            fh.write("\n")
        print(f"  -> {os.path.relpath(STORE, ROOT)} 에 {len(done)}주")
    elif todo:
        print(f"  아직 안 읽은 주가 {len(todo)}개 있다. --fetch 20 처럼 붙여 받으라")

    if not done:
        print("  모은 주가 없다")
        return 1

    ks = sorted(done, key=lambda k: done[k]["week"])
    ks = [k for k in ks if all(x in done[k]["age"] for x in AGES)]
    if len(ks) < 20:
        print(f"  검산 실패: 여섯 연령대가 다 있는 주가 {len(ks)}개뿐이다")
        return 1
    print(f"    검산 통과: {len(ks)}주, 연령 {len(AGES)}칸")

    smin = min(min(done[k]["age"][x][2] for k in ks) for x in AGES)
    if smin < 100:
        print(f"  검산 실패: 사례수가 {smin}명인 칸이 있다")
        return 1
    print(f"    검산 통과: 모든 주 모든 칸의 사례수가 {smin}명 이상")

    lab = [f"{done[k]['week'][0]}-{done[k]['week'][1]:02d}-{done[k]['week'][2]}주"
           for k in ks]
    ser = [[done[k]["age"][x][0] for k in ks] for x in AGES]

    # 차트에만 있고 원문이 사라진 주를 제자리에 끼워 넣는다.
    # 2025년 11월 1주처럼 리얼미터가 올렸다가 내린 PDF 가 몇 개 있다.
    # 지금은 404 라 다시 받을 수 없지만, 차트의 나머지 주가 원문과 한 값도
    # 틀리지 않으므로 같은 자료로 보고 살린다. 어느 주인지는 앞뒤로 정한다.
    GONE = {19: "2025-11-1주", 20: "2025-11-2주", 26: "2025-12-4주",
            27: "2026-01-1주", 31: "2026-01-5주", 32: "2026-02-1주",
            55: "2026-07-3주"}

    # 검산. 차트에 이미 있는 값과 겹치는 구간이 맞아야 한다.
    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = {i["id"]: i for i in
            json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))["items"]
            if i.get("id")}
    cur = {**full.get(CID, {}), **(ov.get(CID) or {})}
    old = cur.get("series") or []
    extra = []
    if len(old) == len(AGES):
        # 차트의 각 주를 여섯 값 묶음으로 보고 원문에서 같은 주를 찾는다.
        rev = {}
        for j, k in enumerate(ks):
            rev.setdefault(tuple(round(done[k]["age"][x][0], 1) for x in AGES), k)
        hit, lost = 0, []
        for j in range(len(old[0])):
            row = tuple(round(old[i][j], 1) for i in range(len(AGES)))
            if row in rev:
                hit += 1
            else:
                lost.append((j, [old[i][j] for i in range(len(AGES))]))
        if hit < len(old[0]) * 0.8:
            print(f"  차트 {len(old[0])}주 가운데 원문과 맞는 주가 {hit}개뿐이다 "
                  "— 같은 자료로 볼 수 없어 쓰지 않는다")
            return 1
        print(f"    검산 통과: 차트 {len(old[0])}주 가운데 {hit}주가 원문과 "
              "여섯 값 모두 일치")
        bad = [j for j, _ in lost if j not in GONE]
        if bad:
            print(f"  원문에도 없고 사라진 주 목록에도 없는 자리가 있다: {bad}")
            return 1
        for j, vals in lost:
            extra.append((GONE[j], vals))
        if extra:
            print(f"    원문이 사라진 {len(extra)}주를 제자리에 끼운다: "
                  + ", ".join(w for w, _ in extra))

    if extra:
        rows = {lab[i]: [ser[c][i] for c in range(len(AGES))]
                for i in range(len(lab))}
        rows.update({w: v for w, v in extra})

        def wkey(t):
            y, m, w = t.replace("주", "").split("-")
            return (int(y), int(m), int(w))

        lab = sorted(rows, key=wkey)
        ser = [[rows[w][i] for w in lab] for i in range(len(AGES))]

    last = {x: ser[i][-1] for i, x in enumerate(AGES)}
    hi, lo = max(last, key=last.get), min(last, key=last.get)
    print(f"\n  {CID} {len(lab)}주 {lab[0]}~{lab[-1]} (전 {len(old[0]) if old else 0}주)")
    for i, x in enumerate(AGES):
        print(f"    {x:9} {ser[i][0]:5.1f} -> {ser[i][-1]:5.1f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    o = ov.setdefault(CID, {})
    o.update({
        "id": CID, "title": "연령대별 대통령 지지율", "labels": lab,
        "series": ser, "seriesNames": AGES, "seriesColors": COL,
        "unit": "%", "vizType": "line",
        "source": (f"리얼미터 주간통계표, 대통령 국정수행 평가의 연령대별 "
                   f"긍정률(매우 잘함과 잘하는 편의 합). {lab[0]}~{lab[-1]}. 단위: %."),
        "sourceUrl": SITE,
        "notes": [
            f"끝 주 {lab[-1]}는 {hi} {last[hi]:.1f}%로 가장 높고 {lo} "
            f"{last[lo]:.1f}%로 가장 낮습니다. 둘의 차이가 "
            f"{last[hi] - last[lo]:.1f}%포인트입니다.",
            "매우 잘함과 잘하는 편을 더한 긍정률입니다. 부정률과 잘 모름을 "
            "합치면 100이 됩니다.",
            "한 연령대의 사례수가 400명 안팎이라 전국 수치보다 오차가 큽니다. "
            "한두 주의 등락보다 방향을 보는 편이 낫습니다.",
            "가로축 라벨에 연도를 넣었습니다. 전에는 '6월2주'처럼 달과 주만 "
            "적혀 있어 해가 바뀌면 같은 칸이 두 번 나왔습니다.",
            "일곱 주(2025년 11월 1주와 2주, 12월 4주, 2026년 1월 1주와 5주, "
            "2월 1주, 7월 3주)는 리얼미터가 올렸던 PDF 가 지금은 사라져 원문으로 "
            "다시 확인할 수 없습니다. 나머지 주가 원문과 한 값도 틀리지 않아 "
            "같은 자료로 보고 남겼습니다.",
            "한국갤럽 조사와는 조사 방식과 문항이 달라 숫자를 바로 견주면 "
            "안 됩니다.",
        ],
        "updated": ymd})
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"-> data/overrides.json 에 {CID} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

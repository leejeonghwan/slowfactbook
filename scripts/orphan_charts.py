#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""갱신해 주는 주인이 없는 차트를 찾는다.

  python3 scripts/orphan_charts.py              # 요약과 상위 목록
  python3 scripts/orphan_charts.py --all        # 전부
  python3 scripts/orphan_charts.py --json 경로   # 결과를 파일로

build.py 도 scan() 을 불러 빌드마다 숫자를 찍는다.

왜 필요한가.
  차트를 갱신하는 길이 여러 가지다. 어댑터(scripts/*.py)가 직접 쓰는 것,
  등록부(data/*_map.json, *_charts.json)에 올려 두고 refresh 가 잇는 것,
  api 트랙(api_charts.json)으로 빌드마다 새로 받는 것이 섞여 있다.
  그래서 어느 쪽에도 걸리지 않아 아무도 손대지 않는 차트가 생긴다.
  에러가 나지 않으니 사람이 열어 보기 전까지 모른다. 실제로 c0049(청년
  실업자와 쉬었음 인구)가 그렇게 여덟 달을 멈춰 있었다.

어떻게 가리는가.
  1. 등록부 파일들의 cNNNN 키를 모은다.
  2. 스크립트 안의 "cNNNN" 과 "manual-..." 문자열을 모은다. 어댑터가
     차트 id 로 쓰기도 하고 slide 키로 쓰기도 해서 둘 다 봐야 한다.
     주석 줄은 뺀다. "c0276 은 손대지 않는다" 같은 메모를 주인으로
     잡으면 안 된다.
  3. 어느 쪽에도 없으면 주인이 없는 것으로 본다.

가로축이 시간인 차트만 센다.
  나라 비교나 지역 비교처럼 가로축이 시간이 아닌 차트는 '뒤처졌다'는 말이
  성립하지 않는다. 마지막 라벨이 연도나 연월, 분기, 날짜 꼴일 때만 센다.

지난 사건은 뺀다.
  역대 선거 투표율이나 청문회처럼 다시 갱신될 일이 없는 차트가 많다.
  제목으로 걸러내므로 완벽하지 않다. 걸러낸 뒤에도 남는 오탐은 사람이
  본다.

힌트는 참고용이다.
  주인이 있는 차트와 제목 낱말이 겹치면 그 어댑터를 힌트로 붙인다.
  같은 원천을 쓸 가능성이 있다는 뜻일 뿐이고, 낱말만 겹치는 오탐이
  섞인다. 반드시 원천을 확인하고 붙여야 한다.
"""
import argparse
import collections
import datetime
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")

# 등록부로 보지 않는 파일. 차트 본문이거나 캐시다.
SKIP = {"ids.json", "overrides.json", "overrides_legacy.json", "full.json",
        "manual.json", "manual-1.json", "api.json", "changelog.json",
        "versions.json", "dart_cache.json", "krx_cache.json",
        "nyt_cache.json"}
# 차트를 쓰지 않는 스크립트. 여기서 집으면 전부 주인이 있는 것으로 잡힌다.
NOT_OWNER = {"generate_site.py", "build.py", "match_fast.py", "match_kosis.py",
             "match_cross.py", "audit_map.py", "registry.py", "migrate_ids.py",
             "restore_labels.py", "category_audit.py", "source_inventory.py",
             "export_latest.py", "fill_sources.py", "fix_sources.py",
             "newchart.py", "add_chart.py", "import_deck.py",
             "extract_keynote.py", "extract_pptx.py", "labor_fix.py",
             "orphan_charts.py"}
PAST = re.compile(r"역대|선거|투표율|득표|청문회|재판|탄핵|올림픽|월드컵"
                  r"|대선|총선|지방선거|개표|당선|정권별|정부별"
                  r"|코로나|팬데믹|IMF|외환위기")
# 주기별로 이 달 수를 넘겨 멈춰 있으면 뒤처진 것으로 본다.
LIM = {"Y": 23, "Q": 7, "M": 3, "D": 2}


def period(lab):
    """마지막 라벨에서 (연, 월)과 주기를 읽는다. 시간이 아니면 (None, None)."""
    s = str(lab).strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m:
        return (int(m.group(1)), int(m.group(2))), "D"
    m = re.fullmatch(r"(\d{2})\.(\d{2})\.(\d{2})", s)
    if m:
        return (2000 + int(m.group(1)), int(m.group(2))), "D"
    m = re.fullmatch(r"(\d{4})[-_ ]?Q([1-4])|(\d{4})[-_ ]?([1-4])\s*분기"
                     r"|(\d{4})[-_ ]?([1-4])Q", s, re.I)
    if m:
        gs = [x for x in m.groups() if x]
        return (int(gs[0]), int(gs[1]) * 3), "Q"
    m = re.fullmatch(r"(\d{4})[-/.](\d{1,2})", s)
    if m and 1 <= int(m.group(2)) <= 12:
        return (int(m.group(1)), int(m.group(2))), "M"
    m = re.fullmatch(r"(\d{4})\s*년?(\(.*\))?", s)
    if m and 1950 <= int(m.group(1)) <= 2100:
        return (int(m.group(1)), 12), "Y"
    return None, None


def owners():
    """{차트 id 또는 slide: [주인 파일 이름]}."""
    reg = {}
    for f in sorted(glob.glob(os.path.join(DATA, "*.json"))):
        b = os.path.basename(f)
        if b in SKIP or b.startswith("_"):
            continue
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:                            # noqa: BLE001
            continue
        if isinstance(d, dict):
            for k in d:
                if re.fullmatch(r"c\d{4}", k):
                    reg.setdefault(k, []).append(b)
    # api 트랙은 slide 가 api-NNNN 이라 api.json 에서 id 를 꺼낸다.
    try:
        for it in json.load(open(os.path.join(DATA, "api.json"),
                                 encoding="utf-8")).get("items", []):
            if it.get("id"):
                reg.setdefault(it["id"], []).append("api_charts.json")
    except Exception:                                # noqa: BLE001
        pass
    for p in glob.glob(os.path.join(HERE, "*.py")):
        b = os.path.basename(p)
        if b in NOT_OWNER:
            continue
        try:
            s = open(p, encoding="utf-8").read()
        except Exception:                            # noqa: BLE001
            continue
        body = "\n".join(l for l in s.splitlines()
                         if not l.strip().startswith("#"))
        for m in set(re.findall(r'"(c\d{4})"', body)):
            reg.setdefault(m, []).append(b)
        for m in set(re.findall(r'"(manual-[a-z0-9\-]+)"', body)):
            reg.setdefault(m, []).append(b)
    return reg


def toks(t):
    return {w for w in re.findall(r"[가-힣A-Za-z]{2,}", t) if len(w) >= 2}


def scan(items=None):
    """결과를 돌려준다. items 를 주면 다시 읽지 않는다."""
    if items is None:
        sys.path.insert(0, HERE)
        import generate_site as g
        items = g.load_items(DATA)
        g.assign_ids(items, os.path.join(DATA, "ids.json"))
    reg = owners()
    now = datetime.date.today()
    rows = []
    for it in items:
        cid = it.get("id")
        if not cid:
            continue
        L = it.get("labels") or []
        if len(L) < 3:
            continue
        p, freq = period(L[-1])
        who = sorted(set(reg.get(cid, []) + reg.get(it.get("slide", ""), [])))
        rows.append({"id": cid, "title": (it.get("title") or "").strip(),
                     "cat": it.get("category") or "", "n": len(L),
                     "last": str(L[-1]), "freq": freq, "who": who, "p": p})
    ts = [r for r in rows if r["p"]]
    for r in ts:
        y, m = r["p"]
        r["months"] = (now.year - y) * 12 + (now.month - m)
        r["stale"] = r["months"] > LIM[r["freq"]]
        r["past"] = bool(PAST.search(r["title"]))
    owned = [r for r in ts if r["who"]]
    orph = [r for r in ts if not r["who"]]
    live = [r for r in orph if r["stale"] and not r["past"]]
    own_t = [(r, toks(r["title"])) for r in owned]
    for r in live:
        T = toks(r["title"])
        best = sorted(((len(T & OT), o["id"], ",".join(o["who"]))
                       for o, OT in own_t if len(T & OT) >= 2), reverse=True)
        r["hint"] = best[:2]
    return {"all": rows, "ts": ts, "owned": owned, "orphan": orph,
            "live": sorted(live, key=lambda r: (-len(r["hint"]), r["months"]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    s = scan()
    rows, ts, owned, orph, live = (s["all"], s["ts"], s["owned"],
                                   s["orphan"], s["live"])
    print(f"전체 {len(rows)}장 / 시간축 {len(ts)}장")
    print(f"  주인 있음 {len(owned)}장 · 주인 없음 {len(orph)}장")
    print(f"  주인 없고 뒤처짐 {sum(1 for r in orph if r['stale'])}장")
    print(f"  그중 지난 사건류를 뺀 '살아 있는 통계' {len(live)}장"
          f"  <-- 실제 대상")
    print(f"  힌트가 붙은 것 {sum(1 for r in live if r['hint'])}장")
    print("\n주기별:", dict(collections.Counter(r["freq"] for r in live)))
    print("분류별:", collections.Counter(r["cat"]
                                      for r in live).most_common(14))
    if a.json:
        json.dump(live, open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print(f"\n-> {a.json}")
    print("\n---- 손대기 쉬운 순 ----")
    for r in (live if a.all else live[:30]):
        h = r["hint"][0] if r["hint"] else None
        print(f"{r['id']} | {r['cat'][:7]:7s} | {r['title'][:28]:28s} | "
              f"{r['freq']} {r['n']:4d}점 끝 {r['last']:10s} | "
              f"{r['months']:3d}달 | " + (f"{h[1]}({h[2][:22]})" if h else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())

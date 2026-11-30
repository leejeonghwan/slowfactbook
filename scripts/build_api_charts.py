#!/usr/bin/env python3
"""
등록된 API 차트를 매 빌드마다 최신값으로 받아 data/api.json 을 만든다.

  data/api_charts.json  (등록부 — newchart.py 가 채운다)
        │  빌드할 때마다 KOSIS·ECOS에서 새로 받는다
        ▼
  data/api.json         (generate_site.load_items 가 자동으로 읽는 형식)
        ▼
  site/

이 트랙의 차트는 사람이 갱신할 일이 없다. 빌드하면 그 시점의 최신이 된다.
키노트에서 만든 기존 차트(origin=keynote)와는 파일이 분리돼 있어 섞이지 않는다.

  KOSIS_API_KEY=... ECOS_API_KEY=... python3 scripts/build_api_charts.py

API 에 없는 옛 구간을 앞에 붙일 수 있다 ("prefix": "api-0005.json" → data/api_prefix/ 의 파일).
파일은 {"series": {"계열명": [["YYYYMMDD", 값], ...]}} 꼴. 기준 시점이 달라도 된다 — 겹치는 구간의
비율(중앙값)로 환산해 잇고, 겹치는 구간이 상수배로 안 맞으면(0.5% 초과) 그 계열은 붙이지 않는다.

계열이 여럿인 차트는 등록부에 "series" 를 둔다. 각 원소는 기본 spec 위에 덮어쓰는 조각이다.
  "series": [{"name": "서울", "objL1": "a7"}, {"name": "강남권역", "objL1": "a702"}]
"""
import os, re, sys, json, time, datetime, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
REG = os.path.join(DATA, "api_charts.json")
OUTP = os.path.join(DATA, "api.json")
KOSIS_KEY = os.environ.get("KOSIS_API_KEY", "")


def kosis_series(spec):
    q = {"method": "getList", "apiKey": KOSIS_KEY, "format": "json", "jsonVD": "Y",
         "orgId": spec["orgId"], "tblId": spec["tblId"], "itmId": spec["itmId"],
         "prdSe": spec["prdSe"], "startPrdDe": spec.get("startPrdDe", "1960"),
         "endPrdDe": spec.get("endPrdDe", "2030")}
    for i in range(1, 5):
        if spec.get(f"objL{i}"):
            q[f"objL{i}"] = spec[f"objL{i}"]
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + "&".join(f"{k}={urllib.parse.quote(str(v), safe='+')}" for k, v in q.items()))
    last = None
    for t in range(2):                       # KOSIS 가 멈춰 있을 때 빌드가 몇십 분씩 끌리지 않게: 2회, 25초
        try:
            with urllib.request.urlopen(u, timeout=25) as r:
                d = json.loads(r.read().decode("utf-8"))
            if not isinstance(d, list):
                raise RuntimeError(str(d)[:100])
            out = {}
            for row in d:
                try:
                    out[row["PRD_DE"]] = float(row["DT"])
                except (TypeError, ValueError, KeyError):
                    continue
            return sorted(out.items())
        except Exception as e:
            last = e
            time.sleep(1 + t)
    raise RuntimeError(str(last)[:100])


_TBL_CACHE = {}


def resolve_tbl(spec):
    """기준 시점이 바뀔 때마다 새 표가 생기는 계열을 따라간다.

    한국부동산원 주간 표가 그렇다. 기준을 바꾸면 KOSIS 에 새 표를 만들고
    옛 표는 그 자리에서 멈춰 둔다. 실제로 DT_304004_WEEK_001_A 는 2026년
    2월, _B 는 7월에서 멈췄고 살아 있는 것은 _C 다. 등록부에 표 번호를
    박아 두면 다음 개편 때 차트가 조용히 멈춘다. 그래서 등록부에
    "tblScan": true 를 달면 뒤 접미사를 세 칸까지 찔러 보고 더 최근
    시점을 가진 표로 갈아탄다.

    등록부 파일은 고치지 않는다. 빌드마다 다시 훑으므로 사람이 손댈
    일이 없고, 표가 그대로면 아무 일도 일어나지 않는다.
    """
    tbl = spec.get("tblId", "")
    m = re.match(r"^(.*_)([A-Z])$", tbl)
    if not m:
        return tbl
    stem, cur = m.group(1), m.group(2)
    ck = (spec.get("orgId"), stem, spec.get("itmId"), spec.get("objL1"))
    if ck in _TBL_CACHE:
        return _TBL_CACHE[ck]
    best, bestend = None, ""
    for off in range(4):
        c = chr(ord(cur) + off)
        if c > "Z":
            break
        try:
            rows = kosis_series({**spec, "tblId": stem + c})
        except Exception:                            # noqa: BLE001
            continue
        if rows and rows[-1][0] > bestend:
            best, bestend = stem + c, rows[-1][0]
    out = best or tbl
    if out != tbl:
        print(f"    [tblScan] {tbl} 가 멈췄다 -> {out} (끝 {bestend})")
    _TBL_CACHE[ck] = out
    return out


def ecos_series(spec):
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import ecos
    return ecos.search(spec["statCode"], spec["cycle"], spec["start"], spec["end"],
                       spec.get("itemCode"))


def chain_prefix(fetched, spec):
    """API 계열 앞에 옛 구간(prefix 파일)을 연쇄로 이어붙인다. 계열 이름으로 맞춘다."""
    pf = spec.get("prefix")
    if not pf:
        return fetched
    path = os.path.join(DATA, "api_prefix", pf)
    if not os.path.exists(path):
        print(f"    ! prefix 파일 없음: {path}")
        return fetched
    pre = json.load(open(path, encoding="utf-8")).get("series", {})
    out = []
    for name, d in fetched:
        old = pre.get(name)
        if not old:
            out.append((name, d))
            continue
        od = {p: v for p, v in old if v is not None}
        common = sorted(set(od) & set(d))
        if len(common) < 4:
            print(f"    ! {name}: 겹치는 시점이 {len(common)}개뿐 — 옛 구간을 붙이지 않음")
            out.append((name, d))
            continue
        first = min(d)
        if spec.get("prefixMode") == "abs":
            # 변동률처럼 0 근처 값: 환산 없이 그대로 잇고, 겹치는 구간은 절대 차이로 검증한다
            tol = spec.get("prefixTol", 0.02)
            dev = max(abs(d[p] - od[p]) for p in common)
            if dev > tol:
                print(f"    ! {name}: 겹치는 구간이 안 맞음 (최대 차이 {dev:.3f}) — 옛 구간을 붙이지 않음")
                out.append((name, d))
                continue
            merged = {p: v for p, v in od.items() if p < first}
            merged.update(d)
            print(f"    + {name}: {min(merged)}부터 이어붙임 (겹침 {len(common)}점, 최대 차이 {dev:.3f})")
            out.append((name, merged))
            continue
        rr = sorted(d[p] / od[p] for p in common if od[p])
        ratio = rr[len(rr) // 2]
        dev = max(abs(d[p] / od[p] / ratio - 1) for p in common if od[p])
        if dev > 0.005:
            print(f"    ! {name}: 겹치는 구간이 상수배로 안 맞음 (최대 {dev*100:.2f}%) — 옛 구간을 붙이지 않음")
            out.append((name, d))
            continue
        merged = {p: round(v * ratio, 4) for p, v in od.items() if p < first}
        merged.update(d)
        print(f"    + {name}: {min(merged)}부터 이어붙임 (환산 ×{ratio:.5f}, 겹침 {len(common)}점, 최대 편차 {dev*100:.2f}%)")
        out.append((name, merged))
    return out


def pp(t, cyc):
    t = str(t)
    if cyc == "M" and len(t) == 6:
        return f"{t[:4]}-{t[4:]}"
    if cyc == "Q" and len(t) > 4:
        return f"{t[:4]} {t[4:].lstrip('0Q') or '1'}Q"
    if cyc == "D" and len(t) == 8:
        return f"{t[:4]}-{t[4:6]}-{t[6:]}"
    return t[:4]


def main():
    prev = []
    if os.path.exists(OUTP):
        try:
            prev = json.load(open(OUTP, encoding="utf-8")).get("items", [])
        except Exception:
            prev = []
    if not KOSIS_KEY:
        print("!! KOSIS_API_KEY 가 비어 있습니다. GitHub Secrets 에 등록하세요.")
        print(f"   기존 data/api.json({len(prev)}건)을 그대로 둡니다.")
        return 0
    if not os.path.exists(REG):
        print("등록된 API 차트가 없습니다. scripts/newchart.py 로 추가하세요.")
        json.dump({"category": "새 데이터", "items": []},
                  open(OUTP, "w", encoding="utf-8"), ensure_ascii=False)
        return 0
    reg = json.load(open(REG, encoding="utf-8"))
    today = datetime.date.today().isoformat()
    # 최근 업데이트 정렬용: 날짜만 쓰면 같은 날 바뀐 것들의 순서가 파일 순서로 밀린다.
    # KST 분 단위 시각까지 적어 실제 시간순으로 서게 한다. changelog 의 date 는 날짜 그대로.
    stamp = __import__("datetime").datetime.now(
        __import__("datetime").timezone(__import__("datetime").timedelta(hours=9))
    ).strftime("%Y-%m-%d %H:%M")
    # 직전 성공본. 값이 그대로면 updated 를 다시 찍지 않으려고 들고 있는다.
    prevmap = {it.get("slide"): it for it in prev}
    try:
        IDS = json.load(open(os.path.join(DATA, "ids.json"), encoding="utf-8"))
    except Exception:
        IDS = {}
    items, errs = [], 0
    streak = 0                               # 연속 실패 — 3번 연달아 실패하면 KOSIS 장애로 보고 그만둔다
    for key, c in reg.items():
        if c.get("disabled"):
            continue
        if streak >= 3:
            print(f"  · {key} 건너뜀 (KOSIS 연속 실패)")
            errs += 1
            continue
        if c.get("tblScan") and c.get("provider") != "ecos":
            t2 = resolve_tbl(c)
            if t2 != c.get("tblId"):
                c = {**c, "tblId": t2,
                     "sourceUrl": re.sub(r"tblId=[A-Za-z0-9_]+", "tblId=" + t2,
                                         c.get("sourceUrl", ""))}
        parts = c.get("series") or [{"name": c["title"]}]
        fetched = []
        try:
            for part in parts:
                spec = {**c, **{k: v for k, v in part.items() if k != "name"}}
                ser = ecos_series(spec) if spec.get("provider") == "ecos" else kosis_series(spec)
                fetched.append((part.get("name") or c["title"], dict(ser)))
        except Exception as e:
            print(f"  ✗ {key} {c['title']}: {str(e)[:60]}")
            errs += 1
            streak += 1
            continue
        streak = 0
        fetched = chain_prefix(fetched, c)
        periods = sorted(set().union(*[d.keys() for _, d in fetched]))
        if len(periods) < 2:
            continue
        sc = c.get("scale", 1) or 1
        cyc = c.get("cycle", "Y")
        labels = [pp(p, cyc) for p in periods]
        names = [n for n, _ in fetched]
        series = [[None if d.get(p) is None else round(d[p] * sc, 6) for p in periods] for _, d in fetched]
        # 값이 하나도 안 바뀌었으면 updated 를 건드리지 않는다.
        # 매번 새로 찍으면 (1) data/api.json 이 매 실행마다 달라져 자동 커밋이 쌓이고
        # (2) 사이트의 '최근 업데이트'가 바뀌지도 않은 차트로 채워진다.
        p0 = prevmap.get(key)
        unchanged = bool(p0) and p0.get("labels") == labels \
            and p0.get("series") == series and p0.get("seriesNames") == names
        # id 를 항목 안에 적어 둔다. 없으면 build.py 가 ids.json 에만 배정하고,
        # cNNNN 키로 쓴 overrides 가 조용히 먹지 않는다(단위와 비고가 사라진다).
        cid = (p0 or {}).get("id") or IDS.get("S\x1f%s\x1f%s" % (key, c["title"]))
        items.append({
            "slide": key,
            **({"id": cid} if cid else {}),
            "title": c["title"],
            "category": c.get("category", "새 데이터"),
            # 겹낫표는 쓰지 않는다. 문장 끝에는 마침표를 찍는다.
            "source": (f"{c.get('source','')} {c.get('table','')}".strip()
                       + (f", 단위: {c['unit']}" if c.get("unit") else "")).rstrip(".") + ".",
            "sourceUrl": c.get("sourceUrl", ""),
            "vizType": c.get("vizType", "line"),
            "labels": labels,
            "seriesNames": names,
            "updated": (p0.get("updated") or stamp) if unchanged else stamp,
            "series": series,
        })
        print(f"  {'·' if unchanged else '●'} {key} {c['title'][:26]:28s} {pp(periods[0],cyc)}~{pp(periods[-1],cyc)} ({len(periods)}개 × {len(fetched)}계열)")
    # 이번에 못 받은 차트는 직전 성공본(data/api.json)의 항목을 그대로 살린다.
    # KOSIS 가 잠깐 죽었다고 이미 나가 있는 임베드 주소가 404 가 되면 안 된다.
    got = {it["slide"] for it in items}
    kept = [it for it in prev if it["slide"] not in got and it["slide"] in reg and not reg[it["slide"]].get("disabled")]
    if kept:
        print(f"  · 이번에 못 받은 {len(kept)}건은 직전 성공본을 유지: " + ", ".join(it["slide"] for it in kept))
        items = sorted(items + kept, key=lambda it: it["slide"])
    if not items and prev:
        print(f"\n!! 수집 0건. 기존 data/api.json({len(prev)}건)을 그대로 둡니다.")
        return 0
    doc = {"category": "새 데이터", "_origin": "api", "items": items}
    txt = json.dumps(doc, ensure_ascii=False, indent=1)
    before = open(OUTP, encoding="utf-8").read() if os.path.exists(OUTP) else None
    if txt == before:
        print(f"\nAPI 차트 {len(items)}건 — 바뀐 값이 없어 data/api.json 을 그대로 둡니다. (실패 {errs})")
        return 0
    open(OUTP, "w", encoding="utf-8").write(txt)
    nchanged = sum(1 for it in items if it.get("updated") == stamp)
    print(f"\nAPI 차트 {len(items)}건 → data/api.json  (값이 바뀐 차트 {nchanged}건, 실패 {errs})")
    print("다음: python3 scripts/build.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
data/*.json (extractor output) -> self-contained interactive site/index.html

Usage:
  python3 generate_site.py <data_dir> <out_html>

Each json in <data_dir> is one extractor output. Its category is taken from
the json's top-level "category" field (set by build.py) or, failing that,
from the filename.
"""
import sys, os, json, glob, shutil

CATEGORIES = [
    "한눈에 보는 한국","노동, 비정규직, 산업재해","인구 구조, 출산","물가와 생활",
    "수출과 무역","젠더와 격차","복지와 사회 안전망","사회","조세와 재정",
    "세계 경제, 식량","정치","금융, 주식, 부동산","복지","기후와 에너지",
    "소비와 물가","지속가능한 성장","기업과 산업","재벌","TMI","미디어와 저널리즘","슬로우팩트북은…"
]

def clean(values):
    return [None if v is None else round(float(v), 4) for v in values]

def load_items(data_dir):
    items = []
    seen = set()  # drop exact-duplicate charts (same title + data), even non-adjacent
    # 손으로 고친 것·자동 갱신분. 열쇠는 차트 id (예 {"c0380": {"series": [...]}}).
    # 예전엔 슬라이드 번호였는데, 덱을 다시 내보낼 때마다 번호가 밀려 열쇠가 어긋났다.
    ov_path = os.path.join(data_dir, "overrides.json")
    overrides = json.load(open(ov_path, encoding="utf-8")) if os.path.exists(ov_path) else {}
    for f in sorted(glob.glob(os.path.join(data_dir, "*.json"))):
        doc = json.load(open(f, encoding="utf-8"))
        if not isinstance(doc, dict) or "items" not in doc:
            continue  # skip ids.json / _report.json / _title_review.json / overrides.json
        fallback = doc.get("category") or os.path.splitext(os.path.basename(f))[0]
        for it in doc.get("items", []):
            ov = overrides.get(it.get("id")) or overrides.get(it.get("slide")) or {}
            if ov:
                it = {**it, **ov}
            # overrides 에 {"drop": true} 를 적으면 사이트에서 내린다.
            # 항목 자체와 ids.json 의 id 는 남겨 둬서 그 id 가 다른 차트에
            # 다시 쓰이지 않게 한다(옛 embed 주소가 엉뚱한 그래프를 가리키면 곤란하다).
            if it.get("drop"):
                continue
            cat = it.get("category") or fallback
            if not it.get("vizType"):
                continue
            labels = it.get("labels") or []
            if len(labels) < 2:
                continue
            raw = it.get("series") or []
            rnames, rkinds, raxes = it.get("seriesNames") or [], it.get("seriesKinds") or [], it.get("seriesAxes") or []
            keep = [i for i, s in enumerate(raw) if any(v is not None for v in s)]
            series = [clean(raw[i]) for i in keep]
            if not series:
                continue
            names = [(rnames[i] if i < len(rnames) else None) for i in keep]
            kinds = [(rkinds[i] if i < len(rkinds) else None) for i in keep]
            axes = [(raxes[i] if i < len(raxes) else None) for i in keep]
            title = it["title"].strip().rstrip(".")
            sig = (title, it["vizType"], len(labels), repr(series))
            if sig in seen:
                continue
            seen.add(sig)
            item = {
                "category": cat, "title": title,
                "source": it.get("source", ""), "sourceUrl": it.get("sourceUrl", ""),
                "vizType": it["vizType"], "labels": labels,
                "seriesNames": names, "series": series, "slide": it.get("slide"),
                # 항목이 data/*.json 에 박아 둔 자기 id 를 그대로 들고 간다.
                # 이게 없으면 assign_ids 가 또 슬라이드+제목으로 발급해 버린다.
                "id": it.get("id"),
                # 단위는 overrides 의 "unit" 을 먼저 보고, 없으면 출처 문자열에서 '단위: …' 를 읽는다.
                "unit": it.get("unit", ""),
                # 강조할 계열(이름 또는 0부터 센 번호). overrides 에서 지정한다.
                "highlight": it.get("highlight"),
                # 계열 색을 직접 지정할 때 쓴다(overrides 의 "seriesColors").
                "seriesColors": top_colors(it) or it.get("seriesColors"),
                # 계열이 하나인 막대 그래프에서 특정 라벨의 막대만 색을 바꿀 때
                # 쓴다(overrides 의 "labelColors": {"KOR": "#c0322f"}).
                "labelColors": it.get("labelColors"),
                # 산점도 전용: xLog 는 가로축 로그, trend 는 최소제곱 추세선.
                "xLog": it.get("xLog"),
                "trend": it.get("trend"),
                # 값의 부호로 막대 색을 가른다(overrides 의
                # "signColors": {"plus":"#2a5ca8","minus":"#c0322f"}).
                # 증감률처럼 0 을 넘나드는 계열에 쓴다. 계열이 하나일 때만 듣는다.
                "signColors": it.get("signColors"),
                # 세로축을 0 이 아닌 데서 끊는다. 0 부터 그리면 변화가 눌려
                # 안 보이는 지표가 있다(지지율처럼 30~60 사이에서만 움직이는 것).
                # 축을 끊으면 변화가 커 보이므로 꼭 필요할 때만 쓴다
                # (overrides 의 "yMin": 20, "yMax": 60).
                "yMin": it.get("yMin"),
                "yMax": it.get("yMax"),
                # 두 축 차트의 오른쪽 축(y1)에도 같은 것을 둔다.
                "y1Min": it.get("y1Min"),
                "y1Max": it.get("y1Max"),
                # 띄엄띄엄 찍힌 전망선을 이어 그릴지 (overrides 의 "spanGaps").
                "spanGaps": bool(it.get("spanGaps")),
                # 콤보에서 막대를 쌓을지 (overrides 의 "stacked").
                "stacked": bool(it.get("stacked")),
                "updated": it.get("updated", ""),
                # 사람이 손본 날짜. 자료 갱신일(updated)과 뜻이 달라 따로 싣는다.
                "revised": it.get("revised", ""),
                # 비고. 출처 한 줄에 다 적기 어려운 메모를 따로 접어 둔다
                # (어느 태그를 썼는지, 어느 해부터 기준이 바뀌었는지 같은 것).
                # 문자열 하나 또는 ["...", "..."] 로 적는다.
                "notes": it.get("notes") or "",
            }
            # 다음 변경 때까지 값이 그대로 유지되는 지표(기준금리 같은 것)는
            # 계단으로 그린다. 비스듬히 이으면 중간에 없던 값이 있었던 것처럼
            # 보인다. overrides 의 "stepped": true 면 모든 계열, [0, 2] 처럼
            # 적으면 그 번호의 계열만. 한 차트에 정책금리와 시장금리가 같이
            # 있으면 정책금리 계열만 켜야 한다. 켠 차트에만 키를 붙인다.
            # 어떤 계열을 다른 계열 위에 그릴지 (overrides 의
            # "front": [1]). 막대와 선이 섞인 차트에서 선이 막대 뒤로
            # 숨는 일을 막는다.
            fr = it.get("front")
            if isinstance(fr, list) and fr:
                item["front"] = [int(x) for x in fr]
            st = it.get("stepped")
            if st is True:
                item["stepped"] = True
            elif isinstance(st, list) and st:
                item["stepped"] = [int(x) for x in st]
            # 범례를 아예 감춘다(overrides 의 "hideLegend": true).
            # 켠 차트에만 키를 붙인다. 늘 붙이면 데이터 파일이 전부 다시 쓰인다.
            if it.get("hideLegend"):
                item["hideLegend"] = True
            if it["vizType"] == "combo":
                item["seriesKinds"], item["seriesAxes"] = kinds, axes
            items.append(item)
    return items

# 선이 열 개를 넘어가면 색이 돌고 돌아 같은 빨강이 셋씩 생긴다. 그때는 상위
# 몇 개만 색을 주고 나머지는 회색으로 깔아야 읽힌다.
#   overrides 의 "topColors": 5        마지막 값 기준 상위 5개
#   overrides 의 "topColors": {"n": 5, "by": "max"}   구간 최고값 기준
# 회색(#6e6e6e)은 빼 둔다. 나머지를 깔 회색과 헷갈리기 때문이다.
# 파랑 둘(#2f5e8e, #1f8fd6)이 나란히 뽑히지 않게 순서를 벌려 둔다.
PALETTE_PY = ["#2f5e8e", "#c0322f", "#f5a623", "#7aa86f",
              "#9a6fb0", "#1f8fd6"]
MUTED = "#d0d0d0"


def top_colors(it):
    """상위 n개만 팔레트 색, 나머지는 회색인 seriesColors 를 만든다."""
    spec = it.get("topColors")
    if not spec:
        return None
    if isinstance(spec, dict):
        n, by = int(spec.get("n", 5)), spec.get("by", "last")
        mute = spec.get("muted", MUTED)
    else:
        n, by, mute = int(spec), "last", MUTED
    sers = it.get("series") or []
    if n < 1 or n >= len(sers):
        return None

    def rank(vals):
        nums = [v for v in vals if isinstance(v, (int, float))]
        if not nums:
            return float("-inf")
        if by == "max":
            return max(nums)
        if by == "sum":
            return sum(nums)
        return nums[-1]          # 기본은 마지막 값

    order = sorted(range(len(sers)), key=lambda i: rank(sers[i]), reverse=True)
    out = [mute] * len(sers)
    for k, i in enumerate(order[:n]):
        out[i] = PALETTE_PY[k % len(PALETTE_PY)]
    return out


SEP = "\x1f"


def assign_ids(items, idpath):
    """Assign each chart a stable id (c0001, ...), persisted in ids.json and
    keyed on category+title so ids survive data fixes. Only renaming a chart
    (or category) changes its id — and thus its embed URL."""
    m = json.load(open(idpath, encoding="utf-8")) if os.path.exists(idpath) else {}
    nums = [int(v[1:]) for v in m.values() if v[1:].isdigit()]
    cnt = max(nums) if nums else 0
    used, seen = {}, {}
    for it in items:
        # 새 열쇠: 슬라이드 + 제목.
        # 예전 열쇠(분류+제목)는 같은 제목이 116쌍 겹쳤고, 겹치는 것끼리는 빌드
        # 순서로 2·3을 붙였다. 덱에서 차트가 하나 늘거나 줄면 순서가 밀려
        # 임베드 주소가 다른 차트를 가리켰다. 슬라이드를 열쇠에 넣으면 그 일이 없다.
        nb = "S" + SEP + str(it.get("slide")) + SEP + it["title"]
        nkey, k = nb, 2
        while nkey in seen:                     # 한 슬라이드에 같은 제목이 둘 (3쌍)
            nkey = nb + SEP + str(k); k += 1
        seen[nkey] = 1

        # 예전 열쇠 — 이미 나간 임베드 주소를 그대로 물려받으려고 계산한다
        base = it["category"] + SEP + it["title"]
        okey, k = base, 2
        while okey in used:
            okey = base + SEP + str(k); k += 1
        used[okey] = 1

        if it.get("id"):
            m.setdefault(nkey, it["id"])        # 항목이 자기 id 를 들고 있으면 그것이 정본
        elif nkey in m:
            it["id"] = m[nkey]
        elif okey in m:                         # 이번 빌드에서 새 열쇠로 옮겨 적는다
            m[nkey] = m[okey]
            it["id"] = m[nkey]
        else:
            cnt += 1
            m[nkey] = f"c{cnt:04d}"
            it["id"] = m[nkey]
        m.setdefault(okey, it["id"])            # 예전 열쇠도 남겨 되돌릴 수 있게 한다
    json.dump(m, open(idpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

def write_if_changed(path, text):
    """내용이 같으면 건드리지 않는다.

    빌드는 매번 1,800장을 전부 다시 쓴다. 내용이 같아도 새로 쓰면 mtime 이 바뀌고,
    rsync 는 크기와 mtime 으로 비교하므로 한 장만 고쳐도 3,600여 개 25MB 를 통째로
    다시 올리게 된다. 쓰기 전에 대조해서 달라진 것만 쓴다.
    """
    try:
        with open(path, encoding="utf-8") as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return True


def build(data_dir, outp):
    items = load_items(data_dir)
    assign_ids(items, os.path.join(data_dir, "ids.json"))
    # category nav follows the deck's own section order (first appearance)
    cats = []
    for it in items:
        if it["category"] and it["category"] not in cats:
            cats.append(it["category"])
    if not cats:
        cats = CATEGORIES
    if any(it.get("updated") for it in items):
        cats = ["최근 업데이트"] + cats
    site_dir = os.path.dirname(outp) or "."
    os.makedirs(site_dir, exist_ok=True)
    # Chart.js 를 저장소에서 복사해 함께 배포한다.
    # CDN 하나가 죽으면 차트 전체가 빈 화면이 되던 문제를 없앤다 (CDN 은 대체 경로로만 남김).
    _vend = os.path.join(site_dir, "vendor")
    os.makedirs(_vend, exist_ok=True)
    _src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        "assets", "chart.umd.min.js")
    if os.path.exists(_src):
        shutil.copyfile(_src, os.path.join(_vend, "chart.umd.min.js"))
    else:
        print("!! assets/chart.umd.min.js 가 없습니다. CDN 대체 경로로만 동작합니다.")
    # 공유 카드에 적히는 차트 수. 빌드할 때마다 실제 수로 바뀐다.
    nfmt = f"{len(items):,}"
    html = TEMPLATE.replace("__CORE__", CORE_JS) \
                   .replace("__N__", nfmt) \
                   .replace("__DATA__", json.dumps(items, ensure_ascii=False)) \
                   .replace("__CATS__", json.dumps(cats, ensure_ascii=False))
    write_if_changed(outp, html)
    # embeddable single-chart player (iframe) + full-view page (chart.html)
    write_if_changed(os.path.join(site_dir, "embed.html"),
                     EMBED_TEMPLATE.replace("__CORE__", CORE_JS))
    write_if_changed(os.path.join(site_dir, "chart.html"),
                     VIEW_TEMPLATE.replace("__CORE__", CORE_JS).replace("__N__", nfmt))
    write_if_changed(os.path.join(site_dir, "cats.json"),
                     json.dumps(cats, ensure_ascii=False))
    embdir = os.path.join(site_dir, "embed")
    os.makedirs(embdir, exist_ok=True)
    # 같은 내용을 d/<id>.js 로도 내보낸다. 슬로우뉴스 서버가 .json 을 막고 있어
    # 그쪽이 실제로 읽히는 경로다. .json 은 깃허브 미러와 외부 이용자를 위해 남긴다.
    jsdir = os.path.join(site_dir, "d")
    os.makedirs(jsdir, exist_ok=True)
    current, curjs, changed = set(), set(), 0
    for it in items:
        blob = json.dumps(it, ensure_ascii=False)
        fn = it["id"] + ".json"
        current.add(fn)
        changed += write_if_changed(os.path.join(embdir, fn), blob)
        jn = it["id"] + ".js"
        curjs.add(jn)
        changed += write_if_changed(os.path.join(jsdir, jn), "__FB__(" + blob + ")")
    # prune embeds for charts that were deleted/renamed in the source deck
    removed = 0
    for old in glob.glob(os.path.join(embdir, "*.json")):
        if os.path.basename(old) not in current:
            try:
                os.remove(old); removed += 1
            except OSError:
                pass
    for old in glob.glob(os.path.join(jsdir, "*.js")):
        if os.path.basename(old) not in curjs:
            try:
                os.remove(old); removed += 1
            except OSError:
                pass
    print(f"items={len(items)} \u00b7 \ubc14\ub01c \ub370\uc774\ud130 \ud30c\uc77c {changed}\uac1c \u00b7 \uc9c0\uc6b4 \uac83 {removed}\uac1c")
    return items

TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>슬로우팩트북 — 한국 사회를 숫자로 읽다</title>
<link rel="canonical" href="https://slownews.net/factbook/">
<meta name="description" content="한국 사회를 숫자로 읽습니다. 슬로우뉴스가 모으고 다듬은 __N__개 그래프, 출처와 원자료까지.">
<link rel="license" href="https://creativecommons.org/licenses/by/4.0/deed.ko">
<meta property="og:site_name" content="슬로우팩트북">
<meta property="og:type" content="website">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="슬로우팩트북 — 한국 사회를 숫자로 읽다">
<meta property="og:description" content="한국 사회를 숫자로 읽습니다. 슬로우뉴스가 모으고 다듬은 __N__개 그래프, 출처와 원자료까지.">
<meta property="og:url" content="https://slownews.net/factbook/">
<meta property="og:image" content="https://slownews.net/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="슬로우뉴스">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="슬로우팩트북 — 한국 사회를 숫자로 읽다">
<meta name="twitter:description" content="한국 사회를 숫자로 읽습니다. 슬로우뉴스가 모으고 다듬은 __N__개 그래프, 출처와 원자료까지.">
<meta name="twitter:image" content="https://slownews.net/og.png">
<script src="vendor/chart.umd.min.js"></script>
<script>window.Chart||document.write('<scr'+'ipt src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"><\/scr'+'ipt>')</script>
<style>
:root{--blue:#2f5e8e;--red:#c0322f;--gray:#b3b3b3;--orange:#f5a623;--ink:#1a1a1a;--line:#e6e6e6;}
*{box-sizing:border-box;} body{margin:0;font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic",-apple-system,sans-serif;color:var(--ink);background:#fafafa;}
header{padding:22px 28px;border-bottom:1px solid var(--line);background:#fff;display:flex;align-items:baseline;gap:16px;flex-wrap:wrap;position:sticky;top:0;z-index:40;}
header h1{font-size:24px;margin:0;font-weight:800;letter-spacing:-.5px;}
header .sub{color:#888;font-size:13px;}
.layout{display:flex;min-height:calc(100vh - 67px);}
aside{width:212px;flex-shrink:0;border-right:1px solid var(--line);background:#fff;padding:16px 0;overflow-y:auto;position:sticky;top:67px;height:calc(100vh - 67px);}
aside .cat{padding:9px 22px;font-size:14px;cursor:pointer;color:#444;border-left:3px solid transparent;}
aside .cat:hover{background:#f2f5f9;}
aside .cat.active{border-left-color:var(--blue);color:var(--blue);font-weight:700;background:#f2f5f9;}
aside .cat .cnt{color:#bbb;font-size:12px;float:right;} aside .cat.empty{color:#c8c8c8;}
main{flex:1;padding:20px 22px;}
.toolbar{display:flex;gap:12px;align-items:center;margin-bottom:20px;flex-wrap:wrap;}
#search{flex:1;min-width:220px;padding:10px 14px;border:1px solid #ddd;border-radius:8px;font-size:14px;outline:none;}
#search:focus{border-color:var(--blue);} .count{color:#999;font-size:13px;}
/* 컬럼 수를 화면 폭(media query)이 아니라 본문 영역 폭에 맡긴다. 사이드바가
   빠진 실제 폭으로 계산되므로 맥북 13"(1280)에서도 4컬럼이 들어간다. */
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(230px,100%),1fr));gap:12px;}
.card canvas{max-width:100%;}
.menu-btn{display:none;background:none;border:1px solid var(--line);border-radius:7px;padding:4px 11px;font-size:16px;cursor:pointer;line-height:1;}
.scrim{display:none;}
@media(max-width:820px){
  header{position:sticky;top:0;z-index:30;padding:14px 16px;}
  .menu-btn{display:inline-block;}
  .layout{display:block;}
  aside{position:fixed;top:0;left:0;height:100vh;z-index:40;transform:translateX(-100%);transition:transform .2s ease;box-shadow:2px 0 14px rgba(0,0,0,.18);}
  body.nav-open aside{transform:translateX(0);}
  body.nav-open .scrim{display:block;position:fixed;inset:0;background:rgba(0,0,0,.35);z-index:35;}
  main{padding:16px;}
  .grid{grid-template-columns:minmax(0,1fr);}
}
/* 그리드 칸 안에서 카드가 내용(캔버스)의 고유 폭에 밀려 넘치지 않도록 min-width 를 0 으로.
   이게 없으면 화면을 좁힐 때 카드가 안 줄고 가로 스크롤이 생긴다. */
.card{cursor:pointer;transition:box-shadow .15s,transform .15s;position:relative;min-width:0;overflow:hidden;background:#fff;border:1px solid var(--line);border-radius:10px;padding:12px 14px 10px;box-shadow:0 1px 3px rgba(0,0,0,.03);}
.embed-btn{position:absolute;top:9px;right:9px;font-size:10px;color:#bbb;background:#f6f6f6;border:1px solid #eaeaea;border-radius:5px;padding:2px 7px;cursor:pointer;opacity:0;transition:opacity .15s;}
.card:hover .embed-btn,.embed-btn:focus{opacity:1;}
.embed-btn:hover{color:var(--blue);border-color:var(--blue);}
#toast{position:fixed;bottom:26px;left:50%;transform:translateX(-50%);background:#222;color:#fff;padding:9px 18px;border-radius:8px;font-size:13px;opacity:0;pointer-events:none;transition:opacity .2s;z-index:50;}
#toast.show{opacity:.95;}
.card h2{font-size:18px;line-height:1.3;margin:0 0 2px;font-weight:700;letter-spacing:-.3px;}
.card h2 a{color:inherit;text-decoration:none;}
.card h2 a:hover{color:var(--blue);text-decoration:underline;}
.card:hover{box-shadow:0 4px 14px rgba(0,0,0,.09);transform:translateY(-1px);}
.card .tag,.card h2 a,.card .legendbar .lg.pick{cursor:pointer;}
.legendbar .lg.pick:empty,.legendbar .lg.pick i:only-child{min-width:14px;}
.stamp{color:#bbb;white-space:nowrap;}
.card .meta{font-size:12.5px;color:#999;margin-bottom:7px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;}
.card .tag{display:inline-block;font-size:10px;color:var(--blue);background:#eaf1f9;padding:1px 7px;border-radius:20px;margin-bottom:5px;cursor:pointer;}
.card .tag:hover{background:#d7e6fa;}
.chartbox{position:relative;width:100%;min-width:0;aspect-ratio:16/9;}
/* 캔버스를 상자에 절대 배치해 상자가 높이의 주인이 되게 한다. 그러지 않으면
   창을 좁혔다 넓힐 때 캔버스가 직전 높이를 그대로 들고 있어 세로가 안 따라온다. */
.chartbox>canvas{position:absolute;inset:0;width:100%!important;height:100%!important;}

.legendbar{display:flex;flex-wrap:wrap;justify-content:flex-end;align-items:center;gap:2px 9px;height:16px;overflow:hidden;margin:1px 0 4px;}

.legendbar .lg.pick{cursor:pointer;}
.legendbar .lg.pick:empty,.legendbar .lg.pick i:only-child{min-width:14px;}
.legendbar .lg.dim{opacity:.32;}
.legendbar .lg{display:inline-flex;align-items:center;gap:4px;font-size:10px;color:#666;white-space:nowrap;}
.legendbar .lg i{width:9px;height:9px;border-radius:2px;flex:0 0 auto;}
.empty-state{color:#aaa;padding:60px;text-align:center;font-size:15px;}
footer{padding:18px 28px;color:#aaa;font-size:12px;border-top:1px solid var(--line);background:#fff;}
</style></head><body>
<header><button class="menu-btn" id="menuBtn" aria-label="목차 열기">☰</button><h1>슬로우팩트북<span style="color:var(--blue)">.</span></h1>
<span class="sub">슬로우뉴스의 데이터 아카이브입니다.</span></header>
<div class="scrim" id="scrim"></div>
<div class="layout"><aside id="sidebar"></aside>
<main><div class="toolbar"><input id="search" type="text" placeholder="제목이나 출처로 검색"><span class="count" id="count"></span></div>
<div class="grid" id="grid"></div></main></div>
<footer id="foot"></footer>
<script>
const ITEMS = __DATA__;
const CATEGORIES = __CATS__;
__CORE__
let activeCat=null,query="",charts=[];
const grid=document.getElementById("grid"),sidebar=document.getElementById("sidebar"),
      countEl=document.getElementById("count"),searchEl=document.getElementById("search");
const RECENT="최근 업데이트";
// 페이지를 열 때마다 한 번 섞어 둔다. 1,800개를 늘 같은 순서로 보여주면 앞쪽 몇십 개만
// 눈에 띄고 나머지는 영영 안 보인다. 같은 방문 안에서는 순서가 유지돼야 스크롤이 튀지
// 않으므로, 불러올 때 한 번만 섞고 그 순서를 기억한다.
(function(){
  for(let i=ITEMS.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[ITEMS[i],ITEMS[j]]=[ITEMS[j],ITEMS[i]];}
  ITEMS.forEach((it,i)=>{it._r=i;});
})();
function filtered(){
  let r=ITEMS.filter(it=>(!activeCat||(activeCat===RECENT?!!it.updated:it.category===activeCat))&&(!query||(it.title+it.category+it.source).toLowerCase().includes(query.toLowerCase())));
  // 최근 업데이트는 갱신 시각 내림차순, 나머지는 이번 방문의 무작위 순서.
  if(activeCat===RECENT)r=r.slice().sort((a,b)=>String(b.updated||"").localeCompare(String(a.updated||"")));
  else r=r.slice().sort((a,b)=>a._r-b._r);
  return r;
}
function renderSidebar(){
  sidebar.innerHTML="";
  const all=document.createElement("div");all.className="cat"+(activeCat===null?" active":"");
  all.innerHTML=`전체 <span class="cnt">${ITEMS.length}</span>`;all.onclick=()=>{activeCat=null;render();closeNav();};sidebar.appendChild(all);
  CATEGORIES.forEach(c=>{const n=(c===RECENT?ITEMS.filter(it=>!!it.updated):ITEMS.filter(it=>it.category===c)).length;const el=document.createElement("div");
    el.className="cat"+(activeCat===c?" active":"")+(n===0?" empty":"");
    el.innerHTML=`${dot(c)} <span class="cnt">${n||""}</span>`;el.onclick=()=>{activeCat=c;render();closeNav();};sidebar.appendChild(el);});
}
let observer=null;
function render(){
  charts.forEach(c=>c.destroy());charts=[];
  if(observer)observer.disconnect();
  renderSidebar();
  const items=filtered();countEl.textContent=`${items.length}개 항목`;grid.innerHTML="";
  if(!items.length){grid.innerHTML='<div class="empty-state">해당 조건의 항목이 없습니다.</div>';return;}
  // lazy render: only build a chart when its card scrolls near the viewport
  observer=new IntersectionObserver((entries)=>{
    entries.forEach(e=>{
      if(!e.isIntersecting)return;
      const cv=e.target.querySelector("canvas");
      if(cv && !cv.dataset.done){cv.dataset.done="1";
        try{const ch=buildChart(cv,items[+cv.dataset.idx]);charts.push(ch);
            wireLegend(e.target.querySelector(".legendbar"),()=>ch);}catch(err){console.error(err);}}
      observer.unobserve(e.target);
    });
  },{rootMargin:"300px"});
  items.forEach((it,i)=>{
    const card=document.createElement("div");card.className="card";
    // 슬라이드 번호는 원본 덱을 추적하려고 달아 둔 내부 표시다. 읽는 사람에게는
    // 아무 뜻이 없으므로 카드에 보이지 않게 하고, 속성으로만 남겨 둔다.
    const st=stampText(it);
    const meta=(it.source?dot(it.source):"")+(st?' <span class="stamp">('+st+')</span>':"");
    card.innerHTML=`<div class="tag" data-cat="${String(it.category).replace(/"/g,'&quot;')}" title="이 카테고리 보기">${dot(it.category)}</div><h2><a href="chart.html?id=${it.id}" title="크게 보기">${dot(it.title||it.source||"제목 없음")}</a></h2><div class="meta" data-slide="${it.slide||''}">${meta}</div><div class="legendbar">${legendHTML(it)}</div><div class="chartbox"><canvas data-idx="${i}"></canvas></div>`;
    grid.appendChild(card);observer.observe(card);
  });
}
function toast(m){let t=document.getElementById("toast");if(!t){t=document.createElement("div");t.id="toast";document.body.appendChild(t);}t.textContent=m;t.className="show";clearTimeout(t._t);t._t=setTimeout(()=>t.className="",1800);}
function copyEmbed(id){
  const url=new URL("embed.html?id="+id, location.href).href;
  const code=`<iframe src="${url}" style="border:0;width:100%;aspect-ratio:4/3;min-height:420px;max-height:620px" scrolling="no" loading="lazy"></iframe>`;
  (navigator.clipboard?navigator.clipboard.writeText(code):Promise.reject())
    .then(()=>toast("임베드 코드가 복사되었습니다"))
    .catch(()=>{window.prompt("임베드 코드:",code);});
}
searchEl.addEventListener("input",e=>{query=e.target.value;render();});
// click a card's category chip -> filter to that category
grid.addEventListener("click",e=>{
  const t=e.target.closest(".tag");
  if(t&&t.dataset.cat){activeCat=t.dataset.cat;query="";searchEl.value="";render();window.scrollTo({top:0});return;}
  if(e.target.closest(".legendbar"))return;      // 범례는 계열 고르기로 쓴다
  if(e.target.closest("a"))return;               // 제목 링크는 원래대로
  // 카드 아무 데나 눌러도 그 차트로 들어간다
  const card=e.target.closest(".card"); if(!card)return;
  const a=card.querySelector("h2 a");
  if(a) location.href=a.getAttribute("href");
});
function closeNav(){document.body.classList.remove("nav-open");}
document.getElementById("menuBtn").onclick=()=>document.body.classList.toggle("nav-open");
document.getElementById("scrim").onclick=closeNav;
// deep-link from chart pages: ?cat=...&q=...
const _p=new URLSearchParams(location.search);
if(_p.get("cat")&&CATEGORIES.includes(_p.get("cat")))activeCat=_p.get("cat");
if(_p.get("q")){query=_p.get("q");searchEl.value=query;}
document.getElementById("foot").innerHTML=`총 ${ITEMS.length}개 인포그래픽, ${CATEGORIES.length}개 카테고리. <a href="rights.html" style="color:#888">이용 범위</a>: 출처를 밝히면 자유롭게 쓸 수 있습니다(CC BY 4.0)`;
render();
</script></body></html>"""

# ---- shared chart-rendering core, injected into both the site and embed pages ----
CORE_JS = r"""
// 최종 갱신 표시. updated 는 자료가 바뀐 날, revised 는 표기만 손본 날이다.
// 둘 중 늦은 쪽을 날짜까지만 보여 준다. 도장이 없으면 아무것도 적지 않는다
// (키노트에서 옮겨만 오고 손댄 적 없는 차트가 아직 많다).
function stampText(it){
  const u=String((it&&it.updated)||""), r=String((it&&it.revised)||"");
  const d=(u>r?u:r).slice(0,10);
  return d?"최종 업데이트: "+d:"";
}
// 기본색은 짙은 파랑. 흰 배경 대비 6.8:1 이라 가는 선으로 그려도 또렷하다.
// 강조색 #fdad00 은 1.9:1 밖에 안 돼 본문 색으로는 못 쓴다 — 짚어야 할 계열 하나에만 쓴다.
// overrides 에 {"highlight": "계열이름"} 또는 {"highlight": 2}(번째) 를 적으면 그 계열이 강조색이 된다.
const PALETTE = ["#2f5e8e","#c0322f","#f5a623","#1f8fd6","#6e6e6e","#7aa86f","#9a6fb0"];
const ACCENT = "#fdad00";
// 정당은 색이 곧 뜻이다. 민주당 계열은 파랑, 국민의힘 계열은 빨강으로 고정한다.
// 계열 이름(또는 파이 항목 이름)에 아래 말이 들어 있으면 순서와 상관없이 그 색을 쓴다.
const PARTY_COLOR = [
  // 대통령 이름이 정당과 같은 차트에 있으면 같은 계열의 짙은 색으로 구분한다.
  // 정당 규칙보다 먼저 봐야 '이재명'이 민주당 파랑에 먹히지 않는다.
  [/이재명|문재인|노무현|김대중/, "#1b3f66"],
  [/윤석열|박근혜|이명박/, "#8f2420"],
  [/국민의힘|자유한국당|새누리|한나라|미래통합|자유선진/, "#c0322f"],
  // 정당 이름 없이 후보 이름만 나오는 차트가 있어 보수 정당 후보를 따로 적어 둔다.
  [/김문수|홍준표/, "#c0322f"],
  // 미국 정당. 공화당 규칙이 없으면 팔레트가 파랑을 집어 민주당과 구분이 안 된다.
  // '민주공화당'은 '민주당'을 품지 않으므로 아래 민주당 규칙과 겹치지 않는다.
  [/^공화당|민주공화당|Republican/i, "#c0322f"],
  [/더불어민주당|민주당|열린우리|새정치민주연합|통합민주|Democratic/, "#4a90d9"],
  [/조국혁신/, "#1f6f8b"], [/개혁신당/, "#e8820c"], [/정의당|진보당/, "#d4a017"],
  [/무당층|없음|모름/, "#9b9b9b"],
  // 이념 성향. 정당 규칙 뒤에 둬야 '진보당'이 여기 먼저 걸리지 않는다.
  // 보수는 빨강, 진보는 파랑, 중도·무응답은 회색으로 고정한다.
  [/^보수[.·\s]*$/, "#c0322f"],
  [/^진보[.·\s]*$/, "#4a90d9"],
  [/^중도(\s*[+＋]\s*무응답)?[.·\s]*$/, "#9b9b9b"],
  // 증감 그래프는 계열이 하나만 남는 경우(전부 감소)도 있어서 색을 고정해 둔다.
  // 그래야 짝이 되는 두 차트를 나란히 놓았을 때 같은 뜻이 같은 색으로 읽힌다.
  [/^증가\.?$/, "#2f5e8e"], [/^감소\.?$/, "#c0322f"],
  // '기타'는 어느 차트에서든 회색. 다만 '기타 종이신문'처럼 뒤에 말이 붙으면
  // 그건 제 몫이 있는 항목이므로 팔레트 색을 준다(같은 차트에 둘 이상 올 수 있다).
  [/^(기타|그\s*외|나머지|무응답|기타등|Other|Others|Etc\.?)[.·\s]*$/i, "#9b9b9b"],
];
// 나라 이름도 색을 고정해 두면 훑어보기 쉽다. 중국과 일본은 빨강으로 두고,
// 둘이 한 차트에 같이 나오면 중국을 주황으로 돌려 구분한다. 정당색만큼 엄격한
// 규칙은 아니어서, 정당·이념 규칙이 먼저 걸리면 그쪽을 따른다.
const CN_RE = /중국|中國|China/i;
const JP_RE = /일본|日本|Japan/i;
function countryColor(name, both){
  const s=String(name==null?"":name).trim();
  if(s===""||s==="None") return null;
  if(JP_RE.test(s)) return "#c0322f";
  if(CN_RE.test(s)) return both?"#e8820c":"#c0322f";
  return null;
}
// 이름을 비워 둔 계열은 "무당층·기권·응답없음"처럼 뜻을 붙이지 않겠다는 표시다.
// 팔레트 색을 주면 하나의 항목처럼 읽히므로 중립 회색으로 고정한다.
const NEUTRAL = "#bfbfbf";
function partyColor(name){
  const s=String(name==null?"":name).trim();
  if(s===""||s==="None") return null;
  for(const [re,c] of PARTY_COLOR){ if(re.test(s)) return c; }
  return null;
}
// i 번째 계열의 색. 정당 이름이면 고정색, 아니면 기본 팔레트.
// 한 차트 안에서 색이 겹치지 않도록, 정당색에 이미 쓰인 색은 팔레트에서 건너뛴다.
// 고정색을 흰색 쪽으로 섞어 밝기만 달리한다. 뜻(진보=남색, 보수=빨강)은 지키면서
// 같은 차트 안의 여러 계열을 구분하려고 쓴다.
function shade(h,t){const n=parseInt(String(h).slice(1),16);
  const m=(v)=>Math.round(v+(255-v)*t);
  return "#"+[m((n>>16)&255),m((n>>8)&255),m(n&255)].map(v=>v.toString(16).padStart(2,"0")).join("");}
function colorsFor(names,highlight){
  const blank=n=>{const s=String(n==null?"":n).trim(); return s===""||s==="None";};
  // 이름 없는 계열은 '뜻을 붙이지 않겠다'는 표시라 회색으로 둔다. 다만 그건
  // 이름 있는 계열과 섞여 있을 때 얘기다. 계열이 전부 이름 없으면(대개 한 줄짜리
  // 그래프) 그냥 기본색으로 그린다.
  const mixed=names.some(n=>!blank(n));
  const fixed=names.map(n=>blank(n)?(mixed?NEUTRAL:null):partyColor(n));
  // 정당색이 붙지 않은 자리에만 나라색을 얹는다.
  const hasCN=names.some(n=>CN_RE.test(String(n==null?"":n)));
  const hasJP=names.some(n=>JP_RE.test(String(n==null?"":n)));
  if(hasCN||hasJP) names.forEach((n,i)=>{
    if(fixed[i]) return;
    const c=countryColor(n, hasCN&&hasJP);
    if(c) fixed[i]=c;
  });
  // 같은 고정색이 한 차트에 여럿이면 선이 겹쳐 보여 못 읽는다(역대 대통령 8명이 그렇다).
  // 색을 버리지 않고 밝기를 단계로 벌려 같은 계열임을 남긴다.
  const dup={};
  fixed.forEach(c=>{ if(c&&c!==NEUTRAL) dup[c]=(dup[c]||0)+1; });
  const seenN={};
  fixed.forEach((c,i)=>{
    if(!c||c===NEUTRAL||dup[c]<2) return;
    const k=(seenN[c]=(seenN[c]||0)+1)-1;
    fixed[i]=shade(c, Math.min(0.56, k*(0.56/Math.max(1,dup[c]-1))));
  });
  // 강조 지정이 있으면 그 자리만 강조색으로 덮는다(고정색보다 우선).
  if(highlight!=null){
    const h=String(highlight).trim();
    names.forEach((n,i)=>{
      if(h===String(i)||h===String(i+1)&&!/^\d$/.test(h)) return;
      if(String(n==null?"":n).trim()===h) fixed[i]=ACCENT;
    });
    const idx=parseInt(h,10);
    if(!isNaN(idx)&&String(idx)===h&&idx>=0&&idx<names.length) fixed[idx]=ACCENT;
  }
  const used=new Set(fixed.filter(Boolean));
  let k=0;
  return fixed.map(c=>{
    if(c) return c;
    while(used.has(PALETTE[k%PALETTE.length])) k++;
    const col=PALETTE[k%PALETTE.length]; k++; return col;
  });
}
// overrides 에 seriesColors 가 있으면 그 자리만 그 색으로 덮는다.
function withFixed(cs,it){
  const f=it&&it.seriesColors;
  return (f&&f.length)?cs.map((c,i)=>f[i]||c):cs;
}
function hexA(h,a){const n=parseInt(h.slice(1),16);return `rgba(${(n>>16)&255},${(n>>8)&255},${n&255},${a})`;}
function dot(s){s=String(s==null?"":s).trim();return (s===""||s.endsWith(".")||s.endsWith("…"))?s:s+".";}
function legendHTML(it){
  if(it.hideLegend) return "";
  let entries=[];
  if(it.vizType==="pie"){const cs=colorsFor(it.labels,it.highlight);entries=it.labels.map((l,i)=>[l,cs[i],i]);}
  else if(it.series.length>1){const cs=withFixed(colorsFor(it.seriesNames,it.highlight),it);
    const nm=it.seriesNames.map(n=>String(n==null?"":n).trim());
    const named=nm.some(n=>n!=="");
    // 이름 있는 계열과 섞여 있을 때는 이름 없는 쪽을 범례에서 뺀다(뜻을 안 붙이겠다는 표시).
    // 전부 이름이 없으면 색칸만 늘어놓는다 — 그래야 계열을 골라 볼 수 있다.
    entries=nm.map((n,i)=>[n,cs[i],i]).filter(([n])=>!named||n!=="");}
  // 원형 차트는 계열이 하나(조각이 여럿)라 계열 이름으로 골라낼 수가 없다.
  // 계열을 번호로 고른다. 이름이 비어 있거나 같은 이름이 둘이어도 어긋나지 않는다.
  const many=entries.length>1&&it.vizType!=="pie";
  return entries.map(([l,c,i])=>`<span class="lg${many?" pick":""}"${many?` data-i="${i}"`:""}><i style="background:${c}"></i>${dot(l)}</span>`).join("");
}
// 아워월드인데이터처럼, 범례를 누르면 그 계열만 또렷하게 두고 나머지는 흐리게 한다.
// 계열이 스물 몇 개씩 되는 그래프는 이게 없으면 사실상 읽을 수가 없다.
function fade(h,a){const n=parseInt(String(h).slice(1),16);
  return `rgba(${(n>>16)&255},${(n>>8)&255},${n&255},${a})`;}
function applyFocus(chart,idx){
  if(!chart||!chart.data)return;
  const ds=chart.data.datasets;
  ds.forEach(d=>{ if(d._c0===undefined){d._c0=d.borderColor;d._b0=d.backgroundColor;d._w0=d.borderWidth;
                   d._o0=(d.order||0);} });
  const on=(idx!==""&&idx!=null);
  // 누적 차트(누적 영역·누적 막대)는 옅게 만드는 방식이 통하지 않는다.
  // 고른 계열이 아래 계열들 높이만큼 떠 있어서 축에 대고 값을 읽을 수 없기 때문이다.
  // 그래서 누적일 때는 나머지를 숨겨 고른 계열이 바닥에서 시작하게 한다.
  const sc=chart.options.scales||{};
  const stacked=Object.keys(sc).some(k=>sc[k]&&sc[k].stacked);
  ds.forEach((d,k)=>{
    const me=(k===Number(idx));
    const base=typeof d._c0==="string"&&d._c0[0]==="#"?d._c0:null;
    if(!on){ d.borderColor=d._c0; d.backgroundColor=d._b0; d.borderWidth=d._w0;
             d.order=d._o0; d.hidden=false; }
    else if(stacked){ d.borderColor=d._c0; d.backgroundColor=d._b0;
                      d.borderWidth=d._w0; d.order=d._o0; d.hidden=!me; }
    else if(me){ d.borderColor=d._c0; d.backgroundColor=d._b0;
                 d.borderWidth=(d._w0||3)+2; d.order=-1; d.hidden=false; }
    else { d.borderColor=base?fade(base,0.14):d._c0;
           d.backgroundColor=base?fade(base,0.10):d._b0;
           d.borderWidth=d._w0; d.order=1; d.hidden=false; }
  });
  // 계열이 많을 때 툴팁이 스물몇 줄로 늘어나는 것도 같이 잡는다
  const o=chart.options.plugins.tooltip;
  if(o){ if(o._f0===undefined)o._f0=chart.options.interaction.mode;
    chart.options.interaction.mode = on?"nearest":o._f0; }
  chart.update("none");
}
// 범례 막대 하나를 그 옆 캔버스의 차트에 묶는다
function wireLegend(bar,getChart){
  if(!bar)return;
  bar.addEventListener("click",e=>{
    const t=e.target.closest(".lg.pick"); if(!t)return;
    const cur=bar.dataset.focus||"";
    const next=(cur===t.dataset.i)?"":t.dataset.i;
    bar.dataset.focus=next;
    bar.querySelectorAll(".lg").forEach(x=>x.classList.toggle("dim",next!==""&&x.dataset.i!==next));
    applyFocus(getChart(),next===""?null:next);
  });
}
function blank(x){return (x==null||x==="None"||x==="none")?"":String(x);}
// 가로축 눈금. 라벨이 2026-09 처럼 시점을 다 적고 있으면 그대로 다 찍으면 빽빽하므로
// '연도가 바뀌는 자리'에만 연도를 찍는다. 점이 적을 때(3년 이하)는 분기마다 월까지 찍는다.
// 라벨이 연도만 반복하는 옛 자료는 예전처럼 값이 바뀌는 자리에만 찍는다.
const YM=/^((?:19|20)\d{2})[-./](\d{2})$/;
const YMD=/^((?:19|20)\d{2})[-./](\d{2})[-./](\d{2})$/;
function sparseTick(it){
  const L=it.labels.map(blank);
  // 2026-02-01 처럼 날짜까지 적힌 라벨은 '달이 바뀌는 자리'에 YY.MM 을 찍는다.
  const ymd=L.map(x=>String(x).match(YMD));
  const isYMD=ymd.filter(Boolean).length>=L.length*0.8;
  const ym=isYMD?ymd:L.map(x=>String(x).match(YM));
  const isYM=ym.filter(Boolean).length>=L.length*0.8;
  // 눈금을 붙일 후보(연이 바뀌는 지점, 또는 범주가 바뀌는 지점)를 미리 뽑아둔다.
  // autoSkip 에 맡기면 Chart.js 가 전체 인덱스 기준으로 건너뛰어서
  // 빈 문자열만 골라가고 축이 텅 비는 일이 생긴다.
  // 달이 바뀌는 자리와 해가 바뀌는 자리를 따로 뽑는다.
  const mMarks=[], yMarks=[];
  for(let i=0;i<L.length;i++){
    if(!ym[i])continue;
    if(i===0||!ym[i-1]||ym[i-1][2]!==ym[i][2]||ym[i-1][1]!==ym[i][1])mMarks.push(i);
    if(i===0||!ym[i-1]||ym[i-1][1]!==ym[i][1])yMarks.push(i);
  }
  // 기간이 3년 안쪽이면 YY.MM 으로 달까지, 그보다 길면 연도만 찍는다.
  // (2025-06 ~ 2026-10 처럼 짧은 구간에서 연도만 찍으면 같은 숫자가 반복된다)
  const byMonth = isYM && mMarks.length<=36;
  let marks;
  if(isYM){ marks = byMonth?mMarks:yMarks; }
  else { marks=[]; for(let i=0;i<L.length;i++){ if(i===0||L[i]!==L[i-1])marks.push(i); } }
  const at=new Map(marks.map((v,i)=>[v,i]));
  return function(val,index){
    const k=at.get(index); if(k===undefined)return "";
    const w=(this&&this.chart&&this.chart.width)||800;
    const target=Math.max(4,Math.min(24,Math.floor(w/72)));
    const step=Math.max(1,Math.ceil(marks.length/target));
    if(k%step!==0)return "";
    if(!isYM) return L[index];
    return byMonth?`${ym[index][1].slice(2)}.${ym[index][2]}`:ym[index][1];
  };
}
// 눈금 글자 크기. 가로축과 세로축을 같은 크기로 두고, 차트가 클수록 조금 키운다.
// (목차 카드는 230px 안팎이라 10, 개별 페이지는 1000px 넘어가므로 13)
function tickFont(ctx){
  const w=(ctx&&ctx.chart&&ctx.chart.width)||800;
  return {size: w>=900?13:(w>=600?12:(w>=420?11:10))};
}
// 가로막대의 항목 이름은 수가 많아 한 단계 작게 간다.
function tickFontSm(ctx){
  const w=(ctx&&ctx.chart&&ctx.chart.width)||800;
  return {size: w>=900?12:(w>=600?11:(w>=420?10:9))};
}
// 퍼센트 차트에서 세로축이 100 을 넘어가지 않게 한다.
// 비중 그래프는 합이 100 인데 Chart.js 가 눈금을 올려 잡아 120 까지 그리는 일이 있다.
// 값이 100 에 가까울 때만(85 이상) 100 으로 못박는다 — 지지율처럼 40 대에서 노는
// 그래프까지 0~100 으로 펴면 오히려 읽기 나빠진다.
// overrides 의 yMin/yMax 를 세로축에 얹는다. pctCap 이 정한 0~100 보다 뒤에
// 적용해서 손으로 적은 값이 이긴다. 가로 막대(bar)는 값이 x 축에 있어서 여기
// 해당하지 않는다.
function yRange(it){
  const o={};
  if(it&&it.yMin!=null) o.min=it.yMin;
  if(it&&it.yMax!=null) o.max=it.yMax;
  return o;
}
// 오른쪽 축(y1). 두 축 차트에서 지수처럼 0 에서 멀리 떨어진 계열을 끊어 그릴 때 쓴다.
function y1Range(it){
  const o={};
  if(it&&it.y1Min!=null) o.min=it.y1Min;
  if(it&&it.y1Max!=null) o.max=it.y1Max;
  return o;
}
function pctCap(it){
  const u=((it.unit||"")+" "+(it.source||""));
  const st=(it.vizType==="stacked_bar"||it.vizType==="stacked_bar_h"||(it.vizType==="area"&&it.series.length>1));
  // 누적 그래프는 '줄마다 합이 1(또는 100)' 이면 단위가 안 적혀 있어도 구성비다.
  if(st){
    let lo=Infinity,hi=0,cnt=0;
    for(let i=0;i<it.labels.length;i++){
      let t=0,any=false;
      for(const s of it.series){const v=s[i]; if(v!=null){t+=v;any=true;}}
      if(!any)continue;
      cnt++; if(t<lo)lo=t; if(t>hi)hi=t;
    }
    if(cnt>=2){
      // 반올림과 '기타' 누락 때문에 줄마다 합이 98~102 로 흩어지는 자료가 흔하다.
      // 그래도 구성비이므로 축은 100 에서 끊는다(사용자 요청: 상단을 100으로).
      if(lo>=0.97&&hi<=1.03) return 1;
      if(lo>=97&&hi<=103) return 100;
    }
  }
  if(!/%|퍼센트|비중|비율/.test(u)) return null;
  let m=0;
  if(st){
    for(let i=0;i<it.labels.length;i++){
      let t=0; for(const s of it.series){const v=s[i]; if(v!=null)t+=v;}
      if(t>m)m=t;
    }
  }else{
    // 누적이 아닌 그래프는 바닥이 낮을 때만 0~100 으로 편다.
    // 85~95 사이에서만 움직이는 선그래프를 0~100 으로 펴면 변화가 안 보인다.
    let lo=Infinity;
    for(const s of it.series)for(const v of s){if(v==null)continue; if(v>m)m=v; if(v<lo)lo=v;}
    if(lo>30) return null;
  }
  return (m>=85&&m<=(st?103:100.5))?100:null;
}
// 툴팁 숫자. 추출 과정에서 소수점 아래가 네 자리까지 끌려와 "3605.0152" 처럼
// 읽기 힘든 값이 많다. 소수점 아래 한 자리로 끊되, 10 보다 작은 값은 두 자리까지
// 남긴다 — 합계출산율 0.72 를 0.7 로 깎으면 뜻이 달라지기 때문이다.
function fmtVal(v){
  if(v==null||v==="")return "";
  const n=Number(v);
  if(!isFinite(n))return String(v);
  const a=Math.abs(n);
  const d=a>=10?1:2;
  return n.toFixed(d).replace(/\.?0+$/,"")
          .replace(/^(-?\d+)/,m=>Number(m).toLocaleString("ko-KR"));
}
// 가로 막대는 값이 parsed.x 에, 나머지는 parsed.y 에 들어온다.
function tipVal(c){
  const p=c.parsed;
  if(p===null||typeof p!=="object")return p;
  const h=c.chart&&c.chart.options&&c.chart.options.indexAxis==="y";
  return h?p.x:p.y;
}
// 차트 데이터는 d/<id>.js 로 싣는다. 슬로우뉴스 서버가 .json 요청을 403 으로
// 막아 fetch 가 떨어지기 때문이다(같은 폴더의 .js 는 멀쩡히 나온다). 깃허브
// 미러처럼 .json 이 열려 있는 곳도 있으니, 실패하면 예전 경로로 한 번 더 간다.
function loadItem(id){
  return new Promise((ok,no)=>{
    let done=false;
    const hit=function(it){ if(done)return; done=true; ok(it); };
    window.__FB__=hit;
    // 갓 올린 차트를 배포 전에 열면 클라우드플레어가 그때의 응답(차트가
    // 아직 없으니 워드프레스 안내 쪽이 html 로 돌아온다)을 네 시간 동안
    // 물고 있다. 배포가 끝난 뒤에도 같은 주소로는 계속 안 열린다. 그래서
    // 한 번 떨어지면 쿼리를 붙여 엣지 캐시를 건너뛰고 다시 간다.
    const retry=()=>{ if(done)return;
      const v="?r="+Date.now();
      const give=()=>{ if(done)return;
        fetch("embed/"+id+".json"+v,{cache:"no-store"})
          .then(r=>r.ok?r.json():Promise.reject())
          .then(hit,()=>no(new Error("load failed"))); };
      const s2=document.createElement("script");
      s2.src="d/"+encodeURIComponent(id)+".js"+v;
      s2.onerror=give;
      s2.onload=()=>setTimeout(give,0);
      document.head.appendChild(s2);
    };
    const s=document.createElement("script");
    s.src="d/"+encodeURIComponent(id)+".js";
    s.onerror=retry;
    s.onload=()=>setTimeout(retry,0);   // 파일은 받았는데 __FB__ 를 안 부른 경우
    document.head.appendChild(s);
  });
}
// 차트 생성 한 군데로 모아 둔다(카드·개별 페이지·임베드 공통).
function mk(canvas,cfg){
  return new Chart(canvas,cfg);
}
function buildChart(canvas,it){
  const t=it.vizType,labels=it.labels.map(blank);
  const CS=withFixed(colorsFor(it.seriesNames||[],it.highlight),it);
  const ds=it.series.map((vals,i)=>({label:(it.seriesNames[i]||""),data:vals,backgroundColor:CS[i],borderColor:CS[i]}));
  // 막대 하나만 짚어 보여 주려고 계열을 둘로 쪼개 놓은 그래프가 많았다. 그러면
  // 범례에 뜻 없는 이름이 하나 더 생긴다. 계열은 하나로 두고 그 라벨의 막대만
  // 색을 바꾼다 — overrides 의 "labelColors": {"KOR":"#c0322f"}.
  // 오르면 한 색, 내리면 다른 색. 0 은 상승 쪽으로 둔다.
  if(it.signColors && ds.length===1){
    const up=it.signColors.plus||"#2a5ca8", dn=it.signColors.minus||"#c0322f";
    const arr=(ds[0].data||[]).map(v=>(v==null?up:(v<0?dn:up)));
    ds[0].backgroundColor=arr; ds[0].borderColor=arr;
  }
  if(it.labelColors && ds.length===1){
    const lc=it.labelColors, base=CS[0];
    const key=l=>String(l==null?"":l).trim().replace(/[.·]+$/,"");
    // 적어 둔 라벨만 덮는다. 나머지는 앞서 정해진 색(signColors 결과)을 그대로
    // 둔다. 통째로 갈아 끼우면 부호별 색이 같이 지워진다.
    const prev=Array.isArray(ds[0].backgroundColor)?ds[0].backgroundColor:null;
    const arr=it.labels.map((l,i)=>lc[String(l==null?"":l).trim()]||lc[key(l)]
                                   ||(prev?prev[i]:base));
    ds[0].backgroundColor=arr; ds[0].borderColor=arr;
  }
  const unit=(it.unit||"").trim()||(it.source.match(/단위:\s*([^,.]+)/)||[])[1]||"";
  // 두 축 콤보는 계열 이름이 단위를 달고 있다("수출 중량(천 톤)"). 그런 차트에서
  // 전체 단위("천 톤, 달러")를 또 붙이면 "399.8 천 톤, 달러" 가 된다. 이름이
  // 괄호로 끝나면 그 이름을 단위로 믿고 전체 단위는 생략한다.
  const tip={callbacks:{label:c=>{
    const nm=(ds.length>1&&c.dataset.label)?String(c.dataset.label):"";
    const u=/\)\s*\.?$/.test(nm)?"":unit;
    return (nm?`${nm}: `:"")+`${fmtVal(tipVal(c))} ${u}`.trim();
  }}};
  const interaction={mode:"index",intersect:false};
  // 가로 막대는 항목이 세로로 늘어선다. axis 를 일러 주지 않으면 Chart.js 가
  // 가로 위치로 항목을 찾아서, 마우스를 올린 줄과 다른 해의 값을 띄운다.
  const interactionY={mode:"index",intersect:false,axis:"y"};
  const multi=ds.length>1;
  if(t==="combo"){
    const kinds=it.seriesKinds||[],axes=it.seriesAxes||[];
    const dsets=it.series.map((vals,i)=>{const k=kinds[i]||"line",ax=(axes[i]||0),col=CS[i];
      const d={type:(k==="area"?"line":k),label:(it.seriesNames[i]||""),data:vals,borderColor:col,backgroundColor:(k==="bar"?col:hexA(col,0.5)),yAxisID:ax===2?"y2":(ax===1?"y1":"y")};
      // 쌓는 콤보에서 선까지 쌓이면 값이 뒤틀린다. 선은 저마다 다른 더미에 둔다.
      if(it.stacked && k!=="bar") d.stack="line"+i;
      if(k!=="bar"){d.borderWidth=3;d.pointRadius=0;d.pointHoverRadius=4;d.tension=.25;d.fill=(k==="area");
        // 2025·2035·2045… 처럼 띄엄띄엄 찍힌 전망선은 이어 그려야 슬라이드와 같아진다.
        // 점은 기본으로 찍지 않는다. 화면을 줄이면 점이 선을 뒤덮어 모양이 깨진다.
        // 다만 앞뒤가 모두 빈 값인 외톨이 점은 점을 안 찍으면 아예 보이지 않으므로
        // 그 자리에만 찍는다.
        if(it.spanGaps){d.spanGaps=true;
          const lone=vals.map((v,i)=>v!=null&&(i===0||vals[i-1]==null)&&
                                     (i===vals.length-1||vals[i+1]==null));
          if(lone.some(Boolean)) d.pointRadius=lone.map(x=>x?3:0);
        }}else{d.borderWidth=0;}
      return d;});
    // 어떤 계열을 앞에 그릴지 (overrides 의 "front": [1]).
    // Chart.js 는 order 가 작을수록 나중에, 곧 위에 그린다.
    if(Array.isArray(it.front)) it.front.forEach(i=>{ if(dsets[i]) dsets[i].order=-1; });
    return mk(canvas,{type:"bar",data:{labels,datasets:dsets},
      options:{responsive:true,maintainAspectRatio:false,interaction,plugins:{legend:{display:false},tooltip:tip},
        scales:{x:{grid:{display:false},stacked:!!it.stacked,ticks:{autoSkip:false,maxRotation:0,callback:sparseTick(it),font:tickFont}},
          y:{position:"left",stacked:!!it.stacked,ticks:{font:tickFont},...yRange(it)},
          y1:{position:"right",grid:{display:false},ticks:{font:tickFont},...y1Range(it)},
          // 축이 셋인 차트. 세 번째는 오른쪽에 하나 더 세운다. 단위가 서로 다른
          // 계열을 한 그림에 올릴 때 쓰는데, 눈금을 어디에 두느냐로 선의 위치가
          // 정해지는 터라 꼭 필요할 때만 쓴다.
          y2:{position:"right",grid:{display:false},ticks:{font:tickFont},
              display:(it.seriesAxes||[]).some(a=>a===2)}}}});
  }
  if(t==="line"||t==="area"||t==="two_axis"){
    const isArea=(t==="area");
    ds.forEach((d,i)=>{const col=CS[i];
      d.borderColor=col;d.borderWidth=isArea?2.25:3;d.pointRadius=0;d.pointHoverRadius=4;d.tension=.25;
      d.backgroundColor=isArea?hexA(col,0.55):col;
      d.fill=isArea?(i===0?"origin":"-1"):false;
      // 기준금리처럼 다음 변경 때까지 값이 그대로 유지되는 지표는 계단으로
      // 그린다. 비스듬히 이으면 중간에 없던 값이 있었던 것처럼 보인다.
      const st=it.stepped;
      if(st===true||(Array.isArray(st)&&st.indexOf(i)>=0)){
        d.stepped="after";d.tension=0;}
      if(Array.isArray(it.front)&&it.front.indexOf(i)>=0) d.order=-1;});
    const stackY=isArea&&multi;
    return mk(canvas,{type:"line",data:{labels,datasets:ds},
      options:{responsive:true,maintainAspectRatio:false,interaction,plugins:{legend:{display:false},tooltip:tip},
        scales:{x:{grid:{display:false},ticks:{autoSkip:false,maxRotation:0,callback:sparseTick(it),font:tickFont}},y:{stacked:stackY,ticks:{font:tickFont},...((c=>c?{min:0,max:c}:{})(pctCap(it))),...yRange(it)}}}});
  }
  if(t==="bar"||t==="stacked_bar_h"){
    const st=(t==="stacked_bar_h");ds.forEach(d=>d.borderWidth=0);
    return mk(canvas,{type:"bar",data:{labels,datasets:ds},
      options:{indexAxis:"y",responsive:true,maintainAspectRatio:false,
        interaction:interactionY,plugins:{legend:{display:false},tooltip:tip},
        scales:{x:{stacked:st,ticks:{font:tickFont},...((c=>c?{min:0,max:c}:{})(pctCap(it)))},y:{stacked:st,grid:{display:false},ticks:{font:tickFontSm,autoSkip:false}}}}});
  }
  // 산점도 — 라벨이 점 이름, 첫 계열이 가로축 값, 둘째 계열이 세로축 값이다.
  // 단위가 전혀 다른 두 지표를 한 막대에 쌓으면 길이가 뜻을 잃는다. 그럴 때 쓴다.
  if(t==="scatter"){
    const xs=it.series[0]||[], ys=it.series[1]||[];
    const pts=labels.map((l,i)=>({x:xs[i],y:ys[i],name:l}))
                    .filter(p=>p.x!=null&&p.y!=null);
    const xn=(it.seriesNames&&it.seriesNames[0])||"", yn=(it.seriesNames&&it.seriesNames[1])||"";
    // 점마다 색 — labelColors 에 적은 이름만 그 색으로, 크게 그린다.
    // 점이 수백 개인 그림에서 한두 곳만 돋보이게 할 때 쓴다.
    const lc=it.labelColors||null;
    const pc=p=>(lc&&lc[p.name])||CS[0];
    const dot={backgroundColor:lc?pts.map(pc):CS[0],borderColor:lc?pts.map(pc):CS[0],
               pointRadius:lc?pts.map(p=>lc[p.name]?7:3.5):5,
               pointHoverRadius:lc?pts.map(p=>lc[p.name]?10:6):8};
    // 가로축 로그 — 소득처럼 자릿수가 다른 값을 늘어놓을 때. xLog 로 켠다.
    const xlog=!!it.xLog;
    const dss=[Object.assign({data:pts,order:2},dot)];
    // 추세선 — trend 를 켜면 최소제곱으로 직접 긋는다. 로그축이면 로그 공간에서 잰다.
    if(it.trend && pts.length>2){
      const tx=p=>xlog?Math.log(p.x):p.x;
      const n=pts.length, mx=pts.reduce((a,p)=>a+tx(p),0)/n, my=pts.reduce((a,p)=>a+p.y,0)/n;
      let sxy=0,sxx=0; pts.forEach(p=>{const d=tx(p)-mx; sxy+=d*(p.y-my); sxx+=d*d;});
      if(sxx>0){
        const b=sxy/sxx, a=my-b*mx;
        const lo=Math.min(...pts.map(p=>p.x)), hi=Math.max(...pts.map(p=>p.x));
        const line=[]; const N=40;
        for(let k=0;k<=N;k++){
          const x=xlog?Math.exp(Math.log(lo)+(Math.log(hi)-Math.log(lo))*k/N)
                      :lo+(hi-lo)*k/N;
          line.push({x:x,y:a+b*(xlog?Math.log(x):x),name:""});
        }
        dss.push({type:"line",data:line,order:1,borderColor:"#1a1a1a",borderWidth:1.6,
                  pointRadius:0,pointHoverRadius:0,fill:false,tension:0});
      }
    }
    return mk(canvas,{type:"scatter",data:{datasets:dss},
      options:{responsive:true,maintainAspectRatio:false,
        plugins:{legend:{display:false},tooltip:{filter:c=>!!(c.raw&&c.raw.name),
          callbacks:{label:c=>`${c.raw.name}: ${xn} ${fmtVal(c.raw.x)}, ${yn} ${fmtVal(c.raw.y)}`}}},
        scales:{x:Object.assign({title:{display:!!xn,text:xn,font:{size:11}},
                  ticks:{font:tickFont,callback:v=>fmtVal(v)}},xlog?{type:"logarithmic"}:{}),
                y:{title:{display:!!yn,text:yn,font:{size:11}},ticks:{font:tickFont},
                   ...(it.yMin!=null?{min:it.yMin}:{}),...(it.yMax!=null?{max:it.yMax}:{})}}}});
  }
  if(t==="pie"){
    const pieTip={callbacks:{label:c=>`${c.label}: ${fmtVal(c.parsed)} ${unit}`.trim()}};
    return mk(canvas,{type:"doughnut",data:{labels,datasets:[{data:it.series[0],backgroundColor:(cs=>labels.map((_,i)=>cs[i]))(withFixed(colorsFor(labels,it.highlight),it)),borderColor:"#fff",borderWidth:1}]},
      options:{responsive:true,maintainAspectRatio:false,cutout:"60%",plugins:{legend:{display:false},tooltip:pieTip}}});
  }
  const stacked=(t==="stacked_bar");ds.forEach(d=>d.borderWidth=0);
  return mk(canvas,{type:"bar",data:{labels,datasets:ds},
    options:{responsive:true,maintainAspectRatio:false,interaction,plugins:{legend:{display:false},tooltip:tip},
      scales:{x:{stacked,grid:{display:false},ticks:{autoSkip:false,maxRotation:0,callback:sparseTick(it),font:tickFont}},y:{stacked,ticks:{font:tickFont},...((c=>c?{min:0,max:c}:{})(pctCap(it))),...yRange(it)}}}});
}
"""

EMBED_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>슬로우팩트북 차트</title>
<meta name="robots" content="noindex,follow">
<script src="vendor/chart.umd.min.js"></script>
<script>window.Chart||document.write('<scr'+'ipt src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"><\/scr'+'ipt>')</script>
<style>
/* 이 페이지는 iframe 높이에 딱 맞게 짜여 있어 스크롤이 생길 일이 없다. 그런데
   브라우저 확장이 본문 맨 위에 제 막대를 끼워 넣으면 그만큼 넘쳐서 스크롤바가
   생긴다. 넘치는 건 잘라 버린다 — 넘칠 내용이 애초에 없는 페이지다. */
html,body{margin:0;height:100%;overflow:hidden;background:transparent;
  font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic",-apple-system,sans-serif;color:#1a1a1a;}
/* 확장이 끼워 넣은 것이 위로 밀어내지 못하게 본문 상자를 화면에 고정한다.
   바탕은 흰색으로 덮는다. 투명하게 두면 임베드한 쪽 페이지의 글자나
   워터마크가 제목 뒤로 비쳐 보인다(슬로우뉴스 본문에서 그런 일이 있었다). */
#wrap{position:fixed;inset:0;background:#fff;}
#wrap{display:flex;flex-direction:column;height:100%;padding:12px 14px;box-sizing:border-box;}
/* 제목 크기를 임베드 높이에 매단다. vh 는 iframe 자기 높이라, 낮게 넣은
   임베드는 제목이 작게 남아 차트 영역을 뺏기지 않고 크게 넣은 임베드는
   제목이 같이 커진다. 고정 크기로 키우면 400px 짜리 임베드에서 그래프가
   눌린다. */
#title{font-size:clamp(23px,5.5vh,31px);line-height:1.2;font-weight:800;margin:0 0 2px;letter-spacing:-.5px;}
#meta{font-size:clamp(12.5px,2.6vh,15px);color:#999;margin-bottom:6px;}
/* 범례는 줄 수에 맞춰 늘어난다. 높이를 한 줄로 못박아 두면 구 단위
   차트처럼 계열이 스물다섯인 경우 아래쪽 계열이 통째로 잘려 어느 선이
   무엇인지 알 수 없게 된다. 대신 차트가 지나치게 눌리지 않게 네 줄에서
   끊고, 계열이 많으면 글자와 색칩을 줄여 같은 폭에 더 담는다. */
.legendbar{display:flex;flex-wrap:wrap;justify-content:flex-end;align-items:center;gap:3px 12px;max-height:96px;overflow:hidden;margin:0 0 4px;}
.legendbar.many{gap:2px 9px;}
.legendbar.many .lg{font-size:9.5px;gap:3px;}
.legendbar.many .lg i{width:8px;height:8px;}

.legendbar .lg.pick{cursor:pointer;}
.legendbar .lg.pick:empty,.legendbar .lg.pick i:only-child{min-width:14px;}
.legendbar .lg.dim{opacity:.32;}
.legendbar .lg{display:inline-flex;align-items:center;gap:5px;font-size:11px;color:#555;white-space:nowrap;}
.legendbar .lg i{width:11px;height:11px;border-radius:2px;flex:0 0 auto;}
.chartbox{position:relative;flex:1;min-height:0;}
/* 캔버스를 상자에 절대 배치해 상자가 높이의 주인이 되게 한다. 그러지 않으면
   창을 좁혔다 넓힐 때 캔버스가 직전 높이를 그대로 들고 있어 세로가 안 따라온다. */
.chartbox>canvas{position:absolute;inset:0;width:100%!important;height:100%!important;}

#credit{font-size:10px;color:#bbb;text-align:right;margin-top:4px;}
#credit a{color:#bbb;text-decoration:none;}
#credit a:hover{color:#2f5e8e;text-decoration:underline;}
/* 제목을 원본 차트로 가는 고리로 쓴다. 차트 바닥을 통째로 누르게 하면
   마우스오버 수치와 범례 선택이 같이 죽어서 제목과 꼬리말만 고리로 둔다. */
#title a{color:inherit;text-decoration:none;}
#title a:hover{text-decoration:underline;text-decoration-thickness:1px;text-underline-offset:3px;}
</style></head><body>
<div id="wrap">
  <h2 id="title"></h2><div id="meta"></div>
  <div class="legendbar" id="legend"></div>
  <div class="chartbox"><canvas id="cv"></canvas></div>
  <div id="credit">슬로우팩트북</div>
</div>
<style>
.datawrap{margin-top:14px;border:1px solid var(--line);border-radius:10px;background:#fff;overflow:hidden}
.datascroll{max-height:460px;overflow:auto}
#datatable{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
#datatable th{position:sticky;top:0;background:#f4f4f2;color:#555;font-size:11.5px;font-weight:600;
  text-align:right;padding:8px 10px;border-bottom:1px solid var(--line)}
#datatable th:first-child,#datatable td:first-child{text-align:left}
#datatable td{padding:6px 10px;border-bottom:1px solid #f2f2ef;text-align:right}
#datatable tr:hover td{background:#fafaf8}
</style>
<script>
__CORE__
const id=new URLSearchParams(location.search).get("id");
loadItem(id).then(it=>{
  // 임베드를 올려 둔 곳 기준으로 원본 주소를 만든다(슬로우뉴스면 슬로우뉴스로).
  const src=new URL("chart.html?id="+encodeURIComponent(id), location.href).href;
  const esc=t=>String(t).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/"/g,"&quot;");
  document.getElementById("title").innerHTML=
    '<a href="'+esc(src)+'" target="_blank" rel="noopener">'+esc(dot(it.title||it.source||"제목 없음"))+'</a>';
  document.getElementById("meta").textContent=it.source?dot(it.source):"";
  document.getElementById("credit").innerHTML=
    '<a href="'+esc(src)+'" target="_blank" rel="noopener">슬로우팩트북에서 보기 →</a>';
  const _lg=document.getElementById("legend");
  _lg.innerHTML=legendHTML(it);
  // 계열이 열 개를 넘으면 글자를 줄여 같은 폭에 더 담는다.
  if((it.seriesNames||[]).length>10)_lg.classList.add("many");
  const _ch=buildChart(document.getElementById("cv"),it);
  window.CHART=_ch;   // PNG 를 뽑을 때 꺼 둔 계열을 그대로 옮기려고 들고 있는다.
  wireLegend(document.getElementById("legend"),()=>_ch);
  document.title=it.title+" — 슬로우팩트북";
}).catch(()=>{document.getElementById("title").textContent="차트를 불러올 수 없습니다.";});
</script></body></html>"""

VIEW_TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>슬로우팩트북</title>
<link rel="canonical" href="https://slownews.net/factbook/chart.html">
<meta name="description" content="한국 사회를 숫자로 읽습니다. 슬로우뉴스가 모으고 다듬은 __N__개 그래프, 출처와 원자료까지.">
<link rel="license" href="https://creativecommons.org/licenses/by/4.0/deed.ko">
<meta property="og:site_name" content="슬로우팩트북">
<meta property="og:type" content="website">
<meta property="og:locale" content="ko_KR">
<meta property="og:title" content="슬로우팩트북">
<meta property="og:description" content="한국 사회를 숫자로 읽습니다. 슬로우뉴스가 모으고 다듬은 __N__개 그래프, 출처와 원자료까지.">
<meta property="og:url" content="https://slownews.net/factbook/chart.html">
<meta property="og:image" content="https://slownews.net/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="슬로우뉴스">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="슬로우팩트북">
<meta name="twitter:description" content="한국 사회를 숫자로 읽습니다. 슬로우뉴스가 모으고 다듬은 __N__개 그래프, 출처와 원자료까지.">
<meta name="twitter:image" content="https://slownews.net/og.png">
<script src="vendor/chart.umd.min.js"></script>
<script>window.Chart||document.write('<scr'+'ipt src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"><\/scr'+'ipt>')</script>
<style>
:root{--blue:#2f5e8e;--ink:#1a1a1a;--line:#e6e6e6;}
*{box-sizing:border-box;} body{margin:0;font-family:"Pretendard","Apple SD Gothic Neo","Malgun Gothic",-apple-system,sans-serif;color:var(--ink);background:#fafafa;}
header{position:sticky;top:0;z-index:30;display:flex;align-items:center;gap:14px;padding:14px 22px;border-bottom:1px solid var(--line);background:#fff;}
.toc-handle{font-size:14px;color:#555;border:1px solid var(--line);border-radius:7px;padding:5px 12px;cursor:pointer;background:none;}
.toc-handle:hover{color:var(--blue);border-color:var(--blue);}
a.home{font-size:20px;font-weight:800;text-decoration:none;color:var(--ink);letter-spacing:-.4px;}
a.home span{color:var(--blue);}
.hsearch{margin-left:auto;flex:0 1 320px;display:flex;}
.hsearch input{width:100%;padding:8px 13px;border:1px solid var(--line);border-radius:8px;font:inherit;font-size:14px;color:var(--ink);background:#fff;outline:none;}
.hsearch input:focus{border-color:var(--blue);}
.hsearch input::-webkit-search-cancel-button{cursor:pointer;}
@media(max-width:640px){header{flex-wrap:wrap;}.hsearch{order:3;flex-basis:100%;margin-left:0;}}
#toc{position:fixed;top:0;left:0;height:100vh;width:250px;background:#fff;border-right:1px solid var(--line);padding:62px 0 16px;overflow-y:auto;transform:translateX(-100%);transition:transform .2s ease;z-index:40;box-shadow:2px 0 14px rgba(0,0,0,.12);}
#toc.open{transform:translateX(0);}
#toc h3{font-size:12px;color:#aaa;margin:4px 22px 8px;font-weight:600;}
#toc a{display:block;padding:8px 22px;font-size:14px;color:#444;text-decoration:none;}
#toc a:hover{background:#f2f5f9;color:var(--blue);}
.scrim{display:none;position:fixed;inset:0;background:rgba(0,0,0,.3);z-index:35;}
.scrim.open{display:block;}
/* 개별 차트 페이지는 가로를 넓게 쓴다. 월·주 단위로 수백 점이 들어가는 차트가 많아
   폭이 곧 해상도다. 다만 높이가 같이 커지면 화면을 넘기므로 70vh 로 묶는다. */
main{max-width:1680px;margin:0 auto;padding:26px 32px;}
.tag{display:inline-block;font-size:12px;color:var(--blue);background:#eaf1f9;padding:3px 10px;border-radius:20px;margin-bottom:12px;}
h1.title{font-size:54px;font-weight:800;margin:0 0 6px;letter-spacing:-1px;line-height:1.15;}
.meta{font-size:15.5px;color:#999;margin-bottom:14px;}
.legendbar{display:flex;flex-wrap:wrap;justify-content:flex-end;align-items:center;gap:4px 14px;margin:0 0 6px;}

.legendbar .lg.pick{cursor:pointer;}
.legendbar .lg.pick:empty,.legendbar .lg.pick i:only-child{min-width:14px;}
.legendbar .lg.dim{opacity:.32;}
.legendbar .lg{display:inline-flex;align-items:center;gap:6px;font-size:13px;color:#555;white-space:nowrap;}
.legendbar .lg i{width:12px;height:12px;border-radius:2px;flex:0 0 auto;}
/* 높이 상한은 화면이 충분히 높을 때만 뜻이 있다. 가로로 누운 휴대폰(예 844×390)에서는
   70vh 가 273px 이라 차트가 납작한 띠가 된다. 최소 높이를 같이 걸어 둔다. */
.chartbox{position:relative;width:100%;aspect-ratio:16/9;max-height:70vh;min-height:300px;background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px;}
/* 캔버스를 상자에 절대 배치해 상자가 높이의 주인이 되게 한다. 그러지 않으면
   창을 좁혔다 넓힐 때 캔버스가 직전 높이를 그대로 들고 있어 세로가 안 따라온다. */
.chartbox>canvas{position:absolute;inset:0;width:100%!important;height:100%!important;}

@media(min-width:1200px){.chartbox{aspect-ratio:21/9;}}
@media(min-width:1700px){.chartbox{aspect-ratio:12/4;}}
.tag a{color:inherit;text-decoration:none;}
.tag a:hover{text-decoration:underline;}
.actions{margin-top:18px;display:flex;gap:12px;align-items:center;flex-wrap:wrap;}
.back{font-size:13px;color:#888;text-decoration:none;}
.back:hover{color:var(--blue);}
.embed-btn{font-size:13px;color:#555;border:1px solid var(--line);border-radius:7px;padding:6px 12px;cursor:pointer;background:#fff;}
.embed-btn:hover{color:var(--blue);border-color:var(--blue);}
#toast{position:fixed;bottom:26px;left:50%;transform:translateX(-50%);background:#222;color:#fff;padding:9px 18px;border-radius:8px;font-size:13px;opacity:0;pointer-events:none;transition:opacity .2s;z-index:50;}
#toast.show{opacity:.95;}
.licnote{margin:14px 0 0;font-size:12.5px;color:#aaa;}
.licnote a{color:#888;}
@media(max-width:900px){ main{padding:18px 16px;} h1.title{font-size:41px;} .chartbox{aspect-ratio:4/3;max-height:none;min-height:0;} }
@media(max-width:900px) and (orientation:landscape){ .chartbox{aspect-ratio:16/9;} }
</style></head><body>
<header>
  <button class="toc-handle" id="tocBtn">☰ 목차</button>
  <a class="home" href="index.html">슬로우팩트북<span>.</span></a>
  <form class="hsearch" action="index.html" method="get" role="search">
    <input name="q" type="search" placeholder="제목이나 출처로 검색"
           aria-label="차트 검색" autocomplete="off" enterkeyhint="search">
  </form>
</header>
<nav id="toc"><h3>카테고리</h3></nav>
<div class="scrim" id="scrim"></div>
<main>
  <div class="tag" id="tag"></div>
  <h1 class="title" id="title">불러오는 중…</h1>
  <div class="meta" id="meta"></div>
  <div class="legendbar" id="legend"></div>
  <div class="chartbox"><canvas id="cv"></canvas></div>
  <div class="actions">
    <a class="back" href="index.html">← 전체 보기</a>
    <button class="embed-btn" id="pngBtn">⬇ 이미지(PNG)</button>
    <button class="embed-btn" id="imgCopyBtn" hidden>⧉ 이미지 복사</button>
    <button class="embed-btn" id="csvBtn">⬇ 데이터(CSV)</button>
    <button class="embed-btn" id="copyBtn">⧉ 데이터 복사</button>
    <button class="embed-btn" id="tblBtn">▾ 데이터 표</button>
    <button class="embed-btn" id="noteBtn" hidden>📝 비고</button>
    <button class="embed-btn" id="srcBtn" hidden>🔗 출처 링크</button>
    <button class="embed-btn" id="embedBtn">⧉ 임베드 코드 복사</button>
  </div>
  <p class="licnote">출처를 밝히면 영리 목적을 포함해 자유롭게 쓸 수 있습니다. <a href="rights.html">이용 범위</a>, CC BY 4.0</p>
  <div class="datawrap" id="datawrap" hidden><div class="datascroll"><table id="datatable"></table></div></div>
  <div class="srcwrap" id="notewrap" hidden></div>
  <div class="srcwrap" id="srcwrap" hidden></div>
</main>
<style>
.datawrap{margin-top:14px;border:1px solid var(--line);border-radius:10px;background:#fff;overflow:hidden}
.datascroll{max-height:460px;overflow:auto}
/* 출처 링크. 상단 설명줄이 두꺼워지지 않게 버튼으로 접어 둔다. */
.srcwrap{margin-top:14px;border:1px solid var(--line);border-radius:10px;background:#fff;padding:12px 14px;font-size:13px}
.srcwrap a{display:block;color:var(--blue);word-break:break-all;line-height:1.7;text-decoration:none}
#notewrap{color:#444;line-height:1.75;white-space:pre-wrap;word-break:keep-all}
.srcwrap a:hover{text-decoration:underline}
#datatable{width:100%;border-collapse:collapse;font-size:13px;font-variant-numeric:tabular-nums}
#datatable th{position:sticky;top:0;background:#f4f4f2;color:#555;font-size:11.5px;font-weight:600;
  text-align:right;padding:8px 10px;border-bottom:1px solid var(--line)}
#datatable th:first-child,#datatable td:first-child{text-align:left}
#datatable td{padding:6px 10px;border-bottom:1px solid #f2f2ef;text-align:right}
#datatable tr:hover td{background:#fafaf8}
</style>
<script>
__CORE__
const id=new URLSearchParams(location.search).get("id");
const toc=document.getElementById("toc"),scrim=document.getElementById("scrim"),tocBtn=document.getElementById("tocBtn");
const wide=()=>window.innerWidth>820;
function openToc(){toc.classList.add("open");scrim.classList.add("open");}
function closeToc(){toc.classList.remove("open");scrim.classList.remove("open");}
tocBtn.onclick=()=>toc.classList.contains("open")?closeToc():openToc();
tocBtn.onmouseenter=()=>{if(wide())openToc();};
toc.addEventListener("mouseleave",()=>{if(wide())closeToc();});
scrim.onclick=closeToc;
document.addEventListener("mousemove",e=>{if(wide()&&e.clientX<6)openToc();});
function toast(m){let t=document.getElementById("toast");if(!t){t=document.createElement("div");t.id="toast";document.body.appendChild(t);}t.textContent=m;t.className="show";clearTimeout(t._t);t._t=setTimeout(()=>t.className="",1800);}
document.getElementById("embedBtn").onclick=()=>{
  const url=new URL("embed.html?id="+id, location.href).href;
  const code='<iframe src="'+url+'" style="border:0;width:100%;aspect-ratio:4/3;min-height:420px;max-height:620px" scrolling="no" loading="lazy"></iframe>';
  (navigator.clipboard?navigator.clipboard.writeText(code):Promise.reject()).then(()=>toast("임베드 코드가 복사되었습니다")).catch(()=>window.prompt("임베드 코드:",code));
};
function safeName(s){return (String(s||"chart").replace(/[\\/:*?"<>|]+/g,"_").replace(/\.+$/,"").trim())||"chart";}
// 내려받은 파일이 폴더에 섞여도 어디서 온 것인지 알아보게 이름에 출처를 붙인다.
function fileName(title,ext){return "[슬로우팩트북] "+safeName(title)+"."+ext;}
// 내려받는 PNG 는 화면에 보이는 카드를 그대로 담는다.
// 그림만 떼어 내면 제목도 출처도 없이 떠돌아서, 받아 쓰는 쪽이 출처를 밝히기 어렵다.
// 크기는 화면 해상도를 따르지 않고 고정한다. 어느 기기에서 받아도 같은 그림이 나와야 한다.
const FONT='"Pretendard","Apple SD Gothic Neo","Malgun Gothic",-apple-system,sans-serif';
// 카드 전체를 16:9 로 고정한다. 그래프 높이는 제목·범례가 몇 줄이냐에 따라
// 남는 만큼 가져간다. 그래야 범례가 두 줄인 차트와 없는 차트가 같은 비율로 나온다.
// 16:9 는 키노트 한 장과 같고 소셜 카드(1.91:1)와도 가까워 어디에 놓아도 잘린 데가 없다.
// 아래 여백(PNG_PADB)은 좌우 여백과 눈으로 같아 보이는 값을 재서 맞췄다.
const PNG_W=1200, PNG_RATIO=16/9, PNG_MINH=400, PNG_PADB=4, PNG_K=2;
const PNG_CREDIT="슬로우뉴스 CC BY 4.0.";
// 그래프를 화면 캔버스에서 긁어오지 않고 고정 크기로 새로 그린다.
// 화면에서 꺼 둔 계열은 그대로 꺼진 채로 옮긴다.
function pngChart(it,h){
  const host=document.createElement("div");
  host.style.cssText="position:fixed;left:-99999px;top:0;background:#fff;"
    +"width:"+PNG_W+"px;height:"+h+"px;";
  const cv=document.createElement("canvas");
  cv.style.width=PNG_W+"px";cv.style.height=h+"px";
  host.appendChild(cv);document.body.appendChild(host);
  // 애니메이션과 배수는 차트를 만들 때 읽어 간다. 만든 뒤에 바꾸면 늦어서
  // 첫 프레임이 그려지기 전의 빈 캔버스를 그대로 퍼 가게 된다.
  const was={an:Chart.defaults.animation,dpr:Chart.defaults.devicePixelRatio,
             rs:Chart.defaults.responsive};
  Chart.defaults.animation=false;
  Chart.defaults.devicePixelRatio=PNG_K;
  Chart.defaults.responsive=false;
  let ch;
  try{ ch=buildChart(cv,it); }
  finally{ Chart.defaults.animation=was.an;
           Chart.defaults.devicePixelRatio=was.dpr;
           Chart.defaults.responsive=was.rs; }
  ch.options.animation=false;
  ch.options.responsive=false;
  // 배수는 기본값으로 안 먹는다(Chart.js 가 window.devicePixelRatio 를 먼저 본다).
  // 차트에 직접 박고 크기를 다시 잡아야 캔버스가 두 배로 커진다.
  ch.options.devicePixelRatio=PNG_K;
  if(window.CHART){
    ch.data.datasets.forEach((d,i)=>ch.setDatasetVisibility(i,window.CHART.isDatasetVisible(i)));
  }
  ch.resize(PNG_W,h);
  ch.update("none");
  ch.draw();
  return {chart:ch,host:host,canvas:cv,h:h};
}
function pngCard(){
  const it=window.CUR;
  const k=PNG_K, pad=22*k, W=PNG_W*k, maxw=W-pad*2;
  const F=(px,w)=>(w||400)+" "+(px*k).toFixed(1)+"px "+FONT;
  const mm=document.createElement("canvas").getContext("2d");
  function wrap(text,font){
    mm.font=font;const out=[];let line="";
    for(const ch of String(text||"")){
      const t=line+ch;
      if(mm.measureText(t).width>maxw&&line){out.push(line);line=ch;}else line=t;
    }
    if(line)out.push(line);
    return out;
  }
  const titleLines=wrap(dot(it.title||""),F(40,700));
  const metaLines=wrap((document.getElementById("meta").textContent||"").trim(),F(13));
  // 범례는 화면에 그려진 것을 그대로 읽는다. 꺼 둔 계열의 흐린 상태까지 따라간다.
  mm.font=F(13);
  const sw=12*k,gap=6*k,colGap=16*k;
  const lgs=[...document.querySelectorAll("#legend .lg")].map(e=>{
    const i=e.querySelector("i"),t=(e.textContent||"").trim();
    return {t:t,c:i?getComputedStyle(i).backgroundColor:"#999",
            dim:e.classList.contains("dim"),
            w:sw+(t?gap+mm.measureText(t).width:0)};
  });
  const rows=[];let row=[],rw=0;
  for(const g of lgs){
    if(row.length&&rw+colGap+g.w>maxw){rows.push({items:row,w:rw});row=[];rw=0;}
    rw+=(row.length?colGap:0)+g.w;row.push(g);
  }
  if(row.length)rows.push({items:row,w:rw});

  // 글자가 차지하는 높이를 먼저 셈하고, 16:9 에서 남는 만큼을 그래프에 준다.
  const titleH=51*k,metaH=19*k,lgH=21*k,footH=18*k;
  const chrome=pad+titleLines.length*titleH+2*k+metaLines.length*metaH
        +6*k+(rows.length?6*k+rows.length*lgH:0)+6*k+6*k+1+12*k
        +footH*0.74+PNG_PADB*k;
  let ch=Math.max(PNG_MINH*k,Math.round(PNG_W*k/PNG_RATIO-chrome));
  // 가로 막대는 항목이 많으면 비율을 깨고 세로로 늘린다. 안 그러면 막대가 뭉개진다.
  if(it.vizType==="bar"||it.vizType==="stacked_bar_h"){
    ch=Math.min(2400*k,Math.max(ch,it.labels.length*30*k));
  }
  const G=pngChart(it,Math.round(ch/k));
  const gh=G.canvas.height;                       // 실제 그려진 픽셀 높이
  const H=Math.round(chrome+gh);

  const cv=document.createElement("canvas");cv.width=W;cv.height=H;
  const x=cv.getContext("2d");
  x.fillStyle="#fff";x.fillRect(0,0,W,H);
  let y=pad;
  x.font=F(40,700);x.fillStyle="#1a1a1a";
  for(const l of titleLines){y+=titleH*0.78;x.fillText(l,pad,y);y+=titleH*0.22;}
  y+=8*k;
  x.font=F(13);x.fillStyle="#8c8c8c";
  for(const l of metaLines){y+=metaH*0.75;x.fillText(l,pad,y);y+=metaH*0.25;}
  if(rows.length){
    y+=6*k;x.font=F(13);
    for(const rr of rows){
      let cx0=W-pad-rr.w;const base=y+lgH*0.72;
      for(const g of rr.items){
        x.globalAlpha=g.dim?0.32:1;
        x.fillStyle=g.c;x.fillRect(cx0,base-sw*0.85,sw,sw);
        if(g.t){x.fillStyle="#555";x.fillText(g.t,cx0+sw+gap,base);}
        x.globalAlpha=1;cx0+=g.w+colGap;
      }
      y+=lgH;
    }
  }
  y+=6*k;
  x.drawImage(G.canvas,pad,y,maxw,gh*(maxw/G.canvas.width));
  y+=gh*(maxw/G.canvas.width);
  G.chart.destroy();G.host.remove();

  y+=6*k;
  x.fillStyle="#e6e6e6";x.fillRect(pad,Math.round(y),maxw,1);
  y+=12*k+footH*0.74;
  const url=new URL("chart.html?id="+encodeURIComponent(
    new URLSearchParams(location.search).get("id")||""),location.href).href
    .replace(/^https?:\/\//,"");
  x.font=F(12.5);x.fillStyle="#6b6b6b";
  const cw=x.measureText(PNG_CREDIT).width;
  x.fillText(PNG_CREDIT,pad,y);
  x.font=F(12.5);x.fillStyle="#9a9a9a";
  if(maxw-cw-14*k>x.measureText(url).width){
    x.textAlign="right";x.fillText(url,W-pad,y);x.textAlign="left";
  }
  return cv;
}
document.getElementById("pngBtn").onclick=()=>{
  if(!window.CUR)return;
  const a=document.createElement("a");
  a.href=pngCard().toDataURL("image/png");
  a.download=fileName(window.CUR.title,"png");a.click();
  toast("이미지를 저장했습니다");
};
// 내려받지 않고 클립보드로 바로 넣는다. 문서나 메신저에 그대로 붙는다.
//   브라우저가 받쳐 줄 때만 버튼을 보인다. ClipboardItem 이 없는
//   브라우저에서는 눌러도 되지 않는 버튼을 보여 주지 않는 쪽이 낫다.
//   HTTPS 가 아니면 navigator.clipboard 자체가 없다.
(function(){
  const b=document.getElementById("imgCopyBtn");
  if(!(navigator.clipboard&&window.ClipboardItem&&
       HTMLCanvasElement.prototype.toBlob))return;
  b.hidden=false;
  b.onclick=()=>{
    if(!window.CUR)return;
    // 사파리는 클릭 핸들러를 벗어난 뒤의 clipboard.write 를 막는다.
    // ClipboardItem 에 Promise 를 넘기면 그 제약을 피해 간다.
    const p=new Promise(res=>pngCard().toBlob(x=>res(x),"image/png"));
    navigator.clipboard.write([new ClipboardItem({"image/png":p})])
      .then(()=>toast("이미지가 복사되었습니다"))
      .catch(()=>toast("이미지 복사가 막혔습니다. 내려받기를 쓰십시오"));
  };
})();
document.getElementById("csvBtn").onclick=()=>{
  if(!window.CUR)return;const it=window.CUR;
  const names=it.series.map((s,i)=>it.seriesNames[i]||("계열 "+(i+1)));
  const rows=[["항목"].concat(names)];
  it.labels.forEach((lab,r)=>rows.push([lab].concat(it.series.map(s=>s[r]==null?"":s[r]))));
  const csv=rows.map(r=>r.map(c=>'"'+String(c).replace(/"/g,'""')+'"').join(","))
    .concat(creditLines(it)).join("\n");
  const blob=new Blob(["﻿"+csv],{type:"text/csv;charset=utf-8"});
  const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=fileName(it.title,"csv");a.click();
  toast("데이터(CSV)를 저장했습니다");
};
function creditLines(it){
  const url=new URL("chart.html?id="+encodeURIComponent(
    new URLSearchParams(location.search).get("id")||""), location.href).href;
  const q=t=>'"'+String(t||"").replace(/"/g,'""')+'"';
  return ["", q(it.title), q(it.source), q(url),
          q("슬로우팩트북(슬로우뉴스), CC BY 4.0. 출처를 밝히면 자유롭게 쓸 수 있습니다")];
}
function tableRows(it){
  const names=it.series.map((s,i)=>it.seriesNames[i]||("계열 "+(i+1)));
  const rows=[["항목"].concat(names)];
  it.labels.forEach((lab,r)=>rows.push([lab].concat(it.series.map(s=>s[r]==null?"":s[r]))));
  return rows;
}
document.getElementById("copyBtn").onclick=()=>{
  if(!window.CUR)return;
  const tsv=tableRows(window.CUR).map(r=>r.join("\t")).join("\n");
  navigator.clipboard.writeText(tsv).then(()=>toast("데이터를 복사했습니다. 키노트에 붙여넣으세요"))
    .catch(()=>toast("복사에 실패했습니다"));
};
// sourceUrl 에 주소가 여럿이면 공백·줄바꿈으로 나눠 적는다.
function srcLinks(it){
  return String((it&&it.sourceUrl)||"").split(/\s+/).filter(u=>/^https?:\/\//.test(u));
}
function noteText(it){
  const n=(it&&it.notes)||"";
  return Array.isArray(n)? n.filter(Boolean).join("\n") : String(n);
}
document.getElementById("noteBtn").onclick=()=>{
  const w=document.getElementById("notewrap"),b=document.getElementById("noteBtn");
  if(!w.hidden){w.hidden=true;b.textContent="📝 비고";return;}
  w.textContent=noteText(window.CUR);
  w.hidden=false;b.textContent="▴ 비고 접기";
  w.scrollIntoView({behavior:"smooth",block:"nearest"});
};
document.getElementById("srcBtn").onclick=()=>{
  const w=document.getElementById("srcwrap"),b=document.getElementById("srcBtn");
  if(!w.hidden){w.hidden=true;b.textContent="🔗 출처 링크";return;}
  w.innerHTML=srcLinks(window.CUR).map(u=>'<a href="'+u.replace(/"/g,"&quot;")+'" target="_blank" rel="noopener">'+u.replace(/&/g,"&amp;").replace(/</g,"&lt;")+'</a>').join("");
  w.hidden=false;b.textContent="▴ 출처 링크 접기";
  w.scrollIntoView({behavior:"smooth",block:"nearest"});
};
document.getElementById("tblBtn").onclick=()=>{
  const w=document.getElementById("datawrap"),b=document.getElementById("tblBtn");
  if(!w.hidden){w.hidden=true;b.textContent="▾ 데이터 표";return;}
  if(!window.CUR)return;
  const rows=tableRows(window.CUR),t=document.getElementById("datatable");
  const esc=v=>String(v).replace(/&/g,"&amp;").replace(/</g,"&lt;");
  t.innerHTML="<thead><tr>"+rows[0].map(c=>"<th>"+esc(c)+"</th>").join("")+"</tr></thead><tbody>"
    +rows.slice(1).map(r=>"<tr>"+r.map(c=>"<td>"+(c===""?"–":esc(c))+"</td>").join("")+"</tr>").join("")+"</tbody>";
  w.hidden=false;b.textContent="▴ 데이터 표 접기";
  w.scrollIntoView({behavior:"smooth",block:"nearest"});
};
fetch("cats.json").then(r=>r.json()).then(cats=>{
  cats.forEach(c=>{const a=document.createElement("a");a.textContent=dot(c);a.href="index.html?cat="+encodeURIComponent(c);toc.appendChild(a);});
}).catch(()=>{});
loadItem(id).then(it=>{
  window.CUR=it;
  document.getElementById("srcBtn").hidden = srcLinks(it).length===0;
  document.getElementById("noteBtn").hidden = !noteText(it);
  document.getElementById("tag").innerHTML='<a href="index.html?cat='+encodeURIComponent(it.category)+'">'+dot(it.category)+'</a>';
  document.getElementById("title").textContent=dot(it.title);
  {const st=stampText(it);
   document.getElementById("meta").innerHTML=
     (it.source?String(dot(it.source)).replace(/&/g,"&amp;").replace(/</g,"&lt;"):"")
     +(st?' <span class="stamp">('+st+')</span>':"");}
  const _lg=document.getElementById("legend");
  _lg.innerHTML=legendHTML(it);
  // 계열이 열 개를 넘으면 글자를 줄여 같은 폭에 더 담는다.
  if((it.seriesNames||[]).length>10)_lg.classList.add("many");
  if(it.vizType==="bar"||it.vizType==="stacked_bar_h"){
    const box=document.querySelector(".chartbox");
    // 항목이 많은 가로 막대는 세로로 늘려야 읽힌다. 비율도 높이 제한도 풀어 준다
    // (시계열용으로 걸어 둔 max-height:70vh 가 여기까지 적용되면 막대가 뭉개진다).
    box.style.aspectRatio="auto";box.style.flex="none";box.style.maxHeight="none";
    // 화면 높이만큼은 쓰고, 항목이 많으면 그만큼 더 늘린다.
    box.style.height=Math.max(Math.round(window.innerHeight*0.78),it.labels.length*34)+"px";
  }
  const _ch=buildChart(document.getElementById("cv"),it);
  window.CHART=_ch;   // PNG 를 뽑을 때 꺼 둔 계열을 그대로 옮기려고 들고 있는다.
  wireLegend(document.getElementById("legend"),()=>_ch);
  document.title=it.title+" — 슬로우팩트북";
}).catch(()=>{document.getElementById("title").textContent="차트를 불러올 수 없습니다.";});
</script></body></html>"""

if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])

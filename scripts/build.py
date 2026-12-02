#!/usr/bin/env python3
"""
Slow Factbook build pipeline.

  source/*.key | *.pptx  ->  data/*.json  ->  site/index.html

Run from repo root:
  python3 scripts/build.py

- .key files are parsed with extract_keynote.py (keynote-parser)
- .pptx files are parsed with extract_pptx.py (python-pptx)
- Category for each file is read from categories.json (keyed by filename stem);
  if absent, the cleaned filename is used.
- A build report (counts + failed/ image-only slides) is written to
  data/_report.json so you can see what needs a manual/vision pass.

Naming convention for source files:  NN_카테고리.key   e.g.  02_노동.key
The leading "NN_" is stripped for display; categories.json maps it to the
canonical category label.
"""
import os, sys, re, json, glob, subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "source")
DATA = os.path.join(ROOT, "data")
SITE = os.path.join(ROOT, "site")
SCRIPTS = os.path.join(ROOT, "scripts")

def load_categories():
    p = os.path.join(ROOT, "categories.json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}

def stem(path):
    return os.path.splitext(os.path.basename(path))[0]

def display_name(s):
    return re.sub(r"^\d+[_\-\s]*", "", s)

def main():
    os.makedirs(DATA, exist_ok=True)
    os.makedirs(SITE, exist_ok=True)
    catmap = load_categories()
    report = {"files": [], "total_charts": 0, "needs_attention": []}

    sources = sorted(glob.glob(os.path.join(SRC, "*.key")) +
                     glob.glob(os.path.join(SRC, "*.pptx")))
    if not sources:
        print("No source files in source/. Drop *.key or *.pptx there.")

    for src in sources:
        s = stem(src)
        category = catmap.get(s) or catmap.get(display_name(s)) or display_name(s)
        out = os.path.join(DATA, s + ".json")
        ext = os.path.splitext(src)[1].lower()
        script = "extract_keynote.py" if ext == ".key" else "extract_pptx.py"
        print(f"\n== {os.path.basename(src)}  ->  {category}")
        r = subprocess.run([sys.executable, os.path.join(SCRIPTS, script), src, out],
                           capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip()[-300:])
        if not os.path.exists(out):
            report["needs_attention"].append({"file": os.path.basename(src), "error": "extract failed"})
            continue
        doc = json.load(open(out, encoding="utf-8"))
        doc["category"] = category
        json.dump(doc, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
        charts = doc.get("_charts", 0)
        report["total_charts"] += charts
        failed = doc.get("_failed", []) or doc.get("_image_only", [])
        report["files"].append({"file": os.path.basename(src), "category": category,
                                "charts": charts, "failed_or_image": len(failed)})
        if failed:
            report["needs_attention"].append({"file": os.path.basename(src), "items": failed})
        report.setdefault("title_review", []).extend(doc.get("_title_review", []))

    # build site from everything in data/
    sys.path.insert(0, SCRIPTS)
    import generate_site
    items = generate_site.build(DATA, os.path.join(SITE, "index.html"))
    report["site_items"] = len(items)

    # 같은 id 가 둘 이상 나오면 알린다.
    #   load_items 는 data/*.json 을 전부 읽는다. 그래서 누가 manual.json
    #   의 사본을 data/ 에 떨어뜨리면(실제로 data/manual-1.json 이 그랬다)
    #   같은 차트가 두 벌로 들어온다. 내용이 똑같으면 조용히 합쳐지지만,
    #   어댑터가 한쪽만 갱신하는 순간 값이 갈라져 목록에 두 줄로 뜨고
    #   site/embed 는 나중 것으로 덮인다. 에러가 안 나서 알아채기 어렵다.
    seen_id = {}
    for it in items:
        if it.get("id"):
            seen_id.setdefault(it["id"], []).append(it)
    # 갱신해 주는 주인이 없는 차트를 센다.
    #   어댑터도 등록부도 없는 차트는 아무도 손대지 않는다. 에러가
    #   나지 않으니 사람이 열어 보기 전까지 모른다. 숫자가 늘면
    #   여기서 보인다. 자세한 목록은 scripts/orphan_charts.py 로 본다.
    try:
        import orphan_charts
        orf = orphan_charts.scan(items)
        report["orphans"] = {
            "timeseries": len(orf["ts"]), "owned": len(orf["owned"]),
            "orphan": len(orf["orphan"]), "live": len(orf["live"]),
            "with_hint": sum(1 for r in orf["live"] if r["hint"]),
        }
        o = report["orphans"]
        print(f"  주인 없는 차트: 시간축 {o['timeseries']}장 가운데 "
              f"{o['orphan']}장, 그중 뒤처진 것 {o['live']}장 "
              f"(힌트 있음 {o['with_hint']}장)")
    except Exception as e:                           # noqa: BLE001
        print(f"  ! 주인 없는 차트를 세지 못했다: {str(e)[:70]}")
        report["orphans"] = None

    dups = {k: v for k, v in seen_id.items() if len(v) > 1}
    report["dup_ids"] = [
        {"id": k,
         "title": v[0].get("title", ""),
         "slides": [x.get("slide") for x in v],
         "ends": [str((x.get("labels") or ["-"])[-1]) for x in v]}
        for k, v in sorted(dups.items())]
    for d in report["dup_ids"]:
        print(f"  ! 같은 id 가 둘 이상: {d['id']} {d['title'][:30]} "
              f"{d['slides']} 끝 {d['ends']}")
    if dups:
        print(f"  ! data/*.json 에 사본 파일이 섞여 있는지 보라 "
              f"({len(dups)}개). data/_report.json 의 dup_ids 참고.")
    # pages/*.html : 차트 목록과 별개인 단독 페이지(코호트 분석 등)를 그대로 사이트에 싣는다
    pages = os.path.join(ROOT, "pages")
    if os.path.isdir(pages):
        import shutil
        for f in sorted(os.listdir(pages)):
            if f.endswith(".html"):
                shutil.copy(os.path.join(pages, f), os.path.join(SITE, f))
                print(f"  page: {f} -> site/{f}")
    json.dump(report, open(os.path.join(DATA, "_report.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    # standalone list of slides whose title looks uncertain (review / override these)
    review = report.get("title_review", [])
    json.dump(review, open(os.path.join(DATA, "_title_review.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print(f"\nDONE. charts={report['total_charts']} site_items={len(items)} "
          f"needs_attention={len(report['needs_attention'])} "
          f"dup_ids={len(report.get('dup_ids') or [])} "
          f"orphans={(report.get('orphans') or {}).get('live', '?')} "
          f"title_review={len(review)}")
    print("See data/_report.json (charts) and data/_title_review.json (uncertain titles).")

if __name__ == "__main__":
    main()

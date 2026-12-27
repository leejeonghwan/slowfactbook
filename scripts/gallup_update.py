#!/usr/bin/env python3
"""
한국갤럽 데일리 오피니언 '월별 통합 교차집계표' → 성별·연령대별 대통령 직무 수행 긍정률(c2228).

  python3 scripts/gallup_update.py            # 최신 통합 호를 찾아 미리보기
  python3 scripts/gallup_update.py --apply
  python3 scripts/gallup_update.py --file 받아둔.pdf

갤럽은 매월 마지막 호에 그 해 1월부터 해당 월까지의 월별 통합표를 통째로 다시 싣는다.
그래서 한 번 받으면 겹치는 달이 수십 개 생기고, 전수 대조가 공짜로 된다.
한 달이라도 어긋나면 붙이지 않고 멈춘다 — 양식이 바뀌었을 때 조용히 틀린 값이
들어가는 것이 가장 나쁘기 때문이다.
"""
import os, re, sys, json, argparse, datetime, subprocess, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "gallup")
LIST = "https://www.gallup.co.kr/gallupdb/report.asp"
CONTENT = "https://www.gallup.co.kr/gallupdb/reportContent.asp?seqNo=%d&bType=8"
ANNUAL = ("https://www.gallup.co.kr/dir/GallupKoreaDaily/"
          "GallupKoreaDailyOpinion_Monthly_%d12.pdf")
KST = datetime.timezone(datetime.timedelta(hours=9))
# (차트 id, 표, 읽을 계열, 그 표에서 몇 번째 비율인가)
#   대통령 표: 0 = 잘하고 있다
#   정당 표  : 0 = 더불어민주당, 1 = 국민의힘
CHARTS = [
    ("c2228", "대통령 직무 수행 평가", None, 0),
    ("c0405", "정당 지지도", ["남성 18~29세", "여성 18~29세"], 0),
    ("c0406", "정당 지지도", ["남성 18~29세", "여성 18~29세"], 1),
]

AGES = ["18~29세", "30대", "40대", "50대", "60대", "70대 이상"]
KEYS = [f"{s} {a}" for s in ("남성", "여성") for a in AGES]
MONTH_RE = re.compile(r"(\d{1,2})월\([^)]*\)\s*통합")
# '남성 18~29세   304   309   30%' — 사례수 두 칸 뒤 첫 % 가 '잘하고 있다'.
ROW_RE = re.compile(
    r"(남성|여성)\s*(18~29세|30대|40대|50대|60대|70대\s*이상)"
    r"[^\S\n]+[\d,]+[^\S\n]+[\d,]+[^\S\n]+(\d+)%[^\S\n]+(\d+)%")


def _get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 slowfactbook"})
    return urllib.request.urlopen(req, timeout=60).read()


def latest_pdf():
    """목록에서 '통합 포함' 이라 적힌 가장 최근 호의 PDF 를 받아 캐시 경로를 돌려준다."""
    html = _get(LIST).decode("euc-kr", "replace")
    rows = re.findall(r"fn_viewContents\('(\d+)'\);[^>]*>(.*?)</a>", html, re.S)
    for seq, title in rows:
        if "통합 포함" not in title:
            continue
        page = _get(CONTENT % int(seq)).decode("euc-kr", "replace")
        m = re.search(r"https://www\.gallup\.co\.kr/dir/GallupKoreaDaily/"
                      r"GallupKoreaDailyOpinion_\d+\(\d{8}\)\.pdf", page)
        if not m:
            continue
        url = m.group(0)
        os.makedirs(CACHE, exist_ok=True)
        path = os.path.join(CACHE, os.path.basename(url))
        if not os.path.exists(path):
            open(path, "wb").write(_get(url))
        return path, url
    # 연말에는 주간 호가 쉬고 '월별·연간 통합' 한 건으로 나온다. 그때는
    # 목록에 '통합 포함' 이 붙은 호가 없다. 연간 통합 파일에 그 해 열두
    # 달의 통합표가 다 들어 있으므로 그쪽으로 넘어간다.
    now = datetime.datetime.now(KST)
    for y in (now.year, now.year - 1):
        path = annual_pdf(y)
        if path:
            print(f"  목록에 '통합 포함' 호가 없어 {y}년 연간 통합호를 "
                  f"씁니다")
            return path, LIST
    raise SystemExit("목록에서 'N월 통합 포함' 호도, 연간 통합호도 찾지 못했습니다 — 페이지 구조가 바뀐 듯합니다.")


def annual_pdf(year):
    """그 해 12월에 나오는 '연간 통합' 호. 월별 통합표는 해가 바뀌면 1월부터 다시
    시작하므로, 지난해 10~12월은 이 파일에서만 얻을 수 있다. 없으면 None."""
    url = ANNUAL % year
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, os.path.basename(url))
    if not os.path.exists(path):
        try:
            body = _get(url)
        except Exception:
            return None
        if len(body) < 100_000:      # 없는 해는 빈 껍데기가 200 으로 온다
            return None
        open(path, "wb").write(body)
    return path


def parse(path, section="대통령 직무 수행 평가"):
    """{'2026-01': {'남성 18~29세': [30, 57], ...}, ...}  (비율 두 칸)"""
    txt = subprocess.run(["pdftotext", "-layout", path, "-"],
                         capture_output=True, text=True).stdout
    m = re.search(r"\((\d{4})\d{4}\)", os.path.basename(path))
    year = int(m.group(1)) if m else int(re.search(r"(20\d{2})년", txt).group(1))
    lines = txt.split("\n")
    # '대통령 직무 수행 평가' 월별 통합 구간만. 뒤쪽의 정당 지지도·정치 성향 표에도
    # 같은 모양의 행이 있어서 구간을 자르지 않으면 섞인다.
    # 목차에도 '월별 통합 교차집계표' 라는 글자가 나오고, 뒤쪽 정당 지지도·정치 성향
    # 표에도 같은 제목과 같은 모양의 성/연령별 행이 있다. 그래서 '대통령 직무 수행 평가'
    # 가 바로 뒤따르고 월 머리글이 실제로 들어 있는 첫 구간만 고른다.
    hits = [i for i, l in enumerate(lines) if "월별 통합 교차집계표" in l]
    seg = None
    for n, i in enumerate(hits):
        end = hits[n + 1] if n + 1 < len(hits) else len(lines)
        cand = lines[i:end]
        head = "\n".join(cand[:10])
        if section not in head:
            continue
        if any(MONTH_RE.search(l) for l in cand) and any(ROW_RE.search(l) for l in cand):
            seg = cand
            break
    if seg is None:
        raise SystemExit(f"'{section}' 월별 통합표를 찾지 못했습니다 — 사람이 봐야 합니다.")
    if section == "정당 지지도":
        # 열 순서(더불어민주당, 국민의힘)가 바뀌면 조용히 틀린 값이 들어간다.
        head = "\n".join(seg[:12])
        if "더불어" not in head or "국민의" not in head or head.index("더불어") > head.index("국민의"):
            raise SystemExit("정당 표의 열 순서가 예전과 다릅니다 — 사람이 봐야 합니다.")
    heads = [i for i, l in enumerate(seg) if MONTH_RE.search(l)]
    out = {}
    for n, h in enumerate(heads):
        months = [int(x) for x in MONTH_RE.findall(seg[h])]
        block = seg[h: heads[n + 1] if n + 1 < len(heads) else len(seg)]
        got = {}
        for line in block:
            for m in ROW_RE.finditer(line):
                age = re.sub(r"\s+", " ", m.group(2))
                k = m.group(1) + " " + age
                got.setdefault(k, []).append((int(m.group(3)), int(m.group(4))))
        for col, mo in enumerate(months):
            vals = {k: v[col] for k, v in got.items() if len(v) > col}
            if len(vals) == 12:
                out[f"{year}-{mo:02d}"] = vals
    return out


IDEO_CHART = "c0402"
IDEO_NAMES = ["진보", "중도+무응답", "보수"]
# c0402 에서 갈라 쓰는 두 차트.
#   c0403 은 중도 계열만 떼어 월별로 그린다.
#   c0404 는 1월과 7월 값만 뽑아 반기로 그린다. 옛 차트의 2026-H1 값
#   (보수 28, 중도 45, 진보 27)이 c0402 의 2026-01 과 같아서 확인했다.
IDEO_MID = "c0403"
IDEO_HALF = "c0404"
# c0402 의 계열 순서는 진보, 중도+무응답, 보수다.
IDEO_COLORS = ["#2a5ca8", "#9a9a9a", "#c0322f"]
# '전체' 행: 사례수 둘 뒤에 매우보수·약간보수·중도적·약간진보·매우진보·유보·보수계·진보계.
IDEO_ROW = re.compile(r"전\s*체\s+[\d,]+\s+[\d,]+((?:\s+\d+%){8})")


# 정당 지지도 월별 통합표의 '전체' 줄. 더불어민주당과 국민의힘 두 칸만 읽는다.
PARTY_HEAD = re.compile(r"정당 지지도 \(현재 지지하는 정당\)")
PARTY_TOT = re.compile(r"전체\s+[\d,]+\s+[\d,]+\s+(\d+)%\s+(\d+)%")
YEAR_RE = re.compile(r"(20\d\d)년")


def parse_party_total(path):
    """{'YYYY-MM': (더불어민주당, 국민의힘)} — 월별 통합표의 전체 응답자 줄."""
    txt = subprocess.run(["pdftotext", "-layout", path, "-"],
                         capture_output=True, text=True).stdout
    out = {}
    for m in PARTY_HEAD.finditer(txt):
        b = m.start()
        year = YEAR_RE.search(txt[max(0, b - 300):b + 300])
        if not year:
            continue
        seg = txt[b:b + 2600]
        for mo in MONTH_RE.finditer(seg):
            t = PARTY_TOT.search(seg, mo.end())
            if t:
                key = "%s-%02d" % (year.group(1), int(mo.group(1)))
                out.setdefault(key, (float(t.group(1)), float(t.group(2))))
    return out


def parse_ideology(path):
    """{'2026-01': (진보, 중도+무응답, 보수)} — 주관적 정치 성향 월별 통합표."""
    txt = subprocess.run(["pdftotext", "-layout", path, "-"],
                         capture_output=True, text=True).stdout
    m = re.search(r"\((\d{4})\d{4}\)", os.path.basename(path)) or \
        re.search(r"Monthly_(\d{4})", os.path.basename(path))
    if not m:
        return {}
    year = int(m.group(1))
    lines = txt.split("\n")
    hits = [i for i, l in enumerate(lines) if "월별 통합 교차집계표" in l]
    seg = None
    for n, i in enumerate(hits):
        end = hits[n + 1] if n + 1 < len(hits) else len(lines)
        cand = lines[i:end]
        if "주관적 정치 성향" in "\n".join(cand[:12]) and any(MONTH_RE.search(l) for l in cand):
            seg = cand
            break
    if seg is None:
        return {}
    heads = [i for i, l in enumerate(seg) if MONTH_RE.search(l)]
    out = {}
    for n, h in enumerate(heads):
        months = [int(x) for x in MONTH_RE.findall(seg[h])]
        block = seg[h: heads[n + 1] if n + 1 < len(heads) else len(seg)]
        got = [[int(v) for v in re.findall(r"(\d+)%", mm.group(1))]
               for line in block for mm in IDEO_ROW.finditer(line)]
        for col, mo in enumerate(months):
            if col < len(got):
                v = got[col]
                prog, cons = v[7], v[6]
                # 중도+무응답은 나머지로 잡는다. 중도적+유보를 더하면 반올림 때문에
                # 줄 합이 101 이 되는 달이 생긴다.
                out[f"{year}-{mo:02d}"] = (prog, 100 - prog - cons, cons)
    return out


def read_months(path, section):
    """최신 호 + (필요하면) 지난해 연간 통합 호를 합쳐 월별 값을 돌려준다."""
    months = parse(path, section)
    if months:
        prev = annual_pdf(int(min(months)[:4]) - 1)
        if prev:
            months = {**parse(prev, section), **months}
    return months


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file")
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    if a.file:
        path, url = a.file, LIST
    else:
        path, url = latest_pdf()
    print(f"PDF: {os.path.basename(path)}")

    ov = json.load(open(os.path.join(DATA, "overrides.json"), encoding="utf-8"))
    man = json.load(open(os.path.join(DATA, "manual.json"), encoding="utf-8"))
    full = json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))
    pool = (man["items"] if isinstance(man, dict) else man) + full["items"]
    cache, touched, fail = {}, [], False
    stamp = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    # ── c2071 정당 지지율 추이 (월별, 전체 응답자)
    try:
        pt = parse_party_total(path)
    except Exception as e:
        print("  정당 지지도 월별 통합표를 읽지 못했습니다: %s" % e); pt = {}
    if pt:
        it = next((x for x in pool if x.get("id") == "c2071"), None)
        cur = {**(it or {}), **(ov.get("c2071") or {})}
        lab = [str(x) for x in (cur.get("labels") or [])]
        ser = [list(x) for x in (cur.get("series") or [[], []])]
        # 계열 순서: 0 국민의힘 계열, 1 민주당 계열
        bad = [y for y in sorted(set(lab) & set(pt))
               if (ser[1][lab.index(y)] is not None and ser[1][lab.index(y)] != pt[y][0])
               or (ser[0][lab.index(y)] is not None and ser[0][lab.index(y)] != pt[y][1])]
        for y in bad:
            i = lab.index(y)
            print("  어긋남 c2071 %s: 차트 민주 %s 국힘 %s / 통합표 민주 %s 국힘 %s"
                  % (y, ser[1][i], ser[0][i], pt[y][0], pt[y][1]))
        # 2016년 이전은 바른정당·국민의당 등을 더한 '계열' 값이라 통합표와 다르다.
        # 그 구간은 건드리지 않고, 통합표에 나오는 달만 덮거나 잇는다.
        for y in sorted(pt):
            dem, ppp = pt[y]
            if y in lab:
                i = lab.index(y); ser[0][i] = ppp; ser[1][i] = dem
            else:
                lab.append(y); ser[0].append(ppp); ser[1].append(dem)
        order = sorted(range(len(lab)), key=lambda i: lab[i])
        o = ov.setdefault("c2071", {}); o["id"] = "c2071"
        # 바뀐 게 없으면 changelog 를 더럽히지 않는다. 날마다 도는 어댑터라
        # '반영했다'는 기록만 쌓이면 나중에 무엇이 실제로 움직였는지 못 읽는다.
        was = (list(o.get("labels") or []), [list(x) for x in (o.get("series") or [])])
        o["labels"] = [lab[i] for i in order]
        o["series"] = [[x[i] for i in order] for x in ser]
        moved = was != (o["labels"], o["series"])
        o["source"] = ("한국갤럽 데일리 오피니언 월별 통합. 전국 만 18세 이상 전화조사. "
                       "단위: %.")
        o["sourceUrl"] = "https://www.gallup.co.kr/gallupdb/report.asp"
        o["notes"] = [
            "한국갤럽 데일리 오피니언의 월별 통합 교차집계표에서 전체 응답자 기준 "
            "정당 지지도를 읽습니다. 주 단위 조사를 한 달치로 묶은 값입니다.",
            "2016년 이전 구간은 바른정당과 국민의당처럼 지금은 없는 정당을 더한 "
            "'계열' 값입니다. 최근 구간은 더불어민주당과 국민의힘 단독 수치여서 "
            "같은 기준이 아닙니다. 장기 흐름으로만 읽으십시오.",
            "무당층이 25~30%대여서 두 계열을 더해도 100이 되지 않습니다.",
        ]
        o["updated"] = stamp
        if moved:
            touched.append(("c2071", it or {"slide": "slide-563", "title": "정당 지지율 추이"},
                            sorted(pt), len(o["labels"])))
        print("  c2071 정당 지지율 추이: 통합표 %d개월 반영, 마지막 %s (민주 %s, 국힘 %s)"
              % (len(pt), max(pt), pt[max(pt)][0], pt[max(pt)][1]))

    for cid, section, keys, col in CHARTS:
        if section not in cache:
            cache[section] = read_months(path, section)
            if not cache[section]:
                raise SystemExit(f"'{section}' 월별 통합표를 읽지 못했습니다 — 사람이 봐야 합니다.")
            print(f"  [{section}] 읽은 달: {min(cache[section])} ~ {max(cache[section])}"
                  f" ({len(cache[section])}개월)")
        months = cache[section]
        base = next((x for x in pool if x.get("id") == cid), None)
        if base is None:
            print(f"  {cid}: 차트를 찾지 못해 건너뜁니다.")
            continue
        it = {**base, **(ov.get(cid) or {})}
        names = [str(x).strip().rstrip(".") for x in it["seriesNames"]]
        want = keys or KEYS
        if names != want:
            print(f"  {cid}: 계열 이름이 예상과 다릅니다 {names} — 건너뜁니다.")
            fail = True
            continue
        labs = list(it["labels"])
        ser = [list(x) for x in it["series"]]

        bad = []
        for j, L in enumerate(labs):
            if L not in months:
                continue
            for i, k in enumerate(names):
                if ser[i][j] != months[L][k][col]:
                    bad.append((L, k, ser[i][j], months[L][k][col]))
        overlap = [L for L in labs if L in months]
        print(f"  {cid} {base.get('title', '').rstrip('.')}: "
              f"겹치는 {len(overlap)}개월 × {len(names)}계열 대조 — " +
              ("일치" if not bad else f"불일치 {len(bad)}건 {bad[:4]}"))
        if bad:
            fail = True
            continue

        new = [L for L in sorted(months) if L not in labs and (not labs or L > labs[-1])]
        if not new:
            print(f"      새로 붙일 달 없음 ({len(labs)}점)")
            continue
        print(f"      붙일 것: {', '.join(new)}")
        if not a.apply:
            continue
        for L in new:
            labs.append(L)
            for i, k in enumerate(names):
                ser[i].append(months[L][k][col])
        o = dict(ov.get(cid) or {})
        o.pop("revised", None)
        o.update({"labels": labs, "series": ser, "unit": "%",
                  "sourceUrl": url, "updated": stamp})
        o.setdefault("source", "한국갤럽 갤럽리포트. 월간 평균. 단위: %.")
        ov[cid] = o
        touched.append((cid, base, new, len(labs)))

    # ── 주관적 정치 성향 (전체 행)
    ideo = parse_ideology(path)
    if ideo:
        prev = annual_pdf(int(min(ideo)[:4]) - 1)
        if prev:
            ideo = {**parse_ideology(prev), **ideo}
    ideo_full = {}          # c0402 의 최종 계열. 아래 두 차트가 쓴다.
    base = next((x for x in pool if x.get("id") == IDEO_CHART), None)
    if ideo and base is not None:
        it = {**base, **(ov.get(IDEO_CHART) or {})}
        names = [str(x).strip().rstrip(".") for x in it["seriesNames"]]
        if names != IDEO_NAMES:
            print(f"  {IDEO_CHART}: 계열 이름이 예상과 다릅니다 {names} — 건너뜁니다.")
            fail = True
        else:
            labs = list(it["labels"])
            ser = [list(x) for x in it["series"]]
            bad = [(L, tuple(ser[k][j] for k in range(3)), ideo[L])
                   for j, L in enumerate(labs) if L in ideo
                   and tuple(ser[k][j] for k in range(3)) != ideo[L]]
            overlap = [L for L in labs if L in ideo]
            print(f"  {IDEO_CHART} 주관적 정치적 성향 분포: 겹치는 {len(overlap)}개월 대조 — " +
                  ("일치" if not bad else f"불일치 {len(bad)}건 {bad[:3]}"))
            if bad:
                fail = True
            else:
                new = [L for L in sorted(ideo) if L not in labs and (not labs or L > labs[-1])]
                if not new:
                    print(f"      새로 붙일 달 없음 ({len(labs)}점)")
                    ideo_full = {L: tuple(ser[k][j] for k in range(3))
                                 for j, L in enumerate(labs)}
                elif a.apply:
                    for L in new:
                        labs.append(L)
                        for k in range(3):
                            ser[k].append(ideo[L][k])
                    ideo_full = {L: tuple(ser[k][j] for k in range(3))
                                 for j, L in enumerate(labs)}
                    o = dict(ov.get(IDEO_CHART) or {})
                    o.pop("revised", None)
                    # 진보 파랑, 중도 회색, 보수 빨강으로 못 박는다.
                    # 기본값으로 두면 해마다 색이 달라 보인다.
                    o.update({"labels": labs, "series": ser, "unit": "%",
                              "seriesColors": IDEO_COLORS,
                              "sourceUrl": url, "updated": stamp})
                    o.setdefault("source", "한국갤럽. 월간 기준. 단위: %.")
                    ov[IDEO_CHART] = o
                    touched.append((IDEO_CHART, base, new, len(labs)))
                else:
                    print(f"      붙일 것: {', '.join(new)}")
                    ideo_full = {L: tuple(ser[k][j] for k in range(3))
                                 for j, L in enumerate(labs)}

    # ---- c0402 에서 갈라 쓰는 두 차트 ----------------------------
    if ideo_full and not fail:
        ideo = ideo_full          # 아래에서는 c0402 의 전체 계열을 쓴다
        ms = [L for L in sorted(ideo)
              if all(v is not None for v in ideo[L])]

        # c0403 중도 성향 응답자의 비율 (월별)
        mid_lab = ms
        mid_val = [float(ideo[L][1]) for L in ms]
        prev3 = {**(next((x for x in pool if x.get("id") == IDEO_MID), None)
                    or {}), **(ov.get(IDEO_MID) or {})}
        pl = [str(x) for x in (prev3.get("labels") or [])]
        ps = (prev3.get("series") or [[]])[0]
        both3 = [L for L in pl if L in ideo]
        off3 = [(L, ps[pl.index(L)], ideo[L][1]) for L in both3
                if ps[pl.index(L)] is not None
                and abs(ps[pl.index(L)] - ideo[L][1]) > 1.01]
        if len(both3) >= 100 and not off3:
            print(f"  {IDEO_MID} 중도 성향 응답자의 비율: 겹치는 "
                  f"{len(both3)}개월이 1%포인트 안에서 같다 "
                  f"({pl[-1] if pl else '?'} -> {mid_lab[-1]})")
            if a.apply:
                o = dict(ov.get(IDEO_MID) or {})
                o.pop("revised", None)
                o.update({
                    "id": IDEO_MID, "category": "정치",
                    "title": "중도 성향 응답자의 비율",
                    "labels": mid_lab, "series": [mid_val],
                    "seriesNames": ["중도와 성향 유보."],
                    "seriesColors": ["#9a9a9a"],
                    "unit": "%", "vizType": "line",
                    "source": ("한국갤럽 데일리 오피니언 월별 통합 "
                               "교차집계표, 주관적 정치 성향에서 중도와 "
                               f"성향 유보를 합한 비율. {mid_lab[0]}~"
                               f"{mid_lab[-1]}. 단위: %."),
                    "sourceUrl": url, "updated": stamp,
                    "notes": [
                        f"{mid_lab[-1]} 중도와 성향 유보를 합한 비율은 "
                        f"{mid_val[-1]:.0f}% 입니다. 같은 달 진보는 "
                        f"{ideo[ms[-1]][0]}%, 보수는 {ideo[ms[-1]][2]}% "
                        f"입니다.",
                        f"가장 높았던 달은 "
                        f"{mid_lab[mid_val.index(max(mid_val))]}의 "
                        f"{max(mid_val):.0f}%, 가장 낮았던 달은 "
                        f"{mid_lab[mid_val.index(min(mid_val))]}의 "
                        f"{min(mid_val):.0f}% 입니다.",
                        "스스로 고른 성향입니다. 조사기관이 가른 것이 "
                        "아닙니다. 성향을 밝히지 않은 사람(유보)도 "
                        "함께 셉니다.",
                        "주관적 정치적 성향 분포 차트와 같은 자료입니다. "
                        "그쪽은 진보와 보수까지 셋을 쌓아 그리고 "
                        "이쪽은 가운데만 떼어 흐름을 봅니다.",
                    ],
                })
                ov[IDEO_MID] = o
                touched.append((IDEO_MID, prev3, [mid_lab[-1]],
                                len(mid_lab)))
        else:
            print(f"  {IDEO_MID} 는 건드리지 않는다: 겹침 {len(both3)}개월, "
                  f"어긋남 {len(off3)}건 {off3[:3]}")

        # c0404 주관적 정치적 성향 분포 (반기, 1월과 7월)
        half = [(L, ideo[L]) for L in ms if L[5:7] in ("01", "07")]
        hlab = [f"{L[:4]}-H{1 if L[5:7] == '01' else 2}" for L, _ in half]
        hcon = [float(v[2]) for _, v in half]
        hmid = [float(v[1]) for _, v in half]
        hpro = [float(v[0]) for _, v in half]
        prev4 = {**(next((x for x in pool if x.get("id") == IDEO_HALF), None)
                    or {}), **(ov.get(IDEO_HALF) or {})}
        p4 = [str(x) for x in (prev4.get("labels") or [])]
        s4 = prev4.get("series") or []
        both4 = [L for L in p4 if L in hlab]
        off4 = []
        if len(s4) == 3:
            for L in both4:
                i, j = p4.index(L), hlab.index(L)
                for k, new in enumerate((hcon, hmid, hpro)):
                    if s4[k][i] is not None and abs(s4[k][i] - new[j]) > 1.01:
                        off4.append((L, k, s4[k][i], new[j]))
        if len(both4) >= 15 and not off4:
            print(f"  {IDEO_HALF} 주관적 정치적 성향 분포(반기): 겹치는 "
                  f"{len(both4)}개 반기가 1%포인트 안에서 같다 "
                  f"({p4[-1] if p4 else '?'} -> {hlab[-1]})")
            if a.apply:
                o = dict(ov.get(IDEO_HALF) or {})
                o.pop("revised", None)
                o.update({
                    "id": IDEO_HALF, "category": "정치",
                    "title": "주관적 정치적 성향 분포",
                    "labels": hlab, "series": [hcon, hmid, hpro],
                    "seriesNames": ["보수.", "중도와 성향 유보.", "진보."],
                    "seriesColors": ["#c0322f", "#9a9a9a", "#2a5ca8"],
                    "unit": "%", "vizType": "line",
                    "source": ("한국갤럽 데일리 오피니언 월별 통합 "
                               "교차집계표, 주관적 정치 성향. 해마다 "
                               f"1월과 7월 값. {hlab[0]}~{hlab[-1]}. "
                               f"단위: %."),
                    "sourceUrl": url, "updated": stamp,
                    "notes": [
                        f"{hlab[-1]}({half[-1][0]}) 기준으로 보수 "
                        f"{hcon[-1]:.0f}%, 중도와 성향 유보 "
                        f"{hmid[-1]:.0f}%, 진보 {hpro[-1]:.0f}% 입니다.",
                        f"{hlab[0]} 에는 보수 {hcon[0]:.0f}%, 중도와 성향 "
                        f"유보 {hmid[0]:.0f}%, 진보 {hpro[0]:.0f}% "
                        f"였습니다.",
                        "반기마다 한 점이 아니라 1월과 7월 한 달의 값을 "
                        "찍은 것입니다. 반기 전체를 평균한 값이 "
                        "아닙니다.",
                        "스스로 고른 성향입니다. 조사기관이 가른 것이 "
                        "아닙니다.",
                        "달마다 보려면 같은 자료로 그린 월별 차트가 "
                        "있습니다.",
                    ],
                })
                ov[IDEO_HALF] = o
                touched.append((IDEO_HALF, prev4, [hlab[-1]], len(hlab)))
        else:
            print(f"  {IDEO_HALF} 는 건드리지 않는다: 겹침 {len(both4)}개, "
                  f"어긋남 {len(off4)}건 {off4[:3]}")

    if fail:
        print("\n겹치는 구간이 어긋나거나 양식이 달라진 차트가 있습니다. "
              "그 차트는 붙이지 않았습니다 — 원자료를 사람이 봐야 합니다.")
    if not a.apply:
        print("\n(미리보기입니다. 반영하려면 --apply)")
        return 1 if fail else 0
    if not touched:
        print("\n붙인 것이 없습니다.")
        return 1 if fail else 0

    json.dump(ov, open(os.path.join(DATA, "overrides.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    cl_path = os.path.join(DATA, "changelog.json")
    cl = json.load(open(cl_path, encoding="utf-8"))
    for cid, base, new, n in touched:
        # full.json 의 원본 제목은 슬라이드 캡션이 섞여 있다(c2071 이 '조국 사태.').
        # overrides 가 덮은 제목이 실제 차트 제목이다.
        title = (ov.get(cid) or {}).get("title") or base.get("title")
        cl.append({"date": datetime.date.today().isoformat(), "slide": base.get("slide"),
                   "id": cid, "title": title, "category": "정치",
                   "mode": "자동 갱신", "n": len(new),
                   "note": "한국갤럽 월별 통합 " + ", ".join(new), "url": url})
        print(f"→ {cid}: {n}점")
    json.dump(cl, open(cl_path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("data/overrides.json 반영. 다음: python3 scripts/build.py")
    return 1 if fail else 0


if __name__ == "__main__":
    sys.exit(main())

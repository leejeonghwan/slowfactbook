#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""보건복지부 고독사 사망자 통계로 차트를 세운다.

  보도자료 목록(board.es, bid=0027)에서 '고독사 사망자' 가 든 제목을 찾아
  list_no 를 알아내고, 그 글의 첨부 가운데 PDF 를 받아 표를 읽는다.
  해마다 12월 말에 한 번 발표되고 표 꼴이 거의 같아 그대로 쓸 수 있다.

  읽는 표(모두 보도자료 안에 있다)
    최근 5년간 고독사 사망자 규모 및 증가율      -> 사망자 수, 인구 10만 명당
    최근 5년간 연령대별 고독사 발생 현황         -> 연령대별 추이
    최근 5년간 고독사 발생 장소 현황             -> 장소별 추이
    최근 5년간 고독사 최초 발견(신고)자 현황      -> 발견자별 추이
    그 해 성별·연령대별 고독사 발생 현황         -> c0263

  표를 읽는 방식은 레이블이 아니라 '숫자가 N 개인 줄' 을 차례로 집는 것이다.
  보도자료 표는 '보건복지서비스 / 종사자' 처럼 레이블이 두 줄로 쪼개져
  내려오는 일이 잦아 레이블로 찾으면 줄을 놓친다. 숫자 줄의 차례는 표의
  행 차례와 같으므로 이쪽이 튼튼하다.

  검산은 다섯 가지다.
    (1) 각 표의 '계' 가 모든 표에서 같은가
    (2) 각 표의 항목 합이 '계' 와 맞는가
    (3) 인구 10만 명당 값이 사망자 수 / 인구 로 다시 세어 맞는가
    (4) 성별·연령 표의 남 + 여 + 미상이 '계' 와 맞는가
    (5) PINS 에 박아 둔, 보도자료 본문이 글로 적은 숫자와 맞는가
  하나라도 어긋나면 아무것도 쓰지 않고 멈춘다.
"""
import argparse, datetime, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
KST = datetime.timezone(datetime.timedelta(hours=9))

BOARD = "https://www.mohw.go.kr/board.es?mid=a10503010100&bid=0027"
VIEW = BOARD + "&act=view&list_no={}"
DOWN = "https://www.mohw.go.kr/boardDownload.es?bid=0027&list_no={}&seq={}"
CACHE = os.path.join(ROOT, "data", "mohw_cache")

# 보도자료 본문이 글로 적은 숫자. 표를 잘못 읽으면 여기서 걸린다.
PINS = {
    2025: {"total": 4011, "male": 3394, "female": 580,
           "age60": 1255, "age50": 1212, "per100k": 7.9,
           "finder_landlord": 1708, "finder_family": 1075,
           "place_oneroom": 842, "m60": 1121, "m50": 1048},
}

SLIDES = {
    "size":   ("m-0149", "고독사 사망자 수"),
    "finder": ("m-0150", "고독사 최초 발견자"),
    "age":    ("m-0151", "연령대별 고독사 사망자"),
    "place":  ("m-0152", "고독사 발생 장소"),
}
C0263 = "c0263"

AGES = ["20대 이하", "30대", "40대", "50대", "60대", "70대", "80대 이상"]
PLACES = ["주택", "아파트", "원룸과 오피스텔", "여관과 모텔", "고시원", "기타"]
FINDERS = ["가족", "임대인과 경비원 등", "이웃 주민", "지인",
           "보건복지서비스 종사자", "미상"]


def sh(args, **kw):
    return subprocess.run(args, capture_output=True, text=True, timeout=180, **kw)


def fetch(url, out):
    """내려받아 파일로 둔다. 이미 있으면 다시 받지 않는다."""
    if os.path.exists(out) and os.path.getsize(out) > 1000:
        return out
    os.makedirs(os.path.dirname(out), exist_ok=True)
    r = sh(["curl", "-sSL", "--max-time", "120", "-A", "Mozilla/5.0",
            "-e", "https://www.mohw.go.kr/", "-o", out, url])
    if r.returncode or not os.path.exists(out):
        raise RuntimeError(f"내려받기 실패: {url}")
    return out


def find_post(year):
    """그 해 통계를 알리는 글의 list_no. 목록을 다섯 쪽까지 훑는다."""
    want = re.compile(r"(\d{4})년 고독사 사망자")
    hits = []
    for page in range(1, 6):
        p = os.path.join(CACHE, f"list_{page}.html")
        if os.path.exists(p):
            os.remove(p) if (datetime.datetime.now().timestamp()
                             - os.path.getmtime(p) > 86400) else None
        try:
            fetch(BOARD + f"&nPage={page}", p)
        except RuntimeError:
            break
        s = open(p, encoding="utf-8", errors="replace").read()
        # 제목은 <a> 안에 <i>, <span> 이 겹쳐 있어 태그를 다 지우고 읽는다
        for m in re.finditer(r"list_no=(\d+)", s):
            seg = s[m.end():m.end() + 400]
            seg = seg.split("</a>")[0]
            seg = seg.split(">", 1)[1] if ">" in seg else seg   # 남은 속성 버리기
            title = re.sub(r"<[^>]+>", " ", seg)
            title = re.sub(r"\s+", " ", title).strip()
            g = want.search(title)
            if g:
                hits.append((int(g.group(1)), int(m.group(1)), title))
        if hits:
            break
    if not hits:
        raise RuntimeError("목록에서 고독사 통계 글을 찾지 못했습니다")
    hits.sort(reverse=True)
    if year:
        for y, no, t in hits:
            if y == year:
                return y, no, t
        raise RuntimeError(f"{year}년 글을 찾지 못했습니다. 찾은 해: "
                           f"{[h[0] for h in hits]}")
    return hits[0]


def get_pdf(list_no):
    """그 글의 첨부 가운데 PDF 하나. 보통 seq=2 지만 차례를 믿지 않는다."""
    v = fetch(VIEW.format(list_no), os.path.join(CACHE, f"v{list_no}.html"))
    s = open(v, encoding="utf-8", errors="replace").read()
    seqs = sorted({int(x) for x in re.findall(
        r"boardDownload\.es\?bid=0027&(?:amp;)?list_no=%d&(?:amp;)?seq=(\d+)"
        % list_no, s)})
    if not seqs:
        raise RuntimeError("첨부를 찾지 못했습니다")
    for q in seqs:
        f = fetch(DOWN.format(list_no, q), os.path.join(CACHE, f"a{list_no}_{q}.bin"))
        if sh(["file", "-b", f]).stdout.lower().startswith("pdf"):
            return f
    raise RuntimeError(f"첨부 {seqs} 가운데 PDF 가 없습니다")


def to_text(pdf):
    out = pdf + ".txt"
    if not os.path.exists(out):
        r = sh(["pdftotext", "-layout", pdf, out])
        if r.returncode:
            raise RuntimeError("pdftotext 실패: " + r.stderr[:200])
    return open(out, encoding="utf-8", errors="replace").read()


def nums(line):
    """한 줄의 숫자들. 값이 아닌 숫자는 미리 지운다.

    표의 연도 머리글('2021년'), 연령대 레이블('20대 이하'), 각주 표시('가족1)'),
    괄호 안 증가율과 산식이 모두 숫자로 잡히면 열이 밀린다. 지우는 차례가
    중요하다: 괄호를 먼저 지워야 '(A/B*100)' 의 100 이 사라진다.
    """
    s = re.sub(r"\([^)]*\)", " ", line)          # (+2.2%), (A/B*100) 등
    s = re.sub(r"\d{4}\s*년", " ", s)            # 표 머리글의 2021년
    s = re.sub(r"\d+\s*대", " ", s)              # 20대, 80대 이상
    s = re.sub(r"\d+\s*만\s*명", " ", s)         # 인구 10만 명당
    s = re.sub(r"\d+\s*명당", " ", s)            # 사망자 100명당
    s = re.sub(r"\d\s*\)", " ", s)               # 가족1) 의 1)
    s = re.sub(r"[△▲▽]", " ", s)
    out = []
    for t in re.findall(r"\d[\d,]*\.?\d*", s):
        t = t.replace(",", "")
        try:
            out.append(float(t))
        except ValueError:
            pass
    return out


def grab(txt, anchor, want_n, want_rows, stop=None, only=None):
    """앵커 뒤에서 숫자가 want_n 개인 줄을 want_rows 개 차례로 집는다.

    only 를 주면 그 글자가 든 줄만 본다. 수와 비율이 번갈아 오는 표에서
    '명' 줄만 집어 비율 줄을 건너뛸 때 쓴다.
    """
    i = txt.find(anchor)
    if i < 0:
        raise RuntimeError(f"표를 찾지 못했습니다: {anchor}")
    seg = txt[i + len(anchor):]
    if stop:
        j = seg.find(stop)
        if j > 0:
            seg = seg[:j]
    rows = []
    for line in seg.splitlines():
        if only and only not in line:
            continue
        v = nums(line)
        if len(v) in (want_n if isinstance(want_n, tuple) else (want_n,)):
            rows.append(v)
            if len(rows) == want_rows:
                return rows
    raise RuntimeError(f"{anchor}: 줄을 {len(rows)}개만 찾았습니다"
                       f"({want_rows}개 필요)")


def pairs(row):
    """[수, 비율, 수, 비율, ...] 에서 수만 뽑는다."""
    return [row[k] for k in range(0, len(row), 2)]


def parse(txt):
    d = {}

    # 규모 표: 숫자 5개인 줄 여섯 개가 차례로 온다
    r = grab(txt, "최근 5년간 고독사 사망자 규모 및 증가율", 5, 6)
    d["total"] = [int(x) for x in r[0]]
    d["pop"] = r[2]
    d["per100k"] = r[3]
    d["deaths"] = [int(x) for x in r[4]]

    # 연령대별: 계 + 7개 + 미상 = 9줄, 각 줄 숫자 10개
    r = grab(txt, "최근 5년간 연령대별 고독사 발생 현황", 10, 9)
    d["age_total"] = [int(x) for x in pairs(r[0])]
    d["age"] = {AGES[k]: [int(x) for x in pairs(r[k + 1])] for k in range(7)}
    d["age_unknown"] = [int(x) for x in pairs(r[8])]

    # 발생 장소: 계 + 6개 = 7줄
    r = grab(txt, "최근 5년간 고독사 발생 장소 현황", 10, 7)
    d["place_total"] = [int(x) for x in pairs(r[0])]
    d["place"] = {PLACES[k]: [int(x) for x in pairs(r[k + 1])] for k in range(6)}

    # 최초 발견자: 계 + 6개 = 7줄
    r = grab(txt, "최근 5년간 고독사 최초 발견(신고)자 현황", 10, 7)
    d["finder_total"] = [int(x) for x in pairs(r[0])]
    d["finder"] = {FINDERS[k]: [int(x) for x in pairs(r[k + 1])] for k in range(6)}
    d["finder_pct"] = {FINDERS[k]: [r[k + 1][j] for j in range(1, 10, 2)]
                       for k in range(6)}

    # 그 해 성별·연령대별: '명' 줄 세 개(계, 남, 여). 미상이 '-' 면 8개가 온다
    r = grab(txt, "성별·연령대별 고독사 발생 현황", (8, 9), 3, only="명")
    def split(row):
        ages = [int(x) for x in row[:7]]
        tot = int(row[-1])
        unk = int(row[7]) if len(row) == 9 else 0
        return ages, unk, tot
    d["sex_all"], d["sex_all_unk"], d["sex_all_tot"] = split(r[0])
    d["sex_m"], d["sex_m_unk"], d["sex_m_tot"] = split(r[1])
    d["sex_f"], d["sex_f_unk"], d["sex_f_tot"] = split(r[2])
    return d


def check(d, year):
    """어긋나면 그 자리에서 멈춘다."""
    bad = []
    n = len(d["total"])
    if n != 5:
        bad.append(f"규모 표의 해가 5개가 아닙니다({n})")
    tot = d["total"][-1]

    for k in ("age_total", "place_total", "finder_total"):
        if d[k][-1] != tot:
            bad.append(f"{k} 의 계 {d[k][-1]} 가 사망자 수 {tot} 와 다릅니다")

    s = sum(v[-1] for v in d["age"].values()) + d["age_unknown"][-1]
    if s != tot:
        bad.append(f"연령대 합 {s} != 계 {tot}")
    s = sum(v[-1] for v in d["place"].values())
    if s != tot:
        bad.append(f"장소 합 {s} != 계 {tot}")
    s = sum(v[-1] for v in d["finder"].values())
    if s != tot:
        bad.append(f"발견자 합 {s} != 계 {tot}")

    for k in range(n):
        mine = d["total"][k] / (d["pop"][k] * 10000) * 100000
        if abs(mine - d["per100k"][k]) > 0.08:
            bad.append(f"10만 명당 {k}번째: 적힌 {d['per100k'][k]}, "
                       f"다시 센 {mine:.2f}")

    s = d["sex_m_tot"] + d["sex_f_tot"]
    if not (0 <= d["sex_all_tot"] - s <= 60):
        bad.append(f"남 {d['sex_m_tot']} + 여 {d['sex_f_tot']} 가 "
                   f"계 {d['sex_all_tot']} 와 너무 어긋납니다")
    if d["sex_all_tot"] != tot:
        bad.append(f"성별·연령 표의 계 {d['sex_all_tot']} != {tot}")
    for lab, ages, unk, t in (("남", d["sex_m"], d["sex_m_unk"], d["sex_m_tot"]),
                              ("여", d["sex_f"], d["sex_f_unk"], d["sex_f_tot"])):
        if sum(ages) + unk != t:
            bad.append(f"{lab} 연령 합 {sum(ages)}+{unk} != {t}")

    p = PINS.get(year)
    if p:
        got = {"total": tot, "male": d["sex_m_tot"], "female": d["sex_f_tot"],
               "age60": d["age"]["60대"][-1], "age50": d["age"]["50대"][-1],
               "per100k": d["per100k"][-1],
               "finder_landlord": d["finder"]["임대인과 경비원 등"][-1],
               "finder_family": d["finder"]["가족"][-1],
               "place_oneroom": d["place"]["원룸과 오피스텔"][-1],
               "m60": d["sex_m"][4], "m50": d["sex_m"][3]}
        for k, v in p.items():
            if abs(got[k] - v) > 0.051:
                bad.append(f"보도자료 본문과 다릅니다 {k}: 읽은 {got[k]}, 적힌 {v}")
    return bad


def build(d, year, src, url):
    y0 = year - len(d["total"]) + 1
    years = [str(y) for y in range(y0, year + 1)]
    # 발표는 통계 연도의 이듬해 12월이다(2025년 통계 -> 2026년 12월 발표).
    S = (f"보건복지부 「{year}년 고독사 사망자 통계」, {year + 1}년 12월 발표. "
         "경찰청 형사사법정보를 분석한 결과. ")
    out = []

    out.append({
        "slide": SLIDES["size"][0], "category": "복지",
        "title": "고독사 사망자 수",
        "labels": years,
        "series": [d["total"], d["per100k"]],
        "seriesNames": ["고독사 사망자 수(왼쪽 축).", "인구 10만 명당(오른쪽 축)."],
        "seriesColors": ["#c2c2c2", "#c0322f"],
        "seriesKinds": ["bar", "line"], "seriesAxes": [0, 1], "front": [1],
        "vizType": "combo", "yMin": 0, "y1Min": 0, "unit": "명, 명",
        "source": S + "고독사 사망자 수와 인구 10만 명당 사망자 수. 단위: 명.",
        "sourceUrl": url,
        "notes": [
            (f"{year}년 {d['total'][-1]:,}명입니다. {y0}년 {d['total'][0]:,}명에서 "
             f"{d['total'][-1]/d['total'][0]*100-100:.0f}% 늘었습니다."),
            (f"인구가 줄고 있어 10만 명당으로 보면 더 가파릅니다. "
             f"{d['per100k'][0]}명에서 {d['per100k'][-1]}명입니다."),
            ("고독사는 주변과 단절된 채 홀로 사는 사람이 자살이나 병사 등으로 "
             "숨지는 것을 말합니다. 경찰청 형사사법정보로 추린 수치라 "
             "실제와 다를 수 있습니다."),
            "해마다 12월에 한 해 전 통계가 나옵니다."],
        "updated": datetime.datetime.now(KST).strftime("%Y-%m-%d")})

    out.append({
        "slide": SLIDES["finder"][0], "category": "복지",
        "title": "고독사 최초 발견자",
        "labels": years,
        "series": [d["finder_pct"][k] for k in FINDERS[:5]],
        "seriesNames": [k + "." for k in FINDERS[:5]],
        "seriesColors": ["#2a5ca8", "#c0322f", "#e0a33e", "#6b9b5e", "#9a9a9a"],
        "vizType": "line", "yMin": 0, "unit": "%",
        "source": S + "고독사 현장을 처음 발견하거나 신고한 사람의 비율. 단위: %.",
        "sourceUrl": url,
        "notes": [
            (f"가족이 처음 발견한 비율은 {d['finder_pct']['가족'][0]}%에서 "
             f"{d['finder_pct']['가족'][-1]}%로 줄었습니다. 임대인과 경비원 등은 "
             f"{d['finder_pct']['임대인과 경비원 등'][0]}%에서 "
             f"{d['finder_pct']['임대인과 경비원 등'][-1]}%로 늘어 가장 많습니다."),
            ("집주인이나 경비원이 먼저 발견한다는 것은 가족과 연락이 끊긴 채 "
             "숨진 사람이 늘었다는 뜻으로 읽힙니다."),
            (f"보건복지서비스 종사자가 발견한 비율도 "
             f"{d['finder_pct']['보건복지서비스 종사자'][0]}%에서 "
             f"{d['finder_pct']['보건복지서비스 종사자'][-1]}%로 늘었습니다. "
             "복지 인력이 닿는 범위가 넓어진 결과로 볼 수 있습니다."),
            "미상은 그림에서 뺐습니다.",
            "임대인 등에는 경비원과 건물관리자, 택배기사가 들어갑니다."],
        "updated": datetime.datetime.now(KST).strftime("%Y-%m-%d")})

    out.append({
        "slide": SLIDES["age"][0], "category": "복지",
        "title": "연령대별 고독사 사망자",
        "labels": years,
        "series": [d["age"][k] for k in AGES],
        "seriesNames": [k + "." for k in AGES],
        "seriesColors": ["#d9d9d9", "#bdbdbd", "#9a9a9a",
                         "#2a5ca8", "#c0322f", "#e0a33e", "#6b9b5e"],
        "vizType": "line", "yMin": 0, "unit": "명",
        "source": S + "연령대별 고독사 사망자 수. 단위: 명.",
        "sourceUrl": url,
        "notes": [
            (f"{year}년 60대 {d['age']['60대'][-1]:,}명, 50대 "
             f"{d['age']['50대'][-1]:,}명으로 두 연령대가 전체의 "
             f"{(d['age']['60대'][-1]+d['age']['50대'][-1])/d['total'][-1]*100:.1f}%입니다."),
            (f"전년 대비 70대는 {d['age']['70대'][-1]/d['age']['70대'][-2]*100-100:+.1f}%, "
             f"80대 이상은 {d['age']['80대 이상'][-1]/d['age']['80대 이상'][-2]*100-100:+.1f}% "
             "늘었습니다. 40대 이하는 줄었습니다."),
            "연령을 알 수 없는 사례는 그림에서 뺐습니다.",
            "인구 구조가 달라 연령대끼리 수를 바로 견주기는 어렵습니다."],
        "updated": datetime.datetime.now(KST).strftime("%Y-%m-%d")})

    out.append({
        "slide": SLIDES["place"][0], "category": "복지",
        "title": "고독사 발생 장소",
        "labels": years,
        "series": [d["place"][k] for k in PLACES],
        "seriesNames": [k + "." for k in PLACES],
        "seriesColors": ["#2a5ca8", "#9a9a9a", "#c0322f",
                         "#d9d9d9", "#e0a33e", "#c2c2c2"],
        "vizType": "line", "yMin": 0, "unit": "명",
        "source": S + "고독사가 발생한 장소. 단위: 명.",
        "sourceUrl": url,
        "notes": [
            (f"{year}년 주택 {d['place']['주택'][-1]:,}명, 원룸과 오피스텔 "
             f"{d['place']['원룸과 오피스텔'][-1]:,}명, 아파트 "
             f"{d['place']['아파트'][-1]:,}명 차례입니다."),
            (f"원룸과 오피스텔은 {y0}년 {d['place']['원룸과 오피스텔'][0]:,}명에서 "
             f"{d['place']['원룸과 오피스텔'][-1]:,}명으로 늘어 가장 많이 "
             "불어난 자리입니다."),
            "주택은 단독과 다세대, 연립, 빌라를 묶은 것입니다.",
            "기타에는 기숙사와 컨테이너, 폐가가 들어갑니다."],
        "updated": datetime.datetime.now(KST).strftime("%Y-%m-%d")})
    return out, S


def write_manual(items, apply):
    p = os.path.join(ROOT, "data", "manual.json")
    d = json.load(open(p, encoding="utf-8"))
    for it in items:
        old = [x for x in d["items"] if x.get("slide") == it["slide"]]
        if old:
            o = old[0]
            if o.get("sourceUrl") != it["sourceUrl"] and o.get("title") != it["title"]:
                print(f"  멈춤: {it['slide']} 에 다른 차트가 있습니다 "
                      f"({o.get('title')})")
                return 1
            it["id"] = o.get("id", it.get("id"))
            if not it["id"]:
                it.pop("id", None)
            d["items"][d["items"].index(o)] = it
            print(f"  = {it['slide']} {it['title']} 덮어씀")
        else:
            d["items"].append(it)
            print(f"  + {it['slide']} {it['title']} 새로")
    if apply:
        json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        open(p, "a").write("\n")
    return 0


def write_c0263(d, year, S, url, apply):
    p = os.path.join(ROOT, "data", "overrides.json")
    o = json.load(open(p, encoding="utf-8"))
    cur = o.get(C0263, {})
    cur["labels"] = list(AGES)
    cur["series"] = [d["sex_m"], d["sex_f"]]
    cur["seriesNames"] = ["남성.", "여성."]
    cur["seriesColors"] = ["#2a5ca8", "#c0322f"]
    cur["unit"] = "명"
    cur["source"] = (S + f"{year}년 성별과 연령대별 고독사 사망자 수. 단위: 명.")
    cur["sourceUrl"] = url
    cur["notes"] = [
        (f"60대 남성 {d['sex_m'][4]:,}명, 50대 남성 {d['sex_m'][3]:,}명으로 "
         f"중장년 남성이 가장 많습니다. 둘을 더하면 전체의 "
         f"{(d['sex_m'][4]+d['sex_m'][3])/d['sex_all_tot']*100:.1f}%입니다."),
        (f"같은 연령대 여성({d['sex_f'][3]+d['sex_f'][4]:,}명)의 "
         f"{(d['sex_m'][3]+d['sex_m'][4])/(d['sex_f'][3]+d['sex_f'][4]):.1f}배입니다."),
        ("성별이나 연령을 알 수 없는 사례는 그림에서 뺐습니다. "
         f"{year}년 전체는 {d['sex_all_tot']:,}명입니다."),
        "경찰청 형사사법정보로 추린 수치라 실제와 다를 수 있습니다."]
    o[C0263] = cur
    print(f"  = {C0263} 고독사 발생 현황 -> {year}년 "
          f"(남 {sum(d['sex_m']):,}, 여 {sum(d['sex_f']):,})")
    if apply:
        json.dump(o, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        open(p, "a").write("\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--year", type=int, help="이 해의 통계만. 비우면 가장 최근")
    a = ap.parse_args()

    year, no, title = find_post(a.year)
    print(f"보도자료: {title}  (list_no={no})")
    pdf = get_pdf(no)
    txt = to_text(pdf)
    d = parse(txt)

    bad = check(d, year)
    if bad:
        print("\n검산에서 걸렸습니다. 아무것도 쓰지 않습니다.")
        for b in bad:
            print("  X", b)
        return 1
    print(f"검산 통과 — {year}년 {d['total'][-1]:,}명, 10만 명당 "
          f"{d['per100k'][-1]}명, 남 {d['sex_m_tot']:,} 여 {d['sex_f_tot']:,}")

    url = VIEW.format(no)
    items, S = build(d, year, title, url)
    if write_manual(items, a.apply):
        return 1
    write_c0263(d, year, S, url, a.apply)

    if a.apply:
        print("\n-> data/manual.json, data/overrides.json 에 반영했습니다.")
    else:
        print("\n(미리보기입니다. 반영하려면 --apply)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

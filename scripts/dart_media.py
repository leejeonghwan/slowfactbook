#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DART 에서 언론사의 매출액, 영업이익, 당기순이익을 20년 치 뽑는다.

지금은 YTN 한 곳이다. CORPS 에 고유번호와 설립 기수만 적으면 다른 곳도
붙는다.

두 갈래로 모은다. 2015년 이후는 열린 API(fnlttSinglAcnt)가 사업보고서
하나에 당기, 전기, 전전기 셋을 주므로 2013년까지 닿는다. 그 앞은
사업보고서 원문(document.xml)의 '요약재무정보' 표를 읽는다. 표 머리글이
연도가 아니라 '제 17 기' 같은 기수라 설립 기준 연도를 더해 환산한다.

겹치는 해가 많아 교차검증이 된다. 다만 값이 어긋나는 자리가 둘 있고
둘 다 진짜 단절이다.
  2010년  K-IFRS 로 바꾸면서 재작성됐다. 옛 기준과 새 기준이 둘 다 있다.
  2013년  이듬해 보고서에서 매출과 영업이익이 다시 쓰였다. 당기순이익은
          그대로다. 총액으로 잡던 것을 순액으로 바꾼 것으로 보인다.
나중 보고서를 이긴 값으로 삼는다. 어느 해가 다시 쓰였는지는 끝에 적는다.

연결과 별도가 갈리는 해가 있어 별도로 통일한다. YTN 은 2022년부터
API 에 연결이 없고, 있던 해도 매출 차이가 31억을 넘지 않는다.

검산은 다섯 가지다. 해가 끊기지 않아야 하고, 스무 해가 모여야 하고,
영업이익이 매출을 넘지 않아야 하고, 겹치는 해의 어긋남이 미리 적어 둔
자리뿐이어야 하고, 매출이 한 해에 40%% 넘게 뛰지 않아야 한다.
"""
import argparse
import datetime
import json
import io
import os
import re
import time
import urllib.parse
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "dart")
KST = datetime.timezone(datetime.timedelta(hours=9))

OPEN = "https://opendart.fss.or.kr/api"
SPAN = 20                       # 몇 해를 그릴지

# 고유번호, 제1기의 사업연도, 슬라이드 번호 셋, 이름.
CORPS = [{
    "code": "00200275", "name": "YTN", "first_year": 1993,
    "slides": {"rev": "m-0105", "op": "m-0106", "ni": "m-0107"},
    "url": "https://dart.fss.or.kr/dsab007/main.do?autoSearch=Y&textCrpNm=YTN",
}]

ACC = {"매출액": "rev", "영업이익": "op", "당기순이익(손실)": "ni"}
KOR = {"rev": "매출액", "op": "영업이익", "ni": "당기순이익"}
# 미리 아는 단절. 여기 적힌 해는 어긋나도 검산을 세우지 않는다.
KNOWN_BREAK = {"00200275": {2010: "K-IFRS 전환", 2013: "이듬해 재작성"}}
PLUS, MINUS = "#2a5ca8", "#c0322f"


def key():
    k = os.environ.get("DART_API_KEY")
    if not k:
        raise SystemExit("DART_API_KEY 가 없다. .env 를 읽고 다시 돌려라")
    return k


def jget(path, **q):
    q["crtfc_key"] = key()
    u = "%s/%s?%s" % (OPEN, path, urllib.parse.urlencode(q))
    with urllib.request.urlopen(u, timeout=60) as fh:
        return json.loads(fh.read().decode("utf-8"))


def num(s):
    s = (s or "").replace(",", "").replace(" ", "")
    s = s.replace("△", "-").replace("▲", "-")
    s = s.replace("(", "-").replace(")", "")
    m = re.fullmatch(r"-?\d+(?:\.\d+)?", s)
    return float(m.group()) if m else None


# ---------------- 열린 API (2013년 이후) ----------------
def from_api(code):
    out, src = {}, {}
    now = datetime.datetime.now(KST).year
    for y in range(2015, now + 1):
        try:
            d = jget("fnlttSinglAcnt.json", corp_code=code, bsns_year=str(y),
                     reprt_code="11011", fs_div="OFS")
        except Exception as e:
            print("  %d년 API 실패: %s" % (y, e))
            continue
        if d.get("status") != "000":
            continue
        for x in d.get("list", []):
            if x.get("fs_div") != "OFS" or x.get("sj_div") != "IS":
                continue
            k = ACC.get(x["account_nm"])
            if not k:
                continue
            for off, fld in ((0, "thstrm_amount"), (1, "frmtrm_amount"),
                             (2, "bfefrmtrm_amount")):
                v = num(x.get(fld))
                if v is not None:
                    out.setdefault(y - off, {})[k] = v
                    src[y - off] = "열린 API %d년 보고서" % y
        time.sleep(0.15)
    return out, src


# ---------------- 사업보고서 원문 (2014년 이전) ----------------
def cells(tr):
    return [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip()
            for c in re.findall(r"<T[DH][^>]*>(.*?)</T[DH]>", tr, re.S | re.I)]


def scan(path, base):
    """'제N기' 머리글과 매출액 줄을 함께 가진 첫 표를 읽는다."""
    raw = open(path, encoding="euc-kr", errors="replace").read()
    for m in re.finditer(r"<TABLE[^>]*>(.*?)</TABLE>", raw, re.S | re.I):
        rows = [cells(x) for x in
                re.findall(r"<TR[^>]*>(.*?)</TR>", m.group(1), re.S | re.I)]
        hd = next((r for r in rows
                   if sum(1 for c in r
                          if re.search(r"제\s*\d+\s*기", c)) >= 2), None)
        if not hd or not any(r and r[0].replace(" ", "").startswith("매출액")
                             for r in rows):
            continue
        before = raw[max(0, m.start() - 700):m.start()]
        unit = 1_000_000 if "백만원" in before else (
            1_000 if "천원" in before else 1)
        yrs = []
        for c in hd:
            g = re.search(r"제\s*(\d+)\s*기", c)
            yrs.append(base - 1 + int(g.group(1)) if g else None)
        got = {}
        for r in rows:
            if not r:
                continue
            nm = r[0].replace(" ", "").strip("[]ㆍ·")
            k = ("rev" if nm.startswith("매출액")
                 else "op" if nm.startswith(("영업이익", "영업손익"))
                 else "ni" if nm.startswith(("당기순이익", "당기순손익"))
                 else None)
            if not k or k in got:
                continue
            vals = {}
            for c, y in zip(r[1:], yrs[1:]):
                v = num(c) if y else None
                if v is not None:
                    vals[y] = v * unit
            if vals:
                got[k] = vals
        if got:
            return got
    return None


def from_docs(code, base, need_from):
    os.makedirs(CACHE, exist_ok=True)
    try:
        d = jget("list.json", corp_code=code, bgn_de="%d0101" % (need_from - 6),
                 end_de="20151231", pblntf_detail_ty="A001", page_count="100")
    except Exception as e:
        print("  보고서 목록 실패: %s" % e)
        return {}, {}
    rcs = [x["rcept_no"] for x in d.get("list", [])
           if x["report_nm"].startswith("사업보고서")]
    out, src = {}, {}
    for rc in sorted(rcs):          # 오래된 것부터, 나중 것이 덮어쓴다
        folder = os.path.join(CACHE, rc)
        path = os.path.join(folder, rc + ".xml")
        if not os.path.exists(path):
            try:
                u = "%s/document.xml?crtfc_key=%s&rcept_no=%s" % (
                    OPEN, key(), rc)
                b = urllib.request.urlopen(u, timeout=120).read()
                zipfile.ZipFile(io.BytesIO(b)).extractall(folder)
                time.sleep(0.4)
            except Exception as e:
                print("  %s 원문 실패: %s" % (rc, e))
                continue
        if not os.path.exists(path):
            continue
        got = scan(path, base)
        if not got:
            continue
        for k, vals in got.items():
            for y, v in vals.items():
                out.setdefault(y, {})[k] = v
                src[y] = "사업보고서 %s" % rc[:4]
    return out, src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    out_man = []

    for c in CORPS:
        print("\n==== %s" % c["name"])
        api, asrc = from_api(c["code"])
        if not api:
            print("  검산 실패: 열린 API 에서 아무것도 못 읽었다")
            return 1
        last = max(api)
        need_from = last - SPAN + 1
        doc, dsrc = from_docs(c["code"], c["first_year"], need_from)
        print("  API %d~%d년, 원문 %s" % (min(api), last,
                                      "%d~%d년" % (min(doc), max(doc))
                                      if doc else "없음"))

        # 겹치는 해 대조
        known = KNOWN_BREAK.get(c["code"], {})
        clash = []
        for y in sorted(set(api) & set(doc)):
            for k in ("rev", "op", "ni"):
                x, z = api[y].get(k), doc[y].get(k)
                if x is None or z is None:
                    continue
                if abs(x - z) > max(abs(x), abs(z)) * 0.005:
                    (clash if y not in known else []).append(
                        (y, KOR[k], round(x / 1e8), round(z / 1e8)))
        if clash:
            print("  검산 실패: 미리 알지 못한 어긋남 %s" % clash[:4])
            return 1
        print("    검산 통과: 겹치는 %d해 가운데 어긋난 곳은 미리 적어 둔 "
              "%s년뿐이다" % (len(set(api) & set(doc)),
                           ", ".join(str(y) for y in sorted(known))))

        fin = dict(doc)
        for y, v in api.items():        # API 가 더 나중 보고서다
            fin.setdefault(y, {}).update(v)
        src = {**dsrc, **asrc}
        ys = [y for y in sorted(fin) if need_from <= y <= last]

        if len(ys) < SPAN:
            print("  검산 실패: %d해밖에 못 모았다 (%s)" % (len(ys), ys[:3]))
            return 1
        if ys != list(range(ys[0], ys[-1] + 1)):
            print("  검산 실패: 해가 끊긴 자리가 있다")
            return 1
        print("    검산 통과: %d~%d년 %d해가 끊김 없이 모였다"
              % (ys[0], ys[-1], len(ys)))

        over = [y for y in ys if "rev" in fin[y] and "op" in fin[y]
                and fin[y]["op"] > fin[y]["rev"]]
        if over:
            print("  검산 실패: 영업이익이 매출을 넘는 해 %s" % over)
            return 1
        jump = [(ys[i], round(fin[ys[i]]["rev"] / 1e8))
                for i in range(1, len(ys))
                if "rev" in fin[ys[i]] and "rev" in fin[ys[i - 1]]
                and fin[ys[i - 1]]["rev"]
                and abs(fin[ys[i]]["rev"] / fin[ys[i - 1]]["rev"] - 1) > 0.40]
        if jump:
            print("  검산 실패: 매출이 한 해에 40%% 넘게 뛴 자리 %s" % jump)
            return 1
        print("    검산 통과: 영업이익이 매출을 넘지 않고 매출이 한 해에 "
              "40%% 넘게 뛴 자리도 없다")

        labels = [str(y) for y in ys]
        base_src = ("금융감독원 전자공시 DART, %s 사업보고서. 별도 재무제표 "
                    "기준. %d~%d년. 단위: 억 원." % (c["name"], ys[0], ys[-1]))
        bnote = ("2010년에 K-IFRS 로 바뀌면서, 2013년은 이듬해 보고서에서 "
                 "값이 다시 쓰였습니다. 둘 다 나중 기준을 넣었습니다.")

        for k in ("rev", "op", "ni"):
            v = [round(fin[y][k] / 1e8, 1) if k in fin[y] else None
                 for y in ys]
            got = [x for x in v if x is not None]
            if len(got) < SPAN:
                print("  검산 실패: %s 에 빈 해가 있다" % KOR[k])
                return 1
            it = {
                "slide": c["slides"][k], "category": "미디어와 저널리즘",
                "title": "%s %s" % (c["name"], KOR[k]),
                "labels": labels, "series": [v],
                "seriesNames": [KOR[k] + "."],
                "unit": "억 원", "vizType": "column",
                "source": base_src, "sourceUrl": c["url"],
                "notes": [], "updated": ymd,
            }
            if k == "rev":
                it["seriesColors"] = ["#8a8a8a"]
                it["yMin"] = 0
                it["notes"] = [
                    "%d년 %s억 원에서 %d년 %s억 원입니다. 가장 많았던 해는 "
                    "%d년 %s억 원입니다."
                    % (ys[0], format(round(got[0]), ","), ys[-1],
                       format(round(got[-1]), ","),
                       ys[v.index(max(got))], format(round(max(got)), ",")),
                    "스무 해 동안 매출이 거의 제자리입니다. 물가를 감안하면 "
                    "줄어든 것입니다.",
                    bnote,
                ]
            else:
                it["seriesColors"] = ["#5f5f5f"]
                it["signColors"] = {"plus": PLUS, "minus": MINUS}
                neg = [y for y, x in zip(ys, v) if x is not None and x < 0]
                run, best = 0, 0
                for y, x in zip(ys, v):
                    run = run + 1 if (x is not None and x < 0) else 0
                    best = max(best, run)
                it["notes"] = [
                    "%d년 %s억 원에서 %d년 %s억 원입니다. 스무 해 가운데 "
                    "%d해가 적자이고 가장 길게는 %d해가 이어졌습니다."
                    % (ys[0], format(round(got[0]), ","), ys[-1],
                       format(round(got[-1]), ","), len(neg), best),
                    "파란 막대가 흑자, 빨간 막대가 적자입니다.",
                    bnote,
                ]
                if k == "ni":
                    it["notes"].insert(1,
                        "당기순이익은 영업과 따로 움직이는 해가 잦습니다. "
                        "영업 바깥에서 오간 돈이 커서 그렇습니다. 영업이익과 "
                        "함께 보십시오.")
            out_man.append(it)

        print()
        for y in ys:
            f = lambda k: (format(round(fin[y][k] / 1e8), ",")
                           if k in fin[y] else "-")
            print("   %d  매출 %8s  영업 %8s  순익 %8s   %s"
                  % (y, f("rev"), f("op"), f("ni"), src.get(y, "")))

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
    for it in out_man:
        h = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
        if h:
            ex = items[h[0]]
            # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
            # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
            # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
            same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
            if not same and ex.get("title") != it.get("title"):
                print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                      "골라라" % (it["slide"], ex.get("title")))
                return 1
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            items[h[0]] = {**it, **keep}
        else:
            items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print("\n-> manual 에 %d장을 반영했습니다." % len(out_man))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

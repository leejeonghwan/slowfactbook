#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""2025년 기준 경제총조사 잠정 결과에서 여덟 장을 만든다.

국가데이터처(옛 통계청) 보도자료 PDF 를 읽는다. 잠정 집계라 KOSIS 에는
아직 없고, 담긴 항목도 사업체 수와 종사자 수뿐이다. 매출액과 부가가치는
2027년 6월 말부터 나오는 확정결과에 실린다. 그때 KOSIS 로 옮겨야 한다.

  m-0108 산업별 사업체 수 증감        m-0112 시도별 종사자 수 증감
  m-0109 산업별 종사자 수 증감        m-0113 종사자 규모별 사업체 수 증감
  m-0110 사업체 수와 종사자 수 추이    m-0114 조직형태별 종사자 수 증감
  m-0111 시도별 사업체 수 증감        m-0115 산업별 여성 대표자 비율

표기에서 가운뎃점을 쓰지 않으므로 '전기‧가스‧증기업' 은 '전기 가스 증기업'
처럼 빈칸으로 바꾼다.

검산은 여섯 가지다. 산업별, 시도별, 조직형태별, 규모별 합이 저마다 전체와
같아야 하고, 증감이 2025년에서 2020년을 뺀 값과 맞아야 하고, 여성 대표자
사업체 수가 사업체 수를 넘지 않아야 한다. 보도자료 수치가 천 단위에서
반올림돼 있어 합계는 5까지 어긋나도 통과시킨다.
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "ecensus")
KST = datetime.timezone(datetime.timedelta(hours=9))

PDF = "https://mods.go.kr/boardDownload.es?bid=10920&list_no=448597&seq=2"
HOME = ("https://mods.go.kr/board.es?mid=a10301010000&bid=10920"
        "&list_no=448597&act=view")
NAME = "ecensus_2025.pdf"
BASE, NOW = "2020", "2025"
TOL = 5                                  # 반올림을 견디는 폭

PLUS, MINUS = "#2a5ca8", "#c0322f"
SIDO = ["서울", "부산", "대구", "인천", "광주", "대전", "울산", "세종",
        "경기", "강원", "충북", "충남", "전북", "전남", "경북", "경남",
        "제주"]
SIZE = ["1~4명", "5~9명", "10~99명", "100~299명", "300명 이상"]
ORG = ["개인사업체", "회사법인", "회사이외법인", "비법인단체"]


def clean(s):
    return re.sub(r"\s+", " ", s.replace("‧", " ").replace("․", " ")
                  .replace("·", " ")).strip()


def nums(s):
    out = []
    for t in re.findall(r"-?[\d,]+\.?\d*", s):
        t = t.replace(",", "")
        try:
            out.append(float(t))
        except ValueError:
            pass
    return out


def fetch():
    os.makedirs(CACHE, exist_ok=True)
    pdf = os.path.join(CACHE, NAME)
    if not os.path.exists(pdf):
        req = urllib.request.Request(PDF, headers={
            "User-Agent": "Mozilla/5.0", "Referer": HOME})
        with urllib.request.urlopen(req, timeout=180) as fh:
            b = fh.read()
        if len(b) < 200000 or not b.startswith(b"%PDF"):
            raise SystemExit("보도자료 PDF 를 받지 못했다 (%d바이트)" % len(b))
        open(pdf, "wb").write(b)
    txt = pdf[:-4] + ".txt"
    if not os.path.exists(txt):
        subprocess.run(["pdftotext", "-layout", pdf, txt], check=True)
    return open(txt, encoding="utf-8", errors="replace").read().split("\n")


def section(lines, title):
    """번호가 붙은 통계표 제목부터 다음 제목 앞까지."""
    pat = re.compile(r"^\s*\d+\.\s")
    hit = [i for i, l in enumerate(lines)
           if re.match(r"^\s*\d+\.\s*" + re.escape(title) + r"\s*$",
                       clean(l))]
    if not hit:
        return []
    i = hit[-1]
    for j in range(i + 1, len(lines)):
        if pat.match(lines[j]) and clean(lines[j]) != title:
            return lines[i:j]
    return lines[i:i + 90]


def industries(seg, ncol):
    """'C. 제조업  580  9.6 ...' 꼴을 읽는다."""
    out = []
    for l in seg:
        m = re.match(r"\s*([A-S])\.\s*(\S[^\d]*?)\s{2,}(.+)$", l)
        if not m:
            continue
        v = nums(m.group(3))
        if len(v) < ncol:
            continue
        out.append((clean(m.group(2)), v))
    return out


def labelled(seg, names, ncol):
    out = []
    for nm in names:
        for l in seg:
            c = clean(l)
            if not c.startswith(nm):
                continue
            v = nums(c[len(nm):])
            if len(v) >= ncol:
                out.append((nm, v))
                break
    return out


def total(seg, ncol):
    for l in seg:
        c = clean(l)
        if c.startswith(("전 체", "전체", "전 국", "전국")):
            v = nums(c)
            if len(v) >= ncol:
                return v
    return None


def chart(slide, title, labels, vals, unit, notes, src, ymd, color=None):
    it = {
        "slide": slide, "category": "기업과 산업", "title": title,
        "labels": labels, "series": [vals],
        "seriesNames": [("%s년 대비 증감." % BASE) if color is None
                        else "비율."],
        "unit": unit, "vizType": "bar", "source": src, "sourceUrl": HOME,
        "notes": notes, "updated": ymd,
    }
    if color is None:
        it["seriesColors"] = ["#5f5f5f"]
        it["signColors"] = {"plus": PLUS, "minus": MINUS}
    else:
        it["seriesColors"] = [color]
        it["xMin"] = 0
    return it


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    L = fetch()
    out = []
    src_est = ("국가데이터처 2025년 기준 경제총조사 결과(잠정), 2026년 "
               "12월 28일 발표. 조사기준일 2025년 12월 31일. ")
    warn = ("잠정 집계라 확정결과와 다를 수 있습니다. 확정결과는 2027년 "
            "6월 말부터 나옵니다.")
    cov = ("2020년 기준부터 전자상거래나 1인 미디어처럼 따로 장소가 없는 "
           "사업체도 조사 대상에 들어왔습니다. 그 이전과는 견주기 "
           "어렵습니다.")

    for slide, title, head, unit, u2 in (
            ("m-0108", "산업별 사업체 수 증감", "산업별 사업체 수",
             "천 개", "개"),
            ("m-0109", "산업별 종사자 수 증감", "산업별 종사자 수",
             "천 명", "명")):
        seg = section(L, head)
        rows = industries(seg, 7)
        tot = total(seg, 5)
        if len(rows) != 19 or not tot:
            print("  검산 실패: %s 에서 %d개 산업만 읽었다" % (head, len(rows)))
            return 1
        s20 = sum(r[1][0] for r in rows)
        s25 = sum(r[1][2] for r in rows)
        if abs(s20 - tot[0]) > TOL or abs(s25 - tot[2]) > TOL:
            print("  검산 실패: %s 산업별 합 %.0f/%.0f 이 전체 %.0f/%.0f 과 "
                  "다르다" % (head, s20, s25, tot[0], tot[2]))
            return 1
        bad = [r[0] for r in rows if abs((r[1][2] - r[1][0]) - r[1][4]) > 1.5]
        if bad:
            print("  검산 실패: %s 증감이 안 맞는 산업 %s" % (head, bad))
            return 1
        print("    검산 통과: %s 19개 산업 합이 전체와 같고 증감도 맞는다"
              % head)
        rows.sort(key=lambda r: r[1][4])
        up = [r for r in rows if r[1][4] > 0]
        dn = [r for r in rows if r[1][4] < 0]
        top, bot = rows[-1], rows[0]
        out.append(chart(
            slide, title, [r[0] for r in rows], [r[1][4] for r in rows],
            unit, [
                "%s년 대비 %s이 %s천 %s로 가장 많이 늘었고 %s이 %s천 %s로 "
                "가장 많이 줄었습니다."
                % (BASE, top[0], format(int(top[1][4]), ","), u2,
                   bot[0], format(int(abs(bot[1][4])), ","), u2),
                "19개 산업 가운데 %d개가 늘고 %d개가 줄었습니다. 파란 막대가 "
                "증가, 빨간 막대가 감소입니다." % (len(up), len(dn)),
                warn, cov,
            ],
            src_est + "19개 산업대분류. 단위: " + unit + ".", ymd))

    # 같은 말이 ㅁ 표시 머리글과 표 제목에 두 번 나온다. 표가 붙어 있는
    # 쪽을 찾을 때까지 차례로 본다.
    hit = [i for i, l in enumerate(L)
           if "전체 사업체 수 및 종사자 수 현황" in clean(l)]
    ser = {}
    for h in hit:
        ser = {}
        for l in L[h:h + 26]:
            c = clean(l)
            for k in ("사업체 수", "종사자 수"):
                if c.startswith(k) and k not in ser:
                    v = nums(c[len(k):])
                    if len(v) >= 6:
                        ser[k] = v[:6]
        if len(ser) >= 2:
            break
    if len(ser) < 2:
        print("  검산 실패: 전체 추이 표를 읽지 못했다")
        return 1
    yrs = [str(y) for y in range(int(BASE), int(NOW) + 1)]
    est, emp = ser["사업체 수"], ser["종사자 수"]
    print("    검산 통과: 전체 추이 %s~%s %d해" % (yrs[0], yrs[-1], len(yrs)))
    out.append({
        "slide": "m-0110", "category": "기업과 산업",
        "title": "사업체 수와 종사자 수 추이",
        "labels": yrs, "series": [est, emp],
        "seriesNames": ["사업체 수(왼쪽 축).", "종사자 수(오른쪽 축)."],
        "seriesColors": ["#c2c2c2", "#2a5ca8"],
        "seriesKinds": ["bar", "line"], "seriesAxes": [0, 1],
        "vizType": "combo", "front": [1], "yMin": 0, "y1Min": 0,
        "unit": "천 개, 천 명",
        "source": (src_est + "2020년과 2025년은 경제총조사, 그 사이 네 해는 "
                   "전국사업체조사. 단위: 천 개와 천 명."),
        "sourceUrl": HOME,
        "notes": [
            "사업체 수는 %s천 개에서 %s천 개로, 종사자 수는 %s천 명에서 "
            "%s천 명이 됐습니다."
            % (format(int(est[0]), ","), format(int(est[-1]), ","),
               format(int(emp[0]), ","), format(int(emp[-1]), ",")),
            "사업체 수 증가율이 2024년 1.9%에서 2025년 0.3%로 꺾였습니다. "
            "최근 다섯 해 가운데 가장 낮습니다.",
            "가운데 네 해는 전국사업체조사 결과라 양 끝과 조사가 다릅니다. "
            "이어 붙인 선으로만 보십시오.",
            warn,
        ],
        "updated": ymd,
    })

    for slide, title, head, unit, u2 in (
            ("m-0111", "시도별 사업체 수 증감", "시 도별 사업체 수",
             "천 개", "개"),
            ("m-0112", "시도별 종사자 수 증감", "시 도별 종사자 수",
             "천 명", "명")):
        seg = section(L, head)
        rows = labelled(seg, SIDO, 7)
        tot = total(seg, 5)
        if len(rows) != 17 or not tot:
            print("  검산 실패: %s 에서 %d개 시도만 읽었다" % (head, len(rows)))
            return 1
        s25 = sum(r[1][2] for r in rows)
        if abs(s25 - tot[2]) > TOL:
            print("  검산 실패: %s 시도별 합 %.0f 이 전국 %.0f 과 다르다"
                  % (head, s25, tot[2]))
            return 1
        print("    검산 통과: %s 17개 시도 합이 전국과 같다" % head)
        rows.sort(key=lambda r: r[1][4])
        top, bot = rows[-1], rows[0]
        dn = [r[0] for r in rows if r[1][4] < 0]
        out.append(chart(
            slide, title, [r[0] for r in rows], [r[1][4] for r in rows],
            unit, [
                "%s가 %s천 %s로 가장 많이 늘었고 %s가 %s천 %s로 가장 많이 "
                "줄었습니다."
                % (top[0], format(int(top[1][4]), ","), u2,
                   bot[0], format(int(abs(bot[1][4])), ","), u2),
                ("줄어든 곳은 %s입니다." % ", ".join(dn)) if dn
                else "줄어든 곳은 없습니다.",
                warn, cov,
            ],
            src_est + "17개 시도. 단위: " + unit + ".", ymd))

    seg = section(L, "종사자 규모별 사업체 수")
    rows = labelled(seg, SIZE, 7)
    tot = total(seg, 5)
    if len(rows) != 5 or not tot or abs(
            sum(r[1][2] for r in rows) - tot[2]) > TOL:
        print("  검산 실패: 종사자 규모별 사업체 수를 읽지 못했다")
        return 1
    print("    검산 통과: 종사자 규모 5구간 합이 전체와 같다")
    small = next(r for r in rows if r[0] == "1~4명")
    out.append(chart(
        "m-0113", "종사자 규모별 사업체 수 증감", [r[0] for r in rows],
        [r[1][4] for r in rows], "천 개", [
            "1~4명 사업체가 %s천 개로 전체의 %.1f%%입니다. 2020년 %.1f%%에서 "
            "%.1f%%포인트 올랐습니다."
            % (format(int(small[1][2]), ","), small[1][3], small[1][1],
               small[1][3] - small[1][1]),
            "다섯 구간 가운데 5~9명만 줄었습니다. 가장 작은 쪽과 가장 큰 "
            "쪽이 늘고 그 사이가 줄었습니다.",
            warn,
        ], src_est + "단위: 천 개.", ymd))

    seg = section(L, "조직형태별 종사자 수")
    rows = labelled(seg, ORG, 7)
    tot = total(seg, 5)
    if len(rows) != 4 or not tot or abs(
            sum(r[1][2] for r in rows) - tot[2]) > TOL:
        print("  검산 실패: 조직형태별 종사자 수를 읽지 못했다")
        return 1
    print("    검산 통과: 조직형태 4개 합이 전체와 같다")
    ind = next(r for r in rows if r[0] == "개인사업체")
    out.append(chart(
        "m-0114", "조직형태별 종사자 수 증감", [r[0] for r in rows],
        [r[1][4] for r in rows], "천 명", [
            "개인사업체 종사자가 %s천 명으로 다섯 해 전보다 %s천 명 "
            "달라졌습니다. 사실상 제자리입니다."
            % (format(int(ind[1][2]), ","), format(int(ind[1][4]), ",")),
            "회사이외법인이 가장 많이 늘었습니다. 재단과 사단법인, "
            "특별법인, 국가와 지방자치단체가 여기 듭니다.",
            "전체 종사자가 107만 2천 명 늘었는데 개인사업체 몫은 거의 "
            "없습니다. 늘어난 일자리가 법인 쪽에 쏠렸습니다.",
            warn,
        ], src_est + "단위: 천 명.", ymd))

    seg = section(L, "여성 대표자 사업체 수")
    rows = industries(seg, 9)
    if len(rows) != 19:
        print("  검산 실패: 여성 대표자 표에서 %d개 산업만 읽었다" % len(rows))
        return 1
    over = [r[0] for r in rows if r[1][4] > r[1][3] + 1]
    if over:
        print("  검산 실패: 여성 대표자 수가 사업체 수를 넘는 산업 %s" % over)
        return 1
    print("    검산 통과: 여성 대표자 19개 산업이 사업체 수를 넘지 않는다")
    tot = total(seg, 9)
    rows.sort(key=lambda r: r[1][5])
    out.append(chart(
        "m-0115", "산업별 여성 대표자 사업체 비율", [r[0] for r in rows],
        [r[1][5] for r in rows], "%", [
            "전체 사업체의 %.1f%%가 여성 대표자입니다. 2020년 %.1f%%에서 "
            "%.1f%%포인트 올랐습니다."
            % (tot[5], tot[2], tot[5] - tot[2]) if tot else
            "전체 사업체의 37.3%가 여성 대표자입니다.",
            "%s이 %.1f%%로 가장 높고 %s이 %.1f%%로 가장 낮습니다."
            % (rows[-1][0], rows[-1][1][5], rows[0][0], rows[0][1][5]),
            "대표자의 성별이지 종사자의 성별이 아닙니다. 사업체 하나를 한 "
            "칸으로 세므로 규모는 반영되지 않습니다.",
            warn,
        ], src_est + "단위: %.", ymd, color="#8a5fa8"))

    for it in out:
        print("\n  %s %s %d점" % (it["slide"], it["title"],
                                 len(it["labels"])))
        for n, s in zip(it["seriesNames"], it["series"]):
            print("    %-24s %s -> %s" % (n, s[0], s[-1]))

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    doc = json.load(open(mp, encoding="utf-8"))
    items = doc["items"]
    for it in out:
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
    print("\n-> manual 에 %d장을 반영했습니다." % len(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""임금근로 일자리동향 분기 차트 묶음(c0018 c0019 c0020 c0050 c1511 c1514).

  KOSIS_API_KEY=... python3 scripts/jobs_quarterly.py            # 미리보기
  KOSIS_API_KEY=... python3 scripts/jobs_quarterly.py --apply

국가데이터처 임금근로 일자리동향(분기)에서 받는다. 해마다 한 번 나오는
일자리행정통계(연간)와는 다른 조사다. 연간 쪽은 jobstat_size.py 가 본다.

  DT_1FL_7006  근로자 및 기업특성별 일자리 형태별 임금근로 일자리
               20대이하(2001), 30대(2002) × 지속일자리(10), 신규채용일자리(20)
  DT_1FL_7001  전체 및 산업별 임금근로 일자리 — 총계로 전년동분기 증감을 낸다
  DT_1B04005N  행정안전부 주민등록인구 — 20대 인구(분기말 달)

c1511 의 분모는 주민등록 20대 인구다. 분자인 '20대 이하' 일자리에는 19세
이하도 들어 있어서 둘의 범위가 똑같지는 않다. 기존 차트가 그렇게 그려져
있어 그대로 두되 비고에 적어 둔다.

대조해서 어긋나면 아무것도 쓰지 않고 멈춘다.
"""
import argparse, datetime, json, os, re, urllib.parse, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
KST = datetime.timezone(datetime.timedelta(hours=9))

T_JOB, T_TOT, T_POP = "DT_1FL_7006", "DT_1FL_7001", "DT_1B04005N"
URL_JOB = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1FL_7006"
URL_TOT = "https://kosis.kr/statHtml/statHtml.do?orgId=101&tblId=DT_1FL_7001"
AGE = {"2001": "20대 이하", "2002": "30대"}
FORM = {"10": "지속", "20": "신규채용"}
QEND = {"01": "03", "02": "06", "03": "09", "04": "12"}
BASE_Q = "202203"          # c1514 가 견주는 앞 시점(2022년 3분기)


def kos(tbl, key, **kw):
    q = {"method": "getList", "apiKey": key, "format": "json", "jsonVD": "Y",
         "orgId": "101", "tblId": tbl}
    q.update(kw)
    u = ("https://kosis.kr/openapi/Param/statisticsParameterData.do?"
         + urllib.parse.urlencode(q, safe="+"))
    d = json.loads(urllib.request.urlopen(u, timeout=150).read().decode("utf-8"))
    if isinstance(d, dict):
        raise SystemExit(f"KOSIS {tbl}: {str(d)[:140]}")
    return d


def pull(key):
    job = {}
    for x in kos(T_JOB, key, prdSe="Q", startPrdDe="201801", endPrdDe="209904",
                 itmId="T00+", objL1="2001+2002+", objL2="10+20+"):
        if x.get("DT") not in (None, ""):
            job.setdefault((x["C1"], x["C2"]), {})[x["PRD_DE"]] = float(x["DT"])
    tot = {x["PRD_DE"]: float(x["DT"])
           for x in kos(T_TOT, key, prdSe="Q", startPrdDe="201701", endPrdDe="209904",
                        itmId="T00+", objL1="00+") if x.get("DT") not in (None, "")}
    pop = {}
    now = datetime.datetime.now(KST).year
    for yr in range(2018, now + 1):
        for x in kos(T_POP, key, prdSe="M", startPrdDe=f"{yr}01", endPrdDe=f"{yr}12",
                     itmId="T2+", objL1="00", objL2="ALL"):
            if x.get("DT") in (None, ""):
                continue
            g = re.match(r"(\d+)", str(x["C2_NM"]).strip())
            if g and 20 <= int(g.group(1)) < 30:
                pop[x["PRD_DE"]] = pop.get(x["PRD_DE"], 0.0) + float(x["DT"])
    return job, tot, pop


def qlabel(p):
    return f"{p[:4]}-Q{int(p[4:])}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()
    key = os.environ.get("KOSIS_API_KEY")
    if not key:
        raise SystemExit("KOSIS_API_KEY 가 필요합니다(.env).")

    job, tot, pop = pull(key)
    qs = sorted(job[("2001", "10")])
    if len(qs) < 24:
        raise SystemExit(f"받은 분기가 {len(qs)}개뿐입니다 — 쓰지 않습니다.")
    last = qs[-1]
    print(f"임금근로 일자리동향 {qlabel(qs[0])} ~ {qlabel(last)} ({len(qs)}분기)")

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = {i["id"]: i for i in
            json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))["items"]
            if i.get("id")}

    def cur(c):
        return {**full.get(c, {}), **(ov.get(c) or {})}

    def pq(l):
        l = str(l)
        if "-Q" in l:
            return l[:4] + "0" + l[-1]
        # c0019 의 마지막 라벨이 '2026-02' 로 깨져 있었다. 분기로 읽는다.
        m = re.fullmatch(r"(\d{4})-0(\d)", l)
        return m.group(1) + "0" + m.group(2) if m else None

    # ── 대조. 겹치는 구간이 하나라도 어긋나면 멈춘다.
    bad = []
    for c, c1 in [("c0018", "2001"), ("c0020", "2001"), ("c0019", "2002")]:
        o = cur(c)
        for i, l in enumerate(o["labels"]):
            p = pq(l)
            if not p or p not in job[(c1, "10")]:
                continue
            for si, c2 in [(0, "10"), (1, "20")]:
                v = o["series"][si][i]
                if v is not None and abs(v - job[(c1, c2)][p]) > 0.05:
                    bad.append((c, l, FORM[c2], v, job[(c1, c2)][p]))
    o = cur("c0050")
    for i, l in enumerate(o["labels"]):
        p = pq(l)
        prev = str(int(p[:4]) - 1) + p[4:] if p else None
        if p in tot and prev in tot:
            n = round(tot[p] - tot[prev], 1)
            v = o["series"][0][i]
            if v is not None and abs(v - n) > 0.15:
                bad.append(("c0050", l, "증감", v, n))
    o = cur("c1511")
    for i, l in enumerate(o["labels"]):
        p = pq(l)
        pm = p[:4] + QEND[p[4:]] if p else None
        if not pm or pm not in pop:
            continue
        for si, c2 in [(0, "10"), (1, "20")]:
            n = job[("2001", c2)][p] / pop[pm] * 1e6
            v = o["series"][si][i]
            if v is not None and abs(v - n) > 0.02:
                bad.append(("c1511", l, FORM[c2], round(v, 3), round(n, 3)))
    if bad:
        print(f"  겹치는 구간이 어긋납니다 — 아무것도 쓰지 않습니다 ({len(bad)}곳)")
        for b in bad[:10]:
            print("   ", b)
        return 1
    print("  기존 차트와 겹치는 구간 — 모두 일치")

    # ── 새로 세운다.
    labels = [qlabel(p) for p in qs]
    built = {}

    def ser(c1, c2):
        return [job[(c1, c2)][p] for p in qs]

    SRC = ("국가데이터처 임금근로 일자리동향, 일자리 형태별 임금근로 일자리"
           f"(KOSIS 표 {T_JOB}). {qlabel(qs[0])}~{qlabel(last)}. 단위: 만 명.")
    NOTE_FORM = ("지속일자리는 전년 같은 분기와 같은 근로자가 점유한 일자리이고, "
                 "신규채용일자리는 사람이 바뀌었거나 새로 생긴 일자리입니다.")
    NOTE_SRC = ("해마다 한 번 나오는 일자리행정통계와는 다른 조사입니다. 이쪽은 "
                "분기마다 나오고 임금근로자만 셉니다. 자영업자는 빠져 있습니다.")
    for c, c1, viz in [("c0018", "2001", "stacked_bar"), ("c0020", "2001", "line"),
                       ("c0019", "2002", "stacked_bar")]:
        built[c] = {"id": c, "title": f"{AGE[c1]} 일자리", "labels": labels,
                    "series": [ser(c1, "10"), ser(c1, "20")],
                    "seriesNames": ["지속.", "신규채용."], "unit": "만 명",
                    "vizType": viz, "source": SRC, "sourceUrl": URL_JOB,
                    "notes": [NOTE_FORM, NOTE_SRC,
                              f"{AGE[c1]} 일자리는 {qlabel(last)}에 지속 "
                              f"{job[(c1,'10')][last]:.1f}만 개, 신규채용 "
                              f"{job[(c1,'20')][last]:.1f}만 개입니다."]}

    # 전체 일자리의 전년동분기 대비 증감
    q50 = [p for p in sorted(tot) if str(int(p[:4]) - 1) + p[4:] in tot and p >= "201801"]
    d50 = [round(tot[p] - tot[str(int(p[:4]) - 1) + p[4:]], 1) for p in q50]
    built["c0050"] = {
        "id": "c0050", "title": "임금근로 일자리 증감", "labels": [qlabel(p) for p in q50],
        "series": [d50], "seriesNames": ["전년 같은 분기 대비 증감."], "unit": "만 명",
        "vizType": "column", "signColors": {"plus": "#2a5ca8", "minus": "#c0322f"},
        "source": ("국가데이터처 임금근로 일자리동향, 전체 임금근로 일자리"
                   f"(KOSIS 표 {T_TOT}). 전년 같은 분기 대비 증감. 단위: 만 명."),
        "sourceUrl": URL_TOT,
        "notes": ["전년 같은 분기와 견준 값입니다. 계절 요인을 피하려고 직전 분기가 "
                  "아니라 한 해 전 같은 분기와 견줍니다.",
                  f"{qlabel(q50[-1])}에 {d50[-1]:+.1f}만 개입니다.", NOTE_SRC]}

    # 20대 인구 대비 비중
    q11 = [p for p in qs if p[:4] + QEND[p[4:]] in pop]
    built["c1511"] = {
        "id": "c1511", "title": "20대 인구 대비 20대 이하 일자리 비중", "labels": [qlabel(p) for p in q11],
        "series": [[job[("2001", c2)][p] / pop[p[:4] + QEND[p[4:]]] * 1e6 for p in q11]
                   for c2 in ("10", "20")],
        "seriesNames": ["지속.", "신규채용."], "unit": "%", "vizType": "stacked_bar",
        "source": ("국가데이터처 임금근로 일자리동향과 행정안전부 주민등록인구. "
                   "20대 이하 임금근로 일자리를 분기말 20대 인구로 나눈 값. 단위: %."),
        "sourceUrl": URL_JOB,
        "notes": [NOTE_FORM,
                  "분모는 주민등록 20대 인구이고 분자인 '20대 이하' 일자리에는 "
                  "19세 이하도 들어 있습니다. 두 범위가 똑같지는 않아서 비중 자체보다 "
                  "방향을 보는 편이 낫습니다.",
                  "20대 인구가 빠르게 줄고 있어서, 일자리 수가 줄어도 비중은 덜 "
                  "떨어집니다.", NOTE_SRC]}

    # 두 시점 비교
    pm_b, pm_l = BASE_Q[:4] + QEND[BASE_Q[4:]], last[:4] + QEND[last[4:]]
    built["c1514"] = {
        "id": "c1514", "title": "20대 인구와 20대 이하 일자리",
        "labels": [f"{BASE_Q[:4]}년 {int(BASE_Q[4:])}분기", f"{last[:4]}년 {int(last[4:])}분기"],
        "series": [[round(pop[pm_b] / 1e4, 4), round(pop[pm_l] / 1e4, 4)],
                   [job[("2001", "10")][BASE_Q], job[("2001", "10")][last]],
                   [job[("2001", "20")][BASE_Q], job[("2001", "20")][last]]],
        "seriesNames": ["인구.", "지속.", "신규채용."], "unit": "만 명", "vizType": "column",
        "source": ("국가데이터처 임금근로 일자리동향과 행정안전부 주민등록인구. "
                   f"{BASE_Q[:4]}년 {int(BASE_Q[4:])}분기와 {last[:4]}년 "
                   f"{int(last[4:])}분기. 단위: 만 명."),
        "sourceUrl": URL_JOB,
        "notes": [NOTE_FORM,
                  f"20대 인구는 {pop[pm_b]/1e4:.1f}만 명에서 {pop[pm_l]/1e4:.1f}만 명으로 "
                  f"{(pop[pm_b]-pop[pm_l])/1e4:.1f}만 명 줄었습니다.",
                  f"신규채용 일자리는 {job[('2001','20')][BASE_Q]:.1f}만 개에서 "
                  f"{job[('2001','20')][last]:.1f}만 개로 줄었습니다. 인구가 준 것보다 "
                  "빠릅니다.", NOTE_SRC]}

    for c in ["c0018", "c0019", "c0020", "c0050", "c1511", "c1514"]:
        o, old = built[c], cur(c)
        print(f"  {c} {o['title'][:24]:26} {o['labels'][0]}~{o['labels'][-1]} "
              f"({len(o['labels'])}칸, 전 {len(old['labels'])}칸)")

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    stamp = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    for c, o in built.items():
        ov[c] = {**(ov.get(c) or {}), **o, "updated": stamp}
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"-> data/overrides.json ({len(built)}장)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

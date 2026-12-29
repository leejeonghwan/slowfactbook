#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""금융감독원 금융통계정보시스템(FISIS)으로 4대 은행 이자 손익 세 장.

  m-0138 4대 은행 이자수익과 이자비용   합계, 분기
  m-0139 은행별 이자순수익              네 은행, 분기
  m-0140 4대 은행 이자순수익(연간)      네 분기를 더한 값

표는 대분류 A 의 SA029 '부문별 손익(이자부문)'이고 항목은 A 이자순수익,
B 이자수익, C 이자비용이다. 응답의 a 가 그 분기 석 달치이고 b 는 누적이라
a 만 쓴다. 한 번에 40분기까지만 주므로 끊어서 받는다.

'4대 은행'은 국민과 신한, 우리, 하나 넷이다. 옛 c0665 의 '시중은행'은
어느 은행을 더한 것인지 재현되지 않았다. 2025년 1분기는 넷에 카카오뱅크를
더한 값과 0.04% 안에서 맞는데 2024년 2분기는 4.7% 어긋났고, 마지막 두
분기가 서로 뒤바뀐 것으로 보였다. 그래서 범위를 못 박고 새로 세운다.

FISIS 는 DART 보다 늦다. c1839(DART 개별)가 2026년 3분기를 들고 있어도
여기는 2분기까지만 나온다. 기준이 달라 두 계열을 섞으면 안 된다.

검산은 다섯 가지다. 네 은행이 같은 분기를 가져야 하고, 분기가 끊기지
않아야 하고, 이자순수익이 이자수익에서 이자비용을 뺀 값과 100억 원 안에서
맞아야 하고, 이자비용이 이자수익을 넘지 않아야 하고, 옛 c1840 과 겹치는
구간이 맞아야 한다(같은 출처라 맞아야 정상이다).
"""
import argparse
import datetime
import json
import os
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "fisis")
KST = datetime.timezone(datetime.timedelta(hours=9))

API = "https://fisis.fss.or.kr/openapi/statisticsInfoSearch.json"
HOME = "https://fisis.fss.or.kr/"
LRG, LIST = "A", "SA029"
ACC = {"A": "순", "B": "수익", "C": "비용"}
BANKS = [("국민은행", "0010927"), ("신한은행", "0011625"),
         ("우리은행", "0010001"), ("하나은행", "0013909")]
COLS = ["#2a5ca8", "#c0322f", "#6a8f3c", "#e8820c"]
FIRST = "200803"
CHUNK = 40                      # 한 번에 받을 수 있는 분기 수


def key():
    k = os.environ.get("FISIS_API_KEY")
    if not k:
        raise SystemExit("FISIS_API_KEY 가 없다. .env 를 읽고 다시 돌려라")
    return k


def qlabel(mm):
    return "%s-Q%d" % (mm[:4], (int(mm[4:6]) + 2) // 3)


def months(start, end):
    y, m = int(start[:4]), int(start[4:6])
    out = []
    while "%04d%02d" % (y, m) <= end:
        out.append("%04d%02d" % (y, m))
        m += 3
        if m > 12:
            m = 3
            y += 1
    return out


def fetch(cd, acc, s, e):
    os.makedirs(CACHE, exist_ok=True)
    p = os.path.join(CACHE, "%s_%s_%s_%s.json" % (cd, acc, s, e))
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    q = {"lang": "kr", "auth": key(), "lrgDiv": LRG, "listNo": LIST,
         "term": "Q", "financeCd": cd, "accountCd": acc,
         "startBaseMm": s, "endBaseMm": e}
    with urllib.request.urlopen(API + "?" + urllib.parse.urlencode(q),
                                timeout=120) as fh:
        d = json.loads(fh.read().decode("utf-8"))
    r = d.get("result", {})
    if r.get("err_cd") != "000":
        raise SystemExit("FISIS 오류 %s %s" % (r.get("err_cd"),
                                             r.get("err_msg")))
    out = {x["base_month"]: float(x["a"]) / 1e12
           for x in (r.get("list") or []) if x.get("a") not in (None, "")}
    # 끝 구간은 아직 안 나온 분기가 있어 캐시에 넣지 않는다
    if e < datetime.datetime.now(KST).strftime("%Y%m"):
        json.dump(out, open(p, "w", encoding="utf-8"))
    time.sleep(0.25)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    now = datetime.datetime.now(KST)
    endmm = "%04d%02d" % (now.year, ((now.month - 1) // 3) * 3 or 12)

    data = {}
    for nm, cd in BANKS:
        for acc in ACC:
            got = {}
            mm = months(FIRST, endmm)
            for i in range(0, len(mm), CHUNK):
                part = mm[i:i + CHUNK]
                got.update(fetch(cd, acc, part[0], part[-1]))
            data[(nm, acc)] = got
        print("  %s: %d분기" % (nm, len(data[(nm, 'A')])))

    common = sorted(set.intersection(*[set(data[(nm, acc)])
                                       for nm, _cd in BANKS
                                       for acc in ACC]))
    if len(common) < 40:
        print("  검산 실패: 네 은행 세 항목이 함께 있는 분기가 %d개뿐이다"
              % len(common))
        return 1
    want = months(common[0], common[-1])
    if common != want:
        print("  검산 실패: 분기가 끊긴 자리 %s"
              % [q for q in want if q not in common][:4])
        return 1
    print("    검산 통과: 네 은행이 %s~%s %d분기를 함께 가진다"
          % (qlabel(common[0]), qlabel(common[-1]), len(common)))

    tot = {acc: [sum(data[(nm, acc)][m] for nm, _c in BANKS)
                 for m in common] for acc in ACC}
    off = [(qlabel(m), round(tot["A"][i] - (tot["B"][i] - tot["C"][i]), 4))
           for i, m in enumerate(common)
           if abs(tot["A"][i] - (tot["B"][i] - tot["C"][i])) > 0.01]
    if off:
        print("  검산 실패: 순수익이 수익에서 비용을 뺀 값과 다른 분기 %s"
              % off[:3])
        return 1
    print("    검산 통과: 모든 분기에서 이자순수익 = 이자수익 - 이자비용")
    bad = [qlabel(m) for i, m in enumerate(common) if tot["C"][i] > tot["B"][i]]
    if bad:
        print("  검산 실패: 이자비용이 이자수익을 넘는 분기 %s" % bad[:3])
        return 1
    print("    검산 통과: 이자비용이 이자수익을 넘는 분기가 없다")

    # 옛 c1840 과 대조한다. 같은 출처라 맞아야 한다.
    full = json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))
    ov = json.load(open(os.path.join(DATA, "overrides.json"),
                        encoding="utf-8"))
    base = {i["id"]: i for i in full["items"] if i.get("id")}
    old = {**base.get("c1840", {}), **(ov.get("c1840") or {})}
    hit = miss = 0
    if old.get("labels"):
        ol = [str(x) for x in old["labels"]]
        for i, m in enumerate(common):
            q = qlabel(m)
            if q not in ol:
                continue
            j = ol.index(q)
            for k, (nm, _c) in enumerate(BANKS):
                v = old["series"][k][j]
                if v is None:
                    continue
                if abs(v - data[(nm, "A")][m]) <= 0.005:
                    hit += 1
                else:
                    miss += 1
    if hit + miss:
        rate = hit / (hit + miss) * 100
        if rate < 95:
            print("  검산 실패: 옛 c1840 과 겹치는 %d칸 가운데 %.0f%%만 "
                  "같다" % (hit + miss, rate))
            return 1
        print("    검산 통과: 옛 c1840 과 겹치는 %d칸 가운데 %.0f%%가 같다"
              % (hit + miss, rate))

    lab = [qlabel(m) for m in common]
    src = ("금융감독원 금융통계정보시스템(FISIS), 부문별 손익(이자부문). "
           "국민은행과 신한은행, 우리은행, 하나은행 네 곳의 은행계정. ")
    lag = ("FISIS 는 전자공시보다 늦게 올라옵니다. 함께 있는 DART 기준 "
           "차트가 한 분기 앞설 수 있고, 두 자료는 기준이 달라 이어 붙이면 "
           "안 됩니다.")
    out = [{
        "slide": "m-0138", "category": "금융",
        "title": "4대 은행 이자수익과 이자비용",
        "labels": lab,
        "series": [tot["B"], tot["C"], tot["A"]],
        "seriesNames": ["이자수익.", "이자비용.", "이자순수익."],
        "seriesColors": ["#9a9a9a", "#c0322f", "#2a5ca8"],
        "unit": "조 원", "vizType": "line", "yMin": 0,
        "source": src + "분기별. 단위: 조 원.", "sourceUrl": HOME,
        "notes": [
            "%s 이자수익 %.1f조 원, 이자비용 %.1f조 원, 남은 이자순수익이 "
            "%.1f조 원입니다."
            % (lab[-1], tot["B"][-1], tot["C"][-1], tot["A"][-1]),
            "금리가 오르면 이자수익과 이자비용이 함께 부풉니다. 은행이 번 "
            "돈은 둘의 차이인 이자순수익입니다.",
            "네 은행만 더한 값입니다. 다른 시중은행과 지방은행, 인터넷은행은 "
            "들어가지 않았습니다.",
            lag,
        ],
        "updated": ymd,
    }, {
        "slide": "m-0139", "category": "금융",
        "title": "은행별 이자순수익",
        "labels": lab,
        "series": [[data[(nm, "A")][m] for m in common] for nm, _c in BANKS],
        "seriesNames": [nm + "." for nm, _c in BANKS],
        "seriesColors": COLS,
        "unit": "조 원", "vizType": "line", "yMin": 0,
        "source": src + "분기별 이자순수익. 단위: 조 원.", "sourceUrl": HOME,
        "notes": [
            "%s 기준으로 %s입니다."
            % (lab[-1], ", ".join(
                "%s %.2f조" % (nm, data[(nm, "A")][common[-1]])
                for nm, _c in BANKS)),
            "은행계정 기준이라 지주회사 실적과 다릅니다.",
            lag,
        ],
        "updated": ymd,
    }]

    yrs = {}
    for i, m in enumerate(common):
        yrs.setdefault(m[:4], []).append(tot["A"][i])
    fy = [y for y in sorted(yrs) if len(yrs[y]) == 4]
    out.append({
        "slide": "m-0140", "category": "금융",
        "title": "4대 은행 이자순수익(연간)",
        "labels": fy, "series": [[round(sum(yrs[y]), 2) for y in fy]],
        "seriesNames": ["이자순수익."], "seriesColors": ["#2a5ca8"],
        "unit": "조 원", "vizType": "column", "yMin": 0,
        "source": src + "네 분기를 더한 값. 단위: 조 원.", "sourceUrl": HOME,
        "notes": [
            "%s년 %.1f조 원입니다. %s년 %.1f조 원에서 %.1f배가 됐습니다."
            % (fy[-1], sum(yrs[fy[-1]]), fy[0], sum(yrs[fy[0]]),
               sum(yrs[fy[-1]]) / sum(yrs[fy[0]])),
            "네 분기가 다 모인 해만 그렸습니다. 올해는 아직 들어 있지 "
            "않습니다.",
            "네 은행만 더한 값입니다.",
            lag,
        ],
        "updated": ymd,
    })

    for it in out:
        print("\n  %s %s %d점" % (it["slide"], it["title"],
                                 len(it["labels"])))
        for n, s in zip(it["seriesNames"], it["series"]):
            print("    %-12s %.2f -> %.2f" % (n, s[0], s[-1]))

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

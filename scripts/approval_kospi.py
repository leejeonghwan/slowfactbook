#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""대통령 지지율과 코스피 지수(c2075).

  python3 scripts/approval_kospi.py            # 미리보기
  python3 scripts/approval_kospi.py --apply

지지율은 리얼미터 주간집계다. realmeter_weekly.py 가 받아 둔 캐시
(.cache/poll/realmeter_weeks.json)를 그대로 읽는다. 그래서 이 스크립트는
realmeter_weekly.py 다음에 돌려야 한다.

지수는 야후 파이낸스의 코스피(^KS11) 일별 종가다.

가로축은 리얼미터 발행일(매주 월요일)이다. 조사는 그 직전 주에 이뤄진다.
캐시에는 발행일이 없고 '몇 년 몇 월 몇 주차' 만 있어서, 차트에 이미 들어
있는 마지막 날짜에 이레씩 더해 가며 붙인다. 캐시가 한 주라도 빠지면
날짜가 밀리므로, 붙이기 전에 차트 끝 여섯 주가 캐시의 연속한 여섯 주와
한 번만 맞는지를 본다. 맞는 자리가 없거나 둘 이상이면 멈춘다.

대조해서 어긋나면 아무것도 쓰지 않고 멈춘다.
"""
import argparse, datetime, json, os, subprocess, time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "poll", "realmeter_weeks.json")
KST = datetime.timezone(datetime.timedelta(hours=9))

CID = "c2075"
YF = ("https://query1.finance.yahoo.com/v8/finance/chart/%5EKS11"
      "?period1={p1}&period2={p2}&interval=1d")
URL = "https://finance.yahoo.com/quote/%5EKS11/"
ANCHOR = 6          # 차트 끝에서 이만큼을 캐시와 맞춰 본다


def kospi(tries=3):
    """{날짜: 종가}. 2025년 6월부터 오늘까지."""
    p1 = int(datetime.datetime(2025, 6, 1, tzinfo=KST).timestamp())
    p2 = int(datetime.datetime.now(KST).timestamp()) + 86400
    last = None
    for i in range(tries):
        try:
            r = subprocess.run(
                ["curl", "-sS", "--max-time", "120", "-H",
                 "User-Agent: Mozilla/5.0", YF.format(p1=p1, p2=p2)],
                capture_output=True, text=True, timeout=150)
            d = json.loads(r.stdout)["chart"]["result"][0]
            out = {}
            for t, c in zip(d["timestamp"], d["indicators"]["quote"][0]["close"]):
                if c is None:
                    continue
                out[datetime.datetime.fromtimestamp(t, KST).strftime("%Y-%m-%d")] = \
                    round(float(c), 2)
            if len(out) < 200:
                raise RuntimeError(f"{len(out)}일뿐이다")
            return out
        except Exception as e:                       # noqa: BLE001
            last = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f"코스피를 받지 못했다: {last}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    if not os.path.exists(CACHE):
        raise SystemExit("리얼미터 캐시가 없습니다. 먼저 realmeter_weekly.py 를 돌리세요.")
    cache = json.load(open(CACHE, encoding="utf-8"))
    weeks = sorted((v for v in cache.values() if isinstance(v, dict) and "week" in v),
                   key=lambda v: tuple(v["week"]))
    app = [round(float(w["approve"]), 1) for w in weeks]
    wk = [tuple(w["week"]) for w in weeks]
    print(f"리얼미터 캐시 {len(weeks)}주 — {wk[0]} ~ {wk[-1]}")

    px = kospi()
    pxd = sorted(px)
    print(f"코스피 {pxd[0]} ~ {pxd[-1]} ({len(px)}일)")

    ovp = os.path.join(DATA, "overrides.json")
    ov = json.load(open(ovp, encoding="utf-8"))
    full = {i["id"]: i for i in
            json.load(open(os.path.join(DATA, "full.json"), encoding="utf-8"))["items"]
            if i.get("id")}
    cur = {**full.get(CID, {}), **(ov.get(CID) or {})}
    labels = [str(x) for x in cur["labels"]]
    s_app = list(cur["series"][0])
    s_px = list(cur["series"][1])

    # 검산 1. 코스피가 야후 종가와 맞아야 한다.
    bad = [(labels[i], s_px[i], px[labels[i]]) for i in range(len(labels))
           if s_px[i] is not None and labels[i] in px
           and abs(s_px[i] - px[labels[i]]) > 1.0]
    if bad:
        print(f"  코스피가 어긋납니다 — 아무것도 쓰지 않습니다 ({len(bad)}곳)")
        for b in bad[:8]:
            print("   ", b)
        return 1
    n_px = sum(1 for i in range(len(labels))
               if s_px[i] is not None and labels[i] in px)
    print(f"  코스피 대조 — {n_px}개 일치")

    # 검산 2. 차트 끝 여섯 주가 캐시의 연속한 여섯 주와 한 번만 맞아야 한다.
    tail = [round(v, 1) for v in s_app[-ANCHOR:]]
    hits = [i for i in range(len(app) - ANCHOR + 1) if app[i:i + ANCHOR] == tail]
    if len(hits) != 1:
        print(f"  차트 끝 {ANCHOR}주 {tail} 가 캐시와 {len(hits)}번 맞습니다 "
              "— 자리를 정할 수 없어 멈춥니다.")
        return 1
    pos = hits[0] + ANCHOR - 1          # 차트 마지막 점에 해당하는 캐시 자리
    print(f"  차트 끝 {ANCHOR}주가 캐시 {wk[hits[0]]} ~ {wk[pos]} 와 한 번만 맞음")

    new = list(range(pos + 1, len(app)))
    if not new:
        print(f"  이미 최신입니다 ({labels[-1]}, {len(labels)}점)")
        return 0

    # 장이 끝나지 않았으면 그날 값은 종가가 아니다. 다음 주에 붙인다.
    now = datetime.datetime.now(KST)
    cutoff = now.date() if now.hour * 60 + now.minute >= 15 * 60 + 40 else \
        now.date() - datetime.timedelta(days=1)

    day = datetime.date.fromisoformat(labels[-1])
    added = []
    for i in new:
        day += datetime.timedelta(days=7)
        s = day.isoformat()
        if day.weekday() != 0:
            print(f"  {s} 가 월요일이 아닙니다 — 여기서 멈춥니다.")
            break
        if day > cutoff:
            print(f"  {s} 는 아직 장이 끝나지 않았습니다 — 다음에 붙입니다.")
            break
        # 종가가 없는 날. 사흘 안이면 아직 안 올라온 것으로 보고 멈춘다.
        # 한 번 빈 칸으로 넣으면 다음 실행에서 되메우지 않아 구멍이 남는다.
        # 사흘이 지나도 없으면 휴장으로 보고 빈 칸으로 넣는다.
        if px.get(s) is None and (now.date() - day).days < 3:
            print(f"  {s} 종가가 아직 없습니다 — 다음에 붙입니다.")
            break
        if px.get(s) is None:
            print(f"  {s} 는 휴장으로 보고 지수를 비웁니다.")
        labels.append(s)
        s_app.append(app[i])
        s_px.append(px.get(s))
        added.append((s, wk[i], app[i], px.get(s)))
    if not added:
        return 1
    for s, w, a, p in added:
        print(f"  + {s} ({w[0]}년 {w[1]}월 {w[2]}주) 지지율 {a} / 코스피 "
              + (f"{p:,.2f}" if p else "휴장"))

    if not args.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    o = ov.setdefault(CID, {})
    o["id"] = CID
    o["labels"] = labels
    o["series"] = [s_app, s_px]
    o["source"] = ("리얼미터 주간집계와 코스피(야후 파이낸스 ^KS11). 가로축은 "
                   "리얼미터 발행일(매주 월요일)이고, 조사는 그 직전 주에 "
                   "이뤄집니다. 지수는 발행일 종가입니다. 왼쪽 축은 지지율(%), "
                   "오른쪽 축은 코스피 지수.")
    o["sourceUrl"] = URL
    o["notes"] = [
        "두 선을 겹쳐 그렸을 뿐이고, 어느 쪽이 어느 쪽을 움직였다는 뜻은 "
        "아닙니다. 주가와 지지율은 같은 바깥 사정에 함께 반응하기도 합니다.",
        "지지율 조사는 발행일 직전 주에 이뤄집니다. 그래서 같은 날짜에 찍힌 "
        "두 값은 시점이 며칠 어긋나 있습니다.",
        "발행일이 휴장일이면 지수가 비어 있습니다.",
        f"마지막은 {labels[-1]} 기준으로 지지율 {s_app[-1]}%, 코스피 "
        + (f"{s_px[-1]:,.2f}" if s_px[-1] else "휴장") + " 입니다.",
    ]
    o["updated"] = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")
    with open(ovp, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    print(f"-> data/overrides.json ({len(labels)}점)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""한국갤럽 조사 접촉률과 응답률(c2241).

  python3 scripts/gallup_response.py            # 미리보기
  python3 scripts/gallup_response.py --apply

출처.
  한국갤럽 데일리 오피니언 각 호 첫 쪽의 조사 개요에 두 줄이 적혀 있다.
    - 접촉률: 39.4%(전체 투입 유효 번호 대비 통화 연결)
    - 응답률: 12.0%(총통화 8,371명 중 1,004명 응답 완료)
  gallup_weekly.py 가 받아 .cache/gallup 에 쟁여 둔 PDF 를 읽기만 한다.
  새 호가 들어오면 다음 실행에서 저절로 늘어난다. 워크플로에서
  gallup_weekly.py 뒤에 둬야 한다.

옛 계열의 정체.
  고치기 전 c2241 은 계열 이름이 '총접촉률'이고 값이 5~7% 였다. 접촉률
  (40% 안팎)도 응답률(10~16%)도 아니어서 무엇인지 알 수 없었는데, 둘을
  곱하면 맞는다. 620호 6.17, 621호 6.52, 622호 6.67 이 옛 차트의 끝
  세 값과 소수점까지 같다. 전체 투입 번호 가운데 끝까지 응답한 사람의
  비율이다. 그 값을 셋째 계열로 남겨 옛 차트와 이어 읽을 수 있게 했다.

기간이 짧아진 까닭.
  옛 계열은 79주였지만 라벨이 '07-20' 처럼 월과 일뿐이라 어느 해인지
  알 수 없었다. 끝 네 점만 캐시에 있는 호와 맞출 수 있었고 앞의 75점은
  어느 호인지 가릴 수 없었다. 추측으로 연도를 붙이느니 캐시가 덮는
  구간만 정확히 세웠다. 그만큼 짧아진다.
"""
import argparse
import datetime
import glob
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "gallup")
KST = datetime.timezone(datetime.timedelta(hours=9))

CID = "c2241"
URL = "https://www.gallup.co.kr/gallupdb/report.asp"
FNAME = re.compile(r"GallupKoreaDailyOpinion_(\d+)\((\d{8})\)")
CON = re.compile(r"접촉률:\s*([\d.]+)%")
RES = re.compile(r"응답률:\s*([\d.]+)%")
# 옛 차트 끝 네 값으로 확인한 못. (호, 접촉률, 응답률)
PINS = [("620", 41.7, 14.8), ("621", 39.5, 16.5), ("622", 40.7, 16.4)]


def pdftext(path):
    with tempfile.TemporaryDirectory() as d:
        t = os.path.join(d, "a.txt")
        subprocess.run(["pdftotext", "-layout", path, t],
                       capture_output=True, timeout=90)
        return open(t, encoding="utf-8", errors="replace").read() \
            if os.path.exists(t) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d %H:%M")

    rows = {}
    skip = 0
    for f in sorted(glob.glob(os.path.join(
            CACHE, "GallupKoreaDailyOpinion_[0-9]*.pdf"))):
        m = FNAME.search(os.path.basename(f))
        if not m:
            continue
        t = pdftext(f)
        if not t:
            continue
        c, r = CON.search(t), RES.search(t)
        if not c or not r:
            skip += 1
            continue
        rows[int(m.group(1))] = (m.group(2), float(c.group(1)),
                                 float(r.group(1)))
    nos = sorted(rows)
    if len(nos) < 30:
        print(f"  검산 실패: 읽은 호가 {len(nos)}개뿐이다")
        return 1
    print(f"    읽음: {len(nos)}개 호 {nos[0]}~{nos[-1]}"
          + (f" (두 줄을 못 찾은 호 {skip}개)" if skip else ""))

    # ---- 검산 1. 못이 맞는가 ------------------------------------
    bad = []
    for no, con, res in PINS:
        got = rows.get(int(no))
        if not got or abs(got[1] - con) > 0.05 or abs(got[2] - res) > 0.05:
            bad.append((no, con, res, got))
    if bad:
        print(f"  검산 실패: 알려진 호의 값이 다르다 {bad}")
        return 1
    print(f"    검산 통과: 못 {len(PINS)}개가 모두 맞는다")

    # ---- 검산 2. 값의 범위 --------------------------------------
    oob = [(no, rows[no]) for no in nos
           if not (10 <= rows[no][1] <= 80 and 3 <= rows[no][2] <= 40)]
    if oob:
        print(f"  검산 실패: 접촉률이나 응답률이 범위 밖이다 {oob[:3]}")
        return 1
    print("    검산 통과: 접촉률 10~80%, 응답률 3~40% 안")

    # ---- 검산 3. 옛 차트 끝값과 곱이 맞는가 ----------------------
    fp = os.path.join(DATA, "full.json")
    hit = 0
    if os.path.exists(fp):
        items = json.load(open(fp, encoding="utf-8"))
        items = items if isinstance(items, list) else items.get("items", [])
        for it in items:
            if it.get("id") != CID:
                continue
            os_ = (it.get("series") or [[]])[0]
            tail = [x for x in os_ if x is not None][-4:]
            got = [round(rows[n][1] * rows[n][2] / 100, 2)
                   for n in nos[:3]]
            hit = sum(1 for x in got if any(abs(x - y) < 0.02 for y in tail))
            print(f"    옛 차트 대조: 캐시 앞 세 호의 곱 {got} 가 옛 "
                  f"끝 네 값 {[round(x, 2) for x in tail]} 안에 "
                  f"{hit}개 들어 있다")
            break
    if hit < 2:
        print("  검산 실패: 옛 차트와 이어지는 값을 찾지 못했다")
        return 1

    lab = [f"{rows[n][0][2:4]}.{rows[n][0][4:6]}.{rows[n][0][6:]}"
           for n in nos]
    con = [rows[n][1] for n in nos]
    res = [rows[n][2] for n in nos]
    tot = [round(rows[n][1] * rows[n][2] / 100, 2) for n in nos]
    rhi = nos[res.index(max(res))]
    rlo = nos[res.index(min(res))]

    it = {
        "id": CID, "category": "정치",
        "title": "한국갤럽 조사 접촉률과 응답률",
        "labels": lab, "series": [con, res, tot],
        "seriesNames": ["접촉률.", "응답률.", "총접촉률."],
        "seriesColors": ["#9a9a9a", "#2a5ca8", "#c0322f"],
        "unit": "%", "vizType": "line",
        "source": (f"한국갤럽 데일리 오피니언 각 호의 조사 개요. "
                   f"{nos[0]}호({lab[0]})~{nos[-1]}호({lab[-1]}), "
                   f"{len(nos)}개 호. 단위: %."),
        "sourceUrl": URL,
        "notes": [
            f"{nos[-1]}호({lab[-1]}) 기준으로 접촉률 {con[-1]}%, 응답률 "
            f"{res[-1]}% 입니다. 둘을 곱한 총접촉률은 {tot[-1]}% 로, "
            f"전화를 건 번호 100개 가운데 끝까지 답한 사람이 "
            f"{tot[-1]}명이라는 뜻입니다.",
            f"응답률은 {rhi}호의 {max(res)}% 가 가장 높고 {rlo}호의 "
            f"{min(res)}% 가 가장 낮습니다. 접촉률은 {min(con)}~"
            f"{max(con)}% 사이에서 움직였습니다.",
            "접촉률은 전체 투입 유효 번호 가운데 통화가 연결된 비율이고 "
            "응답률은 통화한 사람 가운데 조사를 끝까지 마친 비율입니다. "
            "접촉률은 크게 변하지 않는데 응답률이 내려가면 조사가 "
            "어려워지고 있다는 뜻입니다.",
            "총접촉률은 갤럽이 따로 내는 수치가 아니라 접촉률과 응답률을 "
            "곱한 값입니다. 고치기 전 이 차트가 담고 있던 계열이 바로 "
            "이것이었습니다.",
            "전에는 라벨이 '07-20' 처럼 월과 일뿐이어서 어느 해인지 알 "
            "수 없었고 2025년 5월에서 멈춰 있었습니다. 앞 구간은 어느 "
            "호인지 가릴 수 없어 되살리지 않았습니다. 그만큼 기간이 "
            "짧아졌습니다.",
            "응답률이 낮다고 조사가 틀린 것은 아닙니다. 다만 응답하는 "
            "사람과 하지 않는 사람이 체계적으로 다르면 가중치로도 "
            "메우기 어려운 치우침이 생깁니다.",
        ],
        "updated": ymd,
    }

    print(f"\n  {CID} {it['title']} {len(lab)}점 {lab[0]}~{lab[-1]}")
    for n, s in zip(it["seriesNames"], it["series"]):
        print(f"    {n:10s} {s[0]:>6} -> {s[-1]:>6}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/overrides.json 에 씁니다)")
        return 0

    op = os.path.join(DATA, "overrides.json")
    ov = json.load(open(op, encoding="utf-8"))
    prev = ov.get(CID, {})
    keep = {k: prev[k] for k in ("slide",) if k in prev}
    ov[CID] = {**it, **keep}
    with open(op, "w", encoding="utf-8") as fh:
        json.dump(ov, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(op, encoding="utf-8"))
    print(f"-> data/overrides.json 에 {CID} 를 반영했습니다.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

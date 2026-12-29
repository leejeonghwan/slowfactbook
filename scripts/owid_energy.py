#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Our World in Data 에너지 데이터로 그리는 네 장(m-0052 ~ m-0055).

  python3 scripts/owid_energy.py            # 미리보기
  python3 scripts/owid_energy.py --apply

무엇을 담나.
  OWID 가 엠버(Ember)와 에너지연구소(Energy Institute)의 자료를 하나로
  이어 붙인 owid-energy-data.csv 를 읽는다. 엠버만 쓰면 2000년부터지만
  두 자료를 이으면 1985년, 1차 에너지는 1965년까지 거슬러 올라간다.
  엠버 자료로 그린 차트(c2507 ~ c2519)가 보지 못하는 긴 구간이다.

네 장.
  m-0052 세계 발전량 중 발전원별 비중(1985~2025). 누적 그림이다. 화석이
         40년째 60% 안팎에서 꿈쩍하지 않는 것과, 원전이 내려앉은 자리를
         태양광과 풍력이 채우는 것을 한 화면에서 본다.
  m-0053 1차 에너지 중 화석연료 비중(1965~2024). 전기만 보면 재생이
         자라는 듯하지만 난방과 수송까지 더한 전체 에너지로 보면 화석이
         여전히 80%를 넘는다. 전기 차트와 짝을 지어 봐야 할 숫자다.
  m-0054 1인당 전력 소비(1985~2025). 한국은 1980년대 세계 평균 아래였고
         지금은 세 배를 넘는다.
  m-0055 전력 1kWh 당 온실가스 배출(2000~2025).

띠의 색.
  발전원 색은 ember_stack.py 의 나라별 누적 차트와 맞췄다. 같은 발전원은
  어느 차트에서든 같은 색이어야 나라끼리, 세계와 한 나라끼리 견줄 수 있다.
  나라 색은 한국 파랑, 세계 회색으로 c2508 과 맞췄다.

'바이오 등' 칸.
  OWID 의 other_renewables_share_elec 는 바이오에너지와 지열, 조력을
  합친 값이다. 그런데 2000년 이전에는 바이오가 빠져 있다. 그래서 이 칸은
  열을 그대로 쓰지 않고 100에서 나머지 일곱 칸을 뺀 잔차로 구했다.
  2000년 이후로는 잔차와 열의 값이 소수점 둘째 자리까지 같은 것을
  확인했고, 그 이전 구간은 잔차가 조금 크다. 이렇게 해야 해마다 여덟 칸의
  합이 정확히 100이 된다.
"""
import argparse
import csv
import datetime
import io
import json
import os
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
CACHE = os.path.join(ROOT, ".cache", "owid")
KST = datetime.timezone(datetime.timedelta(hours=9))

CSV_URL = ("https://raw.githubusercontent.com/owid/energy-data/master/"
           "owid-energy-data.csv")
HOME = "https://github.com/owid/energy-data"

# (칸 이름, OWID 열, 색). 아래부터 쌓인다. 색은 ember_stack.py 와 같다.
BANDS = [
    ("석탄", "coal_share_elec", "#5f5f5f"),
    ("석유", "oil_share_elec", "#8a8a8a"),
    ("가스", "gas_share_elec", "#c87d3f"),
    ("원전", "nuclear_share_elec", "#8a6fb0"),
    ("수력", "hydro_share_elec", "#2f7d8f"),
    ("바이오 등", None, "#7a9a4a"),          # 잔차로 구한다
    ("풍력", "wind_share_elec", "#2a5ca8"),
    ("태양광", "solar_share_elec", "#e0a63c"),
]
KO, SE = "#2a5ca8", "#9a9a9a"               # 한국, 세계


def get(url, timeout=300):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def load(fetch):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, "owid-energy-data.csv")
    if fetch or not os.path.exists(path):
        raw = get(CSV_URL)
        with open(path, "wb") as fh:
            fh.write(raw)
    out = {}
    with open(path, encoding="utf-8") as fh:
        for d in csv.DictReader(fh):
            if d["country"] in ("World", "South Korea"):
                out.setdefault(d["country"], {})[int(d["year"])] = d
    return out


def num(rows, land, col, y):
    v = rows.get(land, {}).get(y, {}).get(col, "")
    return float(v) if v not in ("", None) else None


def span(rows, col):
    """두 나라 모두 값이 있는 연속 구간."""
    ys = [y for y in sorted(rows["World"])
          if num(rows, "World", col, y) is not None
          and num(rows, "South Korea", col, y) is not None]
    return ys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--fetch", action="store_true", help="CSV 를 새로 받는다")
    a = ap.parse_args()

    rows = load(a.fetch)
    ymd = datetime.datetime.now(KST).strftime("%Y-%m-%d")
    out = []

    # ---------------- m-0052 세계 발전원별 비중 누적 ----------------
    yrs = [y for y in sorted(rows["World"])
           if y >= 1985 and num(rows, "World", "coal_share_elec", y) is not None]
    known = [b for b in BANDS if b[1]]
    ser, gap = [], []
    for nm, col, _ in BANDS:
        if col:
            ser.append([round(num(rows, "World", col, y) or 0.0, 2) for y in yrs])
        else:
            ser.append(None)
    rest = BANDS.index(("바이오 등", None, "#7a9a4a"))
    ser[rest] = []
    for i, y in enumerate(yrs):
        s = sum(ser[j][i] for j in range(len(BANDS)) if j != rest)
        r = round(100.0 - s, 2)
        ser[rest].append(r)
        col = num(rows, "World", "other_renewables_share_elec", y)
        if col is not None:
            gap.append((y, round(r - col, 2)))
    if min(ser[rest]) < 0:
        print(f"  검산 실패: 잔차가 음수인 해가 있다 {min(ser[rest])}")
        return 1
    bad = [(y, round(sum(ser[j][i] for j in range(len(BANDS))), 2))
           for i, y in enumerate(yrs)
           if abs(sum(ser[j][i] for j in range(len(BANDS))) - 100) > 0.01]
    if bad:
        print(f"  검산 실패: 여덟 칸의 합이 100이 아닌 해 {bad[:4]}")
        return 1
    print(f"    검산 통과: {yrs[0]}~{yrs[-1]}년 {len(yrs)}해 모두 "
          f"여덟 칸의 합이 100이다")
    late = [g for g in gap if g[0] >= 2000]
    if max(abs(v) for _, v in late) > 0.01:
        print(f"  검산 실패: 2000년 이후 잔차와 기타재생 열이 다르다 "
              f"{[g for g in late if abs(g[1]) > 0.01][:4]}")
        return 1
    print(f"    검산 통과: 2000년 이후 {len(late)}해 모두 잔차가 "
          f"other_renewables 열과 소수점 둘째 자리까지 같다")

    idx = {nm: i for i, (nm, _, _) in enumerate(BANDS)}
    fos = [ser[idx["석탄"]][i] + ser[idx["석유"]][i] + ser[idx["가스"]][i]
           for i in range(len(yrs))]
    sw = [ser[idx["태양광"]][i] + ser[idx["풍력"]][i] for i in range(len(yrs))]
    nuc = ser[idx["원전"]]
    nhi = max(range(len(yrs)), key=lambda i: nuc[i])
    fhi = max(range(len(yrs)), key=lambda i: fos[i])
    out.append({
        "slide": "m-0052", "category": "기후와 에너지",
        "title": "세계 발전량 중 발전원별 비중",
        "labels": [str(y) for y in yrs], "series": ser,
        "seriesNames": [nm + "." for nm, _, _ in BANDS],
        "seriesColors": [c for _, _, c in BANDS],
        "unit": "%", "vizType": "area", "yMin": 0, "yMax": 100,
        "source": (f"Our World in Data(엠버와 에너지연구소 자료 가공), "
                   f"세계 발전량 가운데 발전원별 비중. "
                   f"{yrs[0]}~{yrs[-1]}년. 단위: %."),
        "sourceUrl": HOME,
        "notes": [
            f"{yrs[-1]}년 세계 발전량에서 석탄이 {ser[idx['석탄']][-1]:.1f}%, "
            f"가스가 {ser[idx['가스']][-1]:.1f}%, 석유가 "
            f"{ser[idx['석유']][-1]:.1f}% 입니다. 셋을 더한 화석연료가 "
            f"{fos[-1]:.1f}% 입니다.",
            f"화석연료 비중은 {yrs[0]}년 {fos[0]:.1f}% 였고 가장 높았던 "
            f"{yrs[fhi]}년에 {fos[fhi]:.1f}% 였습니다. 40년 동안 60% "
            f"안팎을 오갔을 뿐 크게 줄지 않았습니다.",
            f"줄어든 쪽은 원전입니다. {yrs[nhi]}년 {nuc[nhi]:.1f}% 에서 "
            f"{yrs[-1]}년 {nuc[-1]:.1f}% 로 내려왔습니다. 발전량 자체가 "
            f"준 것이 아니라 세계 발전량이 그보다 빨리 늘어난 결과입니다.",
            f"태양광과 풍력은 {yrs[0]}년 0% 에서 {yrs[-1]}년 "
            f"{sw[-1]:.1f}% 가 됐습니다. 태양광만 보면 "
            f"{ser[idx['태양광']][-1]:.1f}% 로 원전을 "
            f"{'넘어섰습니다' if ser[idx['태양광']][-1] > nuc[-1] else '뒤쫓고 있습니다'}.",
            "쌓아 그린 그림이라 띠를 다 더하면 100%가 됩니다. '바이오 등'은 "
            "바이오에너지와 지열, 조력을 묶은 칸인데, OWID 의 해당 열에 "
            "2000년 이전 바이오가 빠져 있어 100에서 나머지 일곱 칸을 뺀 "
            "값으로 채웠습니다. 2000년 이후로는 열의 값과 같습니다.",
            "발전량 기준이고 전체 에너지가 아닙니다. 난방과 수송까지 더한 "
            "1차 에너지에서는 화석연료가 80%를 넘습니다.",
            "엠버 자료만으로 그린 c2507 과 끝값이 조금 다릅니다. OWID 가 "
            "두 기관 자료를 이어 붙이면서 기준을 다시 맞춘 결과입니다. "
            "둘 사이 차이는 1%포인트 안쪽입니다.",
        ],
        "updated": ymd,
    })

    # ---------------- m-0053 1차 에너지 중 화석연료 비중 ----------------
    col = "fossil_share_energy"
    ys = span(rows, col)
    kv = [round(num(rows, "South Korea", col, y), 1) for y in ys]
    wv = [round(num(rows, "World", col, y), 1) for y in ys]
    for land, vs in (("세계", wv), ("한국", kv)):
        lc = [round(num(rows, land == "세계" and "World" or "South Korea",
                        "low_carbon_share_energy", y), 1) for y in ys]
        off = [(ys[i], vs[i] + lc[i]) for i in range(len(ys))
               if abs(vs[i] + lc[i] - 100) > 0.15]
        if off:
            print(f"  검산 실패: {land} 화석과 저탄소의 합이 100이 아니다 "
                  f"{off[:4]}")
            return 1
    print(f"    검산 통과: {ys[0]}~{ys[-1]}년 두 나라 모두 화석 비중과 "
          f"저탄소 비중의 합이 100이다")
    klo = min(range(len(ys)), key=lambda i: kv[i])
    out.append({
        "slide": "m-0053", "category": "기후와 에너지",
        "title": "1차 에너지 중 화석연료 비중",
        "labels": [str(y) for y in ys], "series": [kv, wv],
        "seriesNames": ["한국.", "세계."], "seriesColors": [KO, SE],
        "unit": "%", "vizType": "line",
        "source": (f"Our World in Data(에너지연구소와 엠버 자료 가공), "
                   f"1차 에너지 소비 가운데 석탄과 석유와 가스의 비중. "
                   f"{ys[0]}~{ys[-1]}년. 단위: %."),
        "sourceUrl": HOME,
        "notes": [
            f"{ys[-1]}년 세계 1차 에너지의 {wv[-1]:.1f}%, 한국은 "
            f"{kv[-1]:.1f}% 가 화석연료입니다.",
            f"세계 비중은 {ys[0]}년 {wv[0]:.1f}% 에서 60년 동안 "
            f"{wv[0] - wv[-1]:.1f}%포인트 내려왔습니다. 한 해에 0.2%포인트 "
            f"꼴입니다.",
            f"한국은 {ys[0]}년 {kv[0]:.1f}% 로 거의 전부가 화석연료였고, "
            f"가장 낮았던 해는 {ys[klo]}년 {kv[klo]:.1f}% 입니다. "
            f"{ys[-1]}년에는 세계 평균보다 높습니다.",
            "발전만 보면 재생 에너지가 빠르게 자라는 것처럼 보이지만, "
            "난방과 수송과 산업용 연료까지 더한 1차 에너지로 보면 그림이 "
            "다릅니다. 전기는 전체 에너지의 일부일 뿐입니다.",
            "에너지연구소는 수력이 아닌 재생 에너지를 화석연료로 같은 양의 "
            "전기를 만들 때 들어갈 1차 에너지로 환산해 더합니다. 이 방식에 "
            "따라 비중이 달라질 수 있습니다.",
        ],
        "updated": ymd,
    })

    # ---------------- m-0054 1인당 전력 소비 ----------------
    col = "per_capita_electricity"
    ys = span(rows, col)
    kv = [round(num(rows, "South Korea", col, y)) for y in ys]
    wv = [round(num(rows, "World", col, y)) for y in ys]
    off = []
    for land, key in (("World", "World"), ("South Korea", "South Korea")):
        for y in (ys[0], ys[len(ys) // 2], ys[-1]):
            gen = num(rows, key, "electricity_generation", y)
            pop = num(rows, key, "population", y)
            if gen and pop:
                calc = gen * 1e9 / pop
                got = num(rows, key, col, y)
                if abs(calc - got) / got > 0.01:
                    off.append((key, y, round(calc), round(got)))
    if off:
        print(f"  검산 실패: 발전량을 인구로 나눈 값과 다르다 {off[:4]}")
        return 1
    print("    검산 통과: 발전량을 인구로 나눈 값이 1인당 전력과 "
          "1% 안에서 같다(두 나라 세 시점)")
    cross = [ys[i] for i in range(1, len(ys))
             if kv[i - 1] < wv[i - 1] and kv[i] >= wv[i]]
    out.append({
        "slide": "m-0054", "category": "기후와 에너지",
        "title": "1인당 전력 소비",
        "labels": [str(y) for y in ys], "series": [kv, wv],
        "seriesNames": ["한국.", "세계."], "seriesColors": [KO, SE],
        "unit": "kWh", "vizType": "line", "yMin": 0,
        "source": (f"Our World in Data(엠버와 에너지연구소 자료 가공), "
                   f"발전량을 인구로 나눈 1인당 전력. {ys[0]}~{ys[-1]}년. "
                   f"단위: kWh."),
        "sourceUrl": HOME,
        "notes": [
            f"{ys[-1]}년 한국의 1인당 전력은 {kv[-1]:,}kWh 로 세계 평균 "
            f"{wv[-1]:,}kWh 의 {kv[-1] / wv[-1]:.1f}배입니다.",
            f"{ys[0]}년에는 한국이 {kv[0]:,}kWh 로 세계 평균 {wv[0]:,}kWh "
            f"보다 적었습니다."
            + (f" 한국이 세계 평균을 넘어선 해는 {cross[0]}년입니다."
               if cross else ""),
            f"40년 동안 한국은 {kv[-1] / kv[0]:.1f}배로 늘었고 세계 평균은 "
            f"{wv[-1] / wv[0]:.1f}배로 늘었습니다.",
            "발전량을 인구로 나눈 값입니다. 가정에서 쓰는 전기만이 아니라 "
            "산업과 상업이 쓴 전기가 모두 들어 있습니다. 제조업 비중이 "
            "높은 나라가 높게 나오는 까닭입니다.",
            "송배전 손실과 수출입은 반영하지 않았습니다.",
        ],
        "updated": ymd,
    })

    # ---------------- m-0055 전력 1kWh 당 온실가스 ----------------
    col = "carbon_intensity_elec"
    ys = span(rows, col)
    kv = [round(num(rows, "South Korea", col, y)) for y in ys]
    wv = [round(num(rows, "World", col, y)) for y in ys]
    off = []
    for key in ("World", "South Korea"):
        for y in (ys[0], ys[-1]):
            ghg = num(rows, key, "greenhouse_gas_emissions", y)
            gen = num(rows, key, "electricity_generation", y)
            if ghg and gen:
                calc = ghg * 1e12 / (gen * 1e9)      # Mt -> g, TWh -> kWh
                got = num(rows, key, col, y)
                if abs(calc - got) / got > 0.02:
                    off.append((key, y, round(calc), round(got)))
    if off:
        print(f"  검산 실패: 배출량을 발전량으로 나눈 값과 다르다 {off[:4]}")
        return 1
    print("    검산 통과: 온실가스를 발전량으로 나눈 값이 탄소집약도와 "
          "2% 안에서 같다(두 나라 처음과 끝)")
    whi = max(range(len(ys)), key=lambda i: wv[i])
    khi = max(range(len(ys)), key=lambda i: kv[i])
    out.append({
        "slide": "m-0055", "category": "기후와 에너지",
        "title": "전력 1kWh 를 만들 때 나오는 온실가스",
        "labels": [str(y) for y in ys], "series": [kv, wv],
        "seriesNames": ["한국.", "세계."], "seriesColors": [KO, SE],
        "unit": "g", "vizType": "line", "yMin": 0,
        "source": (f"Our World in Data(엠버 자료 가공), 전력 1kWh 당 "
                   f"온실가스 배출량. {ys[0]}~{ys[-1]}년. "
                   f"단위: 이산화탄소 환산 그램."),
        "sourceUrl": HOME,
        "notes": [
            f"{ys[-1]}년 전기 1kWh 를 만들 때 세계 평균 {wv[-1]}g, 한국은 "
            f"{kv[-1]}g 의 온실가스가 나왔습니다.",
            f"세계 평균은 {ys[whi]}년 {wv[whi]}g 로 가장 높았고 이후 "
            f"{wv[whi] - wv[-1]}g 내려왔습니다. 한국은 {ys[khi]}년 "
            f"{kv[khi]}g 가 가장 높았습니다.",
            f"{ys[0]}년과 견주면 세계는 {wv[0] - wv[-1]}g, 한국은 "
            f"{kv[0] - kv[-1]}g 줄었습니다. 같은 전기를 쓰더라도 "
            f"{ys[-1]}년에 나오는 온실가스가 그만큼 적다는 뜻입니다.",
            "발전 과정에서 나오는 온실가스만 셉니다. 설비를 만들고 연료를 "
            "캐고 나르는 동안 나오는 몫은 들어 있지 않습니다.",
            "비중이 아니라 전기 1kWh 당 값입니다. 전력 소비가 늘면 이 "
            "숫자가 내려가도 전체 배출량은 늘 수 있습니다.",
        ],
        "updated": ymd,
    })

    for it in out:
        print(f"\n  {it['slide']} {it['title']} {len(it['labels'])}점 "
              f"({it['labels'][0]}~{it['labels'][-1]})")
        for n, s in zip(it["seriesNames"], it["series"]):
            print(f"    {n:12s} {s[0]:>9,.2f} -> {s[-1]:>9,.2f}")

    if not a.apply:
        print("\n  (--apply 를 붙이면 data/manual.json 에 씁니다)")
        return 0

    mp = os.path.join(DATA, "manual.json")
    man = json.load(open(mp, encoding="utf-8"))
    items = man["items"]
    for it in out:
        hit = [i for i, x in enumerate(items) if x.get("slide") == it["slide"]]
        if hit:
            ex = items[hit[0]]
            # 번호가 남의 차트에 이미 쓰이고 있으면 덮지 않는다. 같은
            # sourceUrl 이면 이 어댑터가 쓰던 자리로 보고 제목이 바뀌어도
            # 넘어간다. 그렇지 않은데 제목까지 다르면 멈춘다.
            same = ex.get("sourceUrl") and ex.get("sourceUrl") == it.get("sourceUrl")
            if not same and ex.get("title") != it.get("title"):
                print("  멈춤: %s 는 이미 '%s' 가 쓰고 있다. 빈 번호를 "
                      "골라라" % (it["slide"], ex.get("title")))
                return 1
            keep = {k: ex[k] for k in ("slide", "id") if k in ex}
            items[hit[0]] = {**it, **keep}
        else:
            items.append(it)
    with open(mp, "w", encoding="utf-8") as fh:
        json.dump(man, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    json.load(open(mp, encoding="utf-8"))
    print(f"-> data/manual.json 에 {len(out)}장을 반영했습니다.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env bash
# 어댑터를 전부 한 번에 돌린다. 손으로 부르는 스크립트다.
#
#   수집 어댑터 → 빌드. 여기까지만 한다.
#
# 2026년 11월, 맥의 launchd 자동 실행을 접었다. 자동 갱신은 깃허브 액션
# (.github/workflows/build.yml) 하나가 맡는다. 액션은 하루 두 번(08:00,
# 14:00 KST) 돌고, 커밋과 푸시와 slownews.net 미러까지 거기서 한다.
#
# 접은 이유는 data/ 에 쓰는 주체가 둘이어서다. 맥과 액션이 같은
# overrides.json 을 번갈아 고치면 손으로 작업하던 것과 리베이스 충돌이
# 난다. 액션의 어댑터 목록이 이 파일을 완전히 포함하므로(액션 52개,
# 이 파일 50개, 여기에만 있는 것 없음) 맥 쪽은 없어도 빠지는 게 없다.
#
# 그래서 이 파일은 커밋도 푸시도 배포도 하지 않는다. 바뀐 data/ 를
# 확인하고 올리는 일은 사람이 한다.
#
#   bash scripts/nightly.sh        # 전부 돌리고 로그는 logs/ 에
#   git add -A && git commit && git push   # 확인한 뒤 직접
#
# 평소 갱신은 액션에 맡기고, 이 스크립트는 어댑터를 손본 뒤 전부 한 번
# 돌려 볼 때나 액션이 며칠 멈췄을 때 쓴다.
set -uo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"

# PATH 를 못박아 둔다. 어디서 불러도 같은 파이썬을 쓰게 한다.
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"

mkdir -p logs
LOG="logs/nightly-$(date '+%Y%m%d-%H%M%S').log"
exec >>"$LOG" 2>&1
echo "════════ $(date '+%Y-%m-%d %H:%M:%S %Z') 전체 갱신 시작"

[ -f .env ] && set -a && . ./.env && set +a

run() {                     # 하나가 엎어져도 나머지는 돈다
  echo "──── $1"
  shift
  "$@" || echo "   (실패 — 기존 값 유지)"
}

run "한국갤럽"            python3 scripts/gallup_update.py --apply
run "한국갤럽 주간"       python3 scripts/gallup_weekly.py --apply
run "리얼미터 주간"       python3 scripts/realmeter_weekly.py --apply
run "한국갤럽과 리얼미터 비교" python3 scripts/approval_compare.py --apply
run "전력거래소"          python3 scripts/epsis_update.py --apply
run "오피넷 기름값"       python3 scripts/opinet_update.py --apply
run "공항 여객"           python3 scripts/airport_update.py --apply
run "미국 고용(BLS)"      python3 scripts/bls_update.py --apply
run "KOSIS API 트랙"      python3 scripts/build_api_charts.py
run "KOSIS 차트 갱신"     python3 scripts/refresh_api.py
run "서울 구별 등락"      python3 scripts/seoul_gu_change.py --apply
run "평균 근속연수"      python3 scripts/tenure.py --apply
run "임금과 근로시간"    python3 scripts/labor_wage.py --apply
run "산업재해"          python3 scripts/safety.py --apply
run "일자리행정 소득"    python3 scripts/jobstat_income.py --apply
run "종사자규모 일자리"  python3 scripts/jobstat_size.py --apply
run "노사협력"          python3 scripts/labor_relations.py --apply
run "연령대별 임금"      python3 scripts/wage_by_age.py --apply
run "다문화 혼인과 출생"    python3 scripts/multicultural.py --apply
run "육류 소비량"        python3 scripts/meat.py --apply
run "영양소 섭취량"      python3 scripts/khidi_nutrition.py --apply
run "NYT 공시 수집"     python3 scripts/nyt_fetch.py
run "NYT 분기 실적"     python3 scripts/nyt_update.py --apply
run "입학 연령 인구"    python3 scripts/school_entry_age.py --apply
run "철강 탄소배출"     python3 scripts/steel_co2.py --apply
run "국세 세목별 세수"   python3 scripts/tax_revenue.py --apply
run "국세 수입과 전망"   python3 scripts/tax_forecast.py --apply
run "통신 3사 실적"     python3 scripts/telecom_results.py --apply
run "청산면 인구"        python3 scripts/cheongsan_pop.py --apply
run "공공사회복지지출"    python3 scripts/socx.py --apply
run "정부 R&D 예산"      python3 scripts/govt_rnd.py --apply
run "연구개발비 비율"    python3 scripts/rnd_ratio.py --apply
run "KB부동산"            python3 scripts/kbapi_update.py --apply
run "아파트 거래량"      python3 scripts/apt_transactions.py --apply
run "주간 아파트 지수"    python3 scripts/apt_price_weekly.py --apply
run "노동 차트 보정"    python3 scripts/labor_fix.py --apply
run "한국은행 고용"    python3 scripts/bok_employment.py --apply
run "고용센터 구인구직" python3 scripts/jobcenter_vacancy.py --apply
run "건강수명"        python3 scripts/hale_kdca.py --apply
run "건강수명 기준비교" python3 scripts/hale_methods.py --apply
run "비만율"          python3 scripts/obesity.py --apply
run "화장품 수출"      python3 scripts/cosmetics.py --apply
run "핵탄두"          python3 scripts/nuclear.py --apply
run "산업도시 성비"    python3 scripts/sexratio.py --apply
run "주택담보대출"    python3 scripts/mortgage.py --apply
run "쌀값"            python3 scripts/rice.py --apply
run "축산물 가격"     python3 scripts/livestock.py --apply
run "의료기관 병상"    python3 scripts/beds.py --apply
run "혼인상태와 미혼율"  python3 scripts/marital.py --apply
run "점유형태"          python3 scripts/housing_tenure.py --apply
run "월별 출생과 혼인"  python3 scripts/vitals_month.py --apply
run "지구 기온(C3S)"    python3 scripts/climate_c3s.py --apply
run "사이드카 일별"     python3 scripts/sidecar_daily.py --apply
run "산업별 취업자 증감" python3 scripts/industry_jobs.py --apply
run "경제심리지수"       python3 scripts/esi.py --apply
run "스타벅스코리아"     python3 scripts/starbucks_kr.py --apply
run "청년 실업과 쉬었음"  python3 scripts/youth_idle.py --apply
run "65세 이상 고용률"   python3 scripts/elderly_jobs.py --apply
run "가계부채"            python3 scripts/household_debt.py --apply
run "주택분 종부세"     python3 scripts/jongbu.py --apply
run "10대 20대 자살률"  python3 scripts/suicide_youth.py --apply
run "가계동향 소득"     python3 scripts/household_income.py --apply
run "자영업 실질소득"   python3 scripts/selfemp_income.py --apply
run "투자자예탁금"     python3 scripts/deposit.py --apply
run "비트코인"         python3 scripts/bitcoin.py --apply
run "전기차 판매"      python3 scripts/ev.py --apply
run "삼양식품과 엔비디아" python3 scripts/samyang_nvidia.py --apply
run "오징어 어획량"    python3 scripts/squid_catch.py --apply
run "성장률과 실질임금" python3 scripts/growth_realwage.py --apply
run "주택자산 분위"   python3 scripts/house_asset_decile.py --apply
run "월간 음주율"     python3 scripts/drinking_rate.py --apply
run "음주 위험지표"   python3 scripts/drinking_risk.py --apply
run "김장 의향"       python3 scripts/kimjang.py --apply
run "외래객 입국"     python3 scripts/visitors_cn_jp.py --apply
run "주류 판매액"     python3 scripts/liquor_sales.py --apply
run "한국거래소"          python3 scripts/krx_update.py --apply
run "한국은행 ECOS"       python3 scripts/ecos_update.py --apply
run "주택시총과 출산율"   python3 scripts/house_gdp_tfr.py --apply
run "한국과 미국 기준금리"  python3 scripts/policy_rates.py --apply
run "성장기여도"          python3 scripts/gdp_contrib.py --apply
run "반도체 수출 비중"    python3 scripts/semi_share.py --apply
run "IMF WEO"             python3 scripts/imf_update.py --apply
run "국가부채 비교"      python3 scripts/debt_compare.py --apply
run "주요국 수출"        python3 scripts/exports_compare.py --apply
run "BIS 총신용"          python3 scripts/bis_update.py --apply
run "한국공항공사"        python3 scripts/kac_update.py --apply
run "인터넷트렌드"        python3 scripts/ittrend_update.py --apply
run "역대 정부 누적 물가" python3 scripts/admin_cpi.py --apply
run "역대 정부 코스피"   python3 scripts/kospi_terms.py --apply
run "코스피와 S&P"    python3 scripts/kospi_sp500.py --apply
run "시스코와 엔비디아"  python3 scripts/cisco_nvidia.py --apply
run "엔비디아 분기"    python3 scripts/nvidia_quarters.py --apply
run "FRED"                python3 scripts/fred_update.py --apply
run "지수·시세"           python3 scripts/market_update.py --apply
run "매그니피센트 7"      python3 scripts/mag7_marketcap.py --apply

echo "──── 빌드"
python3 scripts/build.py || { echo "빌드 실패 — 여기서 멈춘다"; exit 1; }

echo "──── 끝"
git --no-pager status --short data/ | head -20
echo
echo "커밋과 푸시, 배포는 하지 않았습니다. 바뀐 data/ 를 확인한 뒤"
echo "직접 올리십시오. 평소 갱신은 깃허브 액션이 합니다."

# 로그는 30일치만 둔다
find logs -name 'nightly-*.log' -mtime +30 -delete 2>/dev/null

echo "════════ $(date '+%H:%M:%S') 끝"

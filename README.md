# KREI FAIOS — Fruit AI Integrated Observation System

가락시장 과일 시세(사과·배·포도·복숭아·감귤·단감)와 기상청 관측자료를 매일 자동으로 모아 휴대폰에서 보는 웹앱입니다.

| 경로 | 내용 |
|---|---|
| `index.html` | 시세 앱. 화면은 주소 끝으로 나뉨: `#home` 시세 목록, `#fruit-apple` 등 품목 상세, `#compare` 6개 품목 비교, `#data` 자료 내려받기(CSV), `#about` 자료 상태·계산 방법·설치 안내. 자료(`data/price/`)가 없으면 예시 데이터로 보임 |
| `weather.html` | 기상 화면 (기상 담당) |
| `assets/nav.js`, `assets/nav.css` | 공통 디자인(색·글꼴·카드)과 이동 메뉴(PC 위쪽 탭, 휴대폰 아래 탭 바) |
| `assets/fruits/*.jpg` | 품목 사진 (Fruits-360, MIT) |
| `manifest.webmanifest`, `sw.js`, `assets/icon-*.png` | 홈 화면 설치·오프라인 |
| `collect/price/fetch.py`, `fruits.json` | 가락시장 시세 수집 (표준 라이브러리만) |
| `data/price/<품목>.json` | 날짜별 `[날짜, 총kg, 총금액, {품종: [kg, 금액]}]` |
| `data/price/_names.json` | 실제 응답에 나온 과일 품목·품종 이름 (설정 점검용) |
| `collect/news/fetch_news.py` | 과일 뉴스 수집 (구글 뉴스 RSS, 키 불필요. 네이버 키가 있으면 함께 사용) → `data/news.json` |
| `.github/workflows/price.yml` | 매일 07:00·14:00(KST) 수집 후 커밋 |
| `collect/weather/fetch_weather.py` | 기상청 ASOS·AWS 일자료 전 지점 수집 (표준 라이브러리만) |
| `data/weather/{asos,aws}/<지점번호>.csv`, `stations.json` | 지점별 일자료, 지점 목록 |
| `.github/workflows/weather.yml` | 매일 10:30·16:30(KST) 기상 수집 후 커밋 |
| `assets/vendor/` | 그래프(Chart.js)·엑셀(SheetJS) 라이브러리 |

## 처음 설정 (한 번만)

1. **인증키**: [공공데이터포털 aT 전국 공영도매시장 정산정보](https://www.data.go.kr/data/15141809/openapi.do) → 활용신청 (자동 승인). 마이페이지에서 일반 인증키(Encoding)를 복사합니다.
2. **저장소 Secrets**: GitHub 저장소 → Settings → Secrets and variables → Actions → New repository secret → 이름 `DATA_GO_KR_KEY`, 값에 인증키.
2-1. **과일 뉴스**는 키 없이 구글 뉴스 RSS로 받습니다. (선택) 네이버도 쓰려면: [네이버 개발자센터](https://developers.naver.com/apps/#/register) → Application 등록 → 사용 API "검색" → 받은 Client ID와 Client Secret을 Secrets `NAVER_CLIENT_ID`, `NAVER_CLIENT_SECRET`으로 넣습니다. 키가 없으면 앱은 네이버 뉴스 검색 링크만 보여 줍니다.
3. **지난 자료 채우기**: Actions → "가락시장 과일 시세 수집" → Run workflow → backfill에 `2020-01-01` 입력. 하루 호출 한도(개발계정 10,000회) 때문에 다 못 받으면 다음 날 한 번 더 실행하면 이어서 받습니다. 평년(5년) 계산에는 5년 이상 자료가 필요합니다.
4. **웹 공개**: Settings → Pages → Source "Deploy from a branch", Branch `main` / `/ (root)`.
5. **휴대폰 설치**: Pages 주소를 열고 iPhone은 공유 → 홈 화면에 추가, Android(크롬)는 메뉴 → 홈 화면에 추가.

## 계산 방법

- 가격(원/kg) = 그날 정산된 모든 거래의 총 금액 ÷ 총 중량 (거래량 가중 평균). 주·월은 그 기간 합계로 다시 나눕니다.
- 거래량 = 정산 기준 중량(톤). 가락시장 공식 "반입량"과는 조금 다를 수 있습니다.
- 전년: 일별은 364일 전 앞뒤 3일의 하루 평균, 주별은 52주 전 같은 주, 월별은 1년 전 같은 달. 진행 중인 주·달은 같은 날 수만큼만 비교합니다.
- 평년: 지난 5년 같은 기간 값 중 가장 높은 해와 낮은 해를 뺀 3년 평균 (5년이 안 되면 있는 해의 평균).
- 수입 과일(이름에 "수입")은 뺍니다. 품목·품종 이름이 바뀌면 `collect/price/fruits.json`의 `match`를 고치세요.

## 로컬에서 보기

```
python -m http.server 8765
```
→ http://localhost:8765 (자료가 없으면 노란 띠와 함께 예시 데이터로 보입니다)

## 기상 화면 (weather.html)

### 처음 설정
1. **인증키**: [기상청 API허브](https://apihub.kma.go.kr) 가입 → 아래 API 활용신청 → 마이페이지의 인증키(authKey) 복사
   - 지상관측 › 종관기상관측(ASOS) › 일자료 기간조회 (`kma_sfcdd3`)
   - 지상관측 › 방재기상관측(AWS) › 일자료 (`sfc_aws_day`), 매시자료 (`awsh`, AWS 평균기온·습도·풍속 계산용)
2. **Secrets**: 이름 `KMA_API_KEY`, 값에 인증키.
3. **접속 확인**: Actions → "기상 자료 수집" → Run workflow → probe 체크 후 실행. 로그에 지점 줄 수가 나오면 정상입니다.
4. **지난 자료 채우기**: 같은 화면에서 start에 `2015-01-01` 같은 날짜를 넣고 실행. 한 번에 관측망별 `max_days`(기본 40일)씩 받고, 시작일은 저장되어 매일 두 번 실행될 때마다 과거로 계속 채워 갑니다. 빨리 채우려면 max_days를 늘려 여러 번 실행하세요. AWS는 하루에 약 29회(일자료 5 + 매시 24), ASOS는 31일에 1회 호출합니다.

### 쓰는 법
- 지점: 종관(ASOS)·방재(AWS) 전 지점 중 검색해서 최대 8곳.
- 항목: 평균·최고·최저기온, 강수량, 일조시간, 일사량, 습도, 풍속, 이슬점·지면·초상온도, 기압, 증발량, 운량 + 생육도일(5·10℃), 서리 위험일, 폭염일. 일조·일사 등 일부는 종관만 있습니다.
- 묶음: 일·주·순(상중하순)·월·연. 기온 등은 평균, 강수·일조·일사·생육도일은 합계.
- 요약: 이번 기간 vs 전년 같은 기간 vs 평년(보유 자료 중 같은 기간, 최대 30년, 자료 80% 이상인 해 평균).
- 즐겨찾기: 이름을 붙여 브라우저에 저장. 다른 기기로는 "링크로 복사"나 즐겨찾기 파일 내보내기/가져오기.
- 엑셀: 자료·기간 요약·조회 조건 세 시트로 내려받기.

### 자료 형식
- ASOS 열: date, tavg, tmax, tmin, rain, sunshine, solar, rh, rh_min, ws, ws_max, ws_ins, td, ts, tg_min, pa, evap, cloud, rain_dur
- AWS 열: date, tavg, tmax, tmin, rain, rh, ws, ws_max, ws_ins (tavg·rh·ws 는 매시 18시간 이상일 때 평균)
- 최근 3일은 매번 다시 받아 기상청 자료 정정을 반영합니다.

## 관리자 메뉴 (`#admin`, 정보 화면 맨 아래)

- **누구나 볼 수 있는 것**: 자료원별 연결 상태, 마지막 수집 결과(`data/status.json`). 비밀 값은 들어 있지 않습니다.
- **GitHub 토큰으로 연결하면 할 수 있는 것**: 인증키 저장·교체·삭제, 자료원 켜기·끄기, 뉴스 검색어·보관 일수 바꾸기(`config/sources.json`에 커밋), 지금 수집·지난 자료 채우기 실행, 최근 실행 기록 보기.
- **인증키 보안**: 키는 브라우저에서 저장소 공개키로 암호화(libsodium sealed box 호환, `assets/sealbox.js` + tweetnacl)된 뒤 GitHub Secrets로만 갑니다. 앱 파일·저장소·브라우저에 남지 않고, 저장 후에는 다시 읽을 수 없습니다.
- **토큰**: Fine-grained 토큰, 이 저장소 하나만, 권한 Actions·Contents·Secrets 읽기·쓰기. 기본은 탭을 닫으면 잊고, "이 기기에서 기억"을 고르면 그 기기에만 남습니다. 공용 PC에서는 기억하지 마세요.

## iPhone 잠금화면 위젯
매일 수집이 끝나면 `collect/widget/summary.py`가 `data/widget.json`(품목·품종별 이번 주 가격, 전년·평년 대비)을 만듭니다.
iPhone에서는 무료 앱 Scriptable에 `widget/krei-widget.js`를 붙여 넣고 잠금화면·홈 화면에 Scriptable 위젯을 추가합니다.
위젯 Parameter에 `사과, 배 신고, 홍로`처럼 쉼표로 적으면 그 품목만 나옵니다. 앱의 **정보 → 시세 위젯 달기**에서 스크립트와 설정값을 복사할 수 있습니다.
실제 자료가 아직 없으면 위젯은 "예시" 숫자를 보여 줍니다.

## 갤럭시(안드로이드) 잠금화면: 매일 아침 시세 알림
1. 관리자 메뉴 → **휴대폰 알림** → **알림 준비** (처음 한 번. 알림용 키 `VAPID_PRIVATE_KEY`가 Secrets에 들어가고 공개키는 `config/sources.json`에 저장)
2. 휴대폰 크롬/삼성 인터넷에서 앱 홈 → **잠금화면** → **매일 시세 알림** 켜기. 보낼 시간(07시·14시), 내용(전년·평년·거래량), 품목·품종을 스위치로 켜고 끕니다 (아이폰 위젯 설정값도 같은 스위치에서)
   - 그 휴대폰에 관리자 토큰이 있으면 바로 등록, 없으면 나오는 코드를 PC 관리자 메뉴에 붙여 넣기 (Secrets `PUSH_SUB_1`~`PUSH_SUB_8`, 최대 8대)
3. 매일 07:00·14:00(KST) 수집 뒤 그 시간을 켜 둔 기기에만 `collect/push/send.py`가 `data/widget.json`(아이폰 위젯과 같은 요약)에서 기기별 품목을 뽑아 보냅니다. 관리자 메뉴 **지금 알림 보내기**로 바로 시험할 수 있습니다.

## 앱 내려받기 (apps.html)
- 앱 목록은 `config/apps.json`. 버전 파일은 `downloads/` 폴더(+ `versions` 항목) 또는 GitHub Releases에 둡니다. Releases는 태그가 `tag_prefix`로 시작하면(예: `apple-color-v1.01`) 그 앱의 버전으로 잡혀 최신판 버튼과 지난 버전 목록에 나옵니다.
- 새 버전은 관리자 메뉴 → **앱 배포**에서 앱·버전·바뀐 점·파일을 넣고 올리기.

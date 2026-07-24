# Flight Shopping Agent

[English README](README.en.md)

Google Agent Payments Protocol(AP2) 샘플 코드를 기반으로 만든 항공권 검색 및
결제 데모 프로젝트입니다.

사용자는 채팅으로 항공권 조건을 요청하고, 에이전트는 조건에 맞는 mock 항공편을
찾아 카드 UI로 제안합니다. 사용자는 원하는 항공편과 결제 카드를 클릭해서 선택할
수 있으며, 데모는 AP2 checkout mandate와 payment mandate 생성, mock OTP 결제,
최종 결제 영수증 확인까지의 흐름을 보여줍니다.

## 목차

- [데모 프로젝트 설명](#데모-프로젝트-설명)
- [Google AP2 간단 설명](#google-ap2-간단-설명)
- [실행 방법](#실행-방법)
- [실행 흐름](#실행-흐름)
- [사이트 실행 사진](#사이트-실행-사진)
- [데모 영상](#데모-영상)
- [프로젝트 구조](#프로젝트-구조)
- [문제 해결](#문제-해결)

## 데모 프로젝트 설명

이 프로젝트는 AI 에이전트가 사용자의 항공권 구매 요청을 처리하는 과정을 보여주는
데모입니다. 실제 항공권 예약이나 실제 결제는 발생하지 않으며, 모든 항공편과 결제
정보는 mock 데이터로 동작합니다.

주요 기능:

- 사용자의 자연어 항공권 검색 요청 처리
- 도쿄, 하와이 등 여행지별 mock 항공편 검색
- 예산, 출발일, 귀국일, 직항 여부, 출발 시간대 조건 필터링
- 조건에 맞는 항공편이 없을 때의 no-match 응답
- 검색된 항공편 3개를 채팅창 안의 카드 UI로 표시
- 사용자가 항공편 카드를 클릭해 선택
- 결제 카드 후보를 채팅창 안의 카드 UI로 표시
- 사용자가 결제 카드를 클릭해 선택
- AP2 checkout/payment mandate 생성 흐름 시연
- mock OTP `123`을 통한 결제 완료
- 최종 결제 영수증 확인

## Google AP2 간단 설명

Google Agent Payments Protocol(AP2)은 AI 에이전트가 사용자를 대신해 상품을 찾고
결제를 진행할 때, 사용자 동의와 결제 의도를 명확하게 남기기 위한 프로토콜입니다.

이 데모에서는 AP2의 핵심 흐름을 항공권 예약 시나리오로 보여줍니다.

- 사용자가 항공권 조건을 에이전트에게 전달합니다.
- 에이전트가 조건에 맞는 항공편을 찾습니다.
- 사용자가 구매할 항공편을 선택합니다.
- 사용자가 사용할 결제 수단을 선택합니다.
- checkout mandate와 payment mandate가 생성됩니다.
- mock 결제 프로세서가 OTP 확인 후 결제를 완료합니다.

이 프로젝트는 Google AP2 샘플 저장소를 기반으로 하되, 항공편 비교 UI, 한국어
표시, 여행지별 mock 데이터, 결제 카드 선택 UI 등을 추가해 데모용으로 확장한
버전입니다.

원본 프로젝트:

```text
https://github.com/google-agentic-commerce/AP2
```

## 실행 방법

### 1. 저장소 클론

```powershell
git clone https://github.com/SiwonChoi25/Flight_Shopping_Agent.git
cd Flight_Shopping_Agent
```

### 2. 실행 준비

필요한 것:

- Python 3.11 이상
- Windows에서는 Python 3.12 권장
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/)
- [Google AI Studio](https://aistudio.google.com/apikey)에서 발급한 Google API
  Key

### 3. `.env` 파일 생성

저장소 루트에 `.env` 파일을 만들고 아래 값을 넣습니다.

```bash
GOOGLE_API_KEY=your_google_ai_studio_key_here
```

`.env.example` 파일을 참고해도 됩니다.

주의: 실제 `.env` 파일은 GitHub에 올리지 마세요.

### 4. Windows에서 실행

반드시 저장소 루트에서 실행해야 합니다.

```powershell
powershell -ExecutionPolicy Bypass -File .\code\samples\python\scenarios\a2a\human-present\flights\run.ps1 -PythonVersion 3.12
```

실행 후 브라우저에서 아래 주소로 접속합니다.

```text
http://127.0.0.1:8000/dev-ui
```

PowerShell 위치가 이미 저장소 루트라면 아래처럼 실행할 수도 있습니다.

```powershell
.\code\samples\python\scenarios\a2a\human-present\flights\run.ps1
```

### 5. macOS/Linux에서 실행

저장소 루트에서 실행합니다.

```bash
bash code/samples/python/scenarios/a2a/human-present/flights/run.sh
```

실행 후 브라우저에서 아래 주소로 접속합니다.

```text
http://127.0.0.1:8000/dev-ui
```

## 실행 흐름

### 1. 항공권 검색 요청

채팅창에 원하는 항공권 조건을 입력합니다.

도쿄 예시:

```text
인천-도쿄 왕복 비행기표, 40만원 이하로 날짜 상관없이 구해줘
```

하와이 예시:

```text
인천에서 하와이 왕복 항공편을 10월 22일 출발, 10월 25일 귀국으로 찾아줘
```

조건에 맞는 항공편이 없는 경우를 확인하려면 예산을 매우 낮게 입력할 수 있습니다.

```text
인천에서 도쿄로 가는 직항 왕복 항공편을 10만원 이하로 찾아줘
```

### 2. 항공편 카드 선택

에이전트가 조건에 맞는 항공편을 찾으면, 채팅 메시지 흐름 안에 항공편 카드 3개가
표시됩니다.

카드에는 아래 정보가 표시됩니다.

- 노선
- 가격
- 직항 또는 경유 여부
- 추천 점수
- 출발일
- 귀국일
- 소요 시간
- 좌석 등급
- Cart ID
- 추천 설명

원하는 항공편의 `이 항공편 선택` 버튼을 클릭하면 선택 메시지가 자동으로 채팅에
입력됩니다.

### 3. 결제 카드 선택

항공편을 선택하면 에이전트가 사용 가능한 mock 결제 카드를 카드 UI로 보여줍니다.

원하는 카드의 `이 카드 선택` 버튼을 클릭하면 결제 수단 선택 메시지가 자동으로
채팅에 입력됩니다.

### 4. OTP 입력

mock 결제 프로세서가 OTP를 요청하면 아래 값을 입력합니다.

```text
123
```

### 5. 최종 영수증 확인

결제가 완료되면 최종 결제 결과를 확인할 수 있습니다. 데모 UI의
`Final Payment Receipt` 메뉴에서 완료된 예약 및 결제 정보를 모아볼 수 있습니다.

## 사이트 실행 사진

실제 데모 실행 화면입니다.

### 1. 시작 화면

![Start screen](docs/images/start.png)

### 2. 항공편 검색 요청

![Flight search demo](docs/images/agent1.png)

### 3. 항공편 선택 카드

![Flight selection](docs/images/flight_choice.png)

### 4. 항공편 선택 후 진행

![Flight selected](docs/images/flight_choice_after.png)

### 5. 결제 카드 선택

![Payment card selection](docs/images/card_choice.png)

### 6. 결제 카드 선택 후 진행

![Payment card selected](docs/images/card_choice_after.png)

### 7. OTP 번호 입력

![OTP number](docs/images/otp.png)

### 8. 항공편 결제 완료

![Final finished](docs/images/finish.png)

### 9. 최종 결제 영수증 확인

![Final payment receipt](docs/images/final_record.png)

## 데모 영상

아래 위치에 데모 영상을 추가할 예정입니다.

```markdown
[Demo video](docs/videos/flight-shopping-demo.mp4)
```

또는 YouTube, Google Drive, GitHub Release 등에 업로드한 뒤 링크를 넣어도
됩니다.

```markdown
[Demo video](https://example.com/demo-video)
```

## 프로젝트 구조

항공권 데모 관련 주요 파일:

```text
code/samples/python/scenarios/a2a/human-present/flights/
code/samples/python/src/roles/flight_shopping_agent/
code/samples/python/src/roles/flight_merchant_agent/
```

커스텀 UI 패치:

```text
code/samples/python/scenarios/a2a/human-present/flights/patch_adk_ui.py
```

Windows 실행 호환성 패치:

```text
code/samples/python/scenarios/a2a/human-present/flights/sitecustomize_windows.py
```

항공편 mock 데이터 및 조건 필터링:

```text
code/samples/python/src/roles/flight_merchant_agent/sub_agents/catalog_agent.py
```

항공편 검색 도구:

```text
code/samples/python/src/roles/flight_shopping_agent/subagents/flight_shopper/tools.py
```

결제 카드 선택 도구:

```text
code/samples/python/src/roles/flight_shopping_agent/subagents/payment_method_collector/tools.py
```

AP2 cart 모델 확장:

```text
code/sdk/python/ap2/models/cart.py
```

## 문제 해결

### `Directory 'code/samples/python/src/roles' not found`

저장소 루트가 아닌 위치에서 실행한 경우입니다. 프로젝트 루트로 이동한 뒤 다시
실행하세요.

```powershell
cd "$env:USERPROFILE\Desktop\gcp\flight_2\Flight_Shopping_Agent"
```

### `WinError 10014` 또는 일부 포트만 실행되는 경우

Windows 환경에서 Python/uvicorn이 로컬 소켓을 열 때 listen backlog 문제로 일부
서버가 바로 종료될 수 있습니다.

이 프로젝트의 `run.ps1`은 Windows 호환성 패치 파일을
`.venv\Lib\site-packages\sitecustomize.py`로 자동 복사해 `socket.listen()`
backlog를 제한합니다.

패치 원본:

```text
code/samples/python/scenarios/a2a/human-present/flights/sitecustomize_windows.py
```

정상 실행 상태에서는 아래 포트가 모두 `Listen` 상태여야 합니다.

```powershell
Get-NetTCPConnection -LocalPort 8000,8001,8002,8003
```

가상환경 `.venv`를 삭제하고 다시 만들어도 `run.ps1`을 다시 실행하면 패치가
자동으로 다시 적용됩니다.

## 참고 사항

- 이 프로젝트는 데모이며 실제 항공권 예약이나 실제 결제를 수행하지 않습니다.
- 항공편, 결제 카드, OTP는 모두 mock 데이터입니다.
- mock OTP 값은 `123`입니다.
- 실제 API 키가 들어 있는 `.env` 파일은 커밋하지 마세요.

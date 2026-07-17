# Flight Shopping Agent

[English README](README.en.md)

Google Agent Payments Protocol(AP2) 샘플 코드를 기반으로 만든 항공권 예약 데모입니다.

사용자가 항공권 예약 요청을 보내면 `flight_shopping_agent`가 조건에 맞는 왕복 항공편을 찾고, 결제 수단을 선택하게 한 뒤, AP2 checkout/payment mandate를 생성하고, mock OTP 결제를 완료해 최종 결제 영수증까지 보여주는 흐름입니다.

## 데모 구성

- `flight_shopping_agent`: 사용자가 대화하는 항공권 쇼핑 에이전트
- `flight_merchant_agent`: mock 항공권 데이터를 제공하는 항공권 판매 에이전트
- `credentials_provider_agent`: mock 결제 카드 정보를 제공하는 에이전트
- `merchant_payment_processor_agent`: mock OTP 카드 결제를 처리하는 에이전트
- Flight Shopping Agent에 맞게 커스터마이징한 ADK Web UI
- 완료된 예약/결제 결과를 모아서 볼 수 있는 `최종결제영수증` 메뉴

## 주요 시나리오

도쿄 항공권 예약 예시:

```text
Verbose 모드로 진행해줘. 내가 9월 4일~6일 도쿄로 여행을 가는데, 인천공항에서 출발할거야. 4일 오전 출발, 6일 오후 귀국편 왕복 항공편을 예약해줘. 예산은 40만원 이하로, 직항편을 예약해줘.
```

하와이 항공권 예약 예시:

```text
Verbose 모드로 진행해줘. 10월 22일~25일 하와이 여행 왕복 비행기표를 예약해줘. 이코노미 직항편으로, 예산은 200만원 이하야. 22일 오후 비행기, 25일 오후 비행기로 구해줘.
```

결제 과정에서 mock OTP를 물어보면 아래 값을 입력합니다.

```text
123
```

## 실행 준비

필요한 것:

- Python 3.11 이상
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/)
- [Google AI Studio](https://aistudio.google.com/apikey)에서 발급한 Google API Key

레포지토리 루트에 `.env` 파일을 만들고 아래처럼 API 키를 넣습니다.

```bash
GOOGLE_API_KEY=your_google_ai_studio_key_here
```

`.env.example` 파일을 참고하면 됩니다.

실제 `.env` 파일은 GitHub에 올리면 안 됩니다.

## Windows에서 실행

레포지토리 루트에서 실행합니다.

```powershell
.\code\samples\python\scenarios\a2a\human-present\flights\run.ps1
```

실행 후 브라우저에서 아래 주소로 접속합니다.

```text
http://localhost:8000/dev-ui
```

## macOS/Linux에서 실행

레포지토리 루트에서 실행합니다.

```bash
bash code/samples/python/scenarios/a2a/human-present/flights/run.sh
```

실행 후 브라우저에서 아래 주소로 접속합니다.

```text
http://localhost:8000/dev-ui
```

## 주요 파일 구조

항공권 데모 관련 파일:

- `code/samples/python/scenarios/a2a/human-present/flights/`
- `code/samples/python/src/roles/flight_shopping_agent/`
- `code/samples/python/src/roles/flight_merchant_agent/`

AP2 샘플 공통 코드 중 수정된 파일:

- `code/samples/python/src/common/server.py`
- `code/samples/python/src/roles/credentials_provider_agent/account_manager.py`

시나리오 상세 README:

```text
code/samples/python/scenarios/a2a/human-present/flights/README.md
```

## 참고 사항

이 프로젝트는 데모용입니다. 실제 항공권을 예약하거나 실제 결제를 처리하지 않습니다.

ADK Web UI 커스터마이징은 실행 스크립트에서 아래 파일을 통해 자동 적용됩니다.

```text
code/samples/python/scenarios/a2a/human-present/flights/patch_adk_ui.py
```

## 원본 프로젝트

이 데모는 Google AP2 샘플 레포지토리를 기반으로 만들었습니다.

```text
https://github.com/google-agentic-commerce/AP2
```

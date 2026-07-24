# Flight Shopping Agent

[한국어 README](README.md)

This repository contains a flight shopping and payment demo built on top of
Google's Agent Payments Protocol (AP2) sample code.

The user asks for flights in natural language, the agent searches deterministic
mock flight data, and matching options are shown as clickable cards in the chat
flow. The user can click a flight card and then click a payment card. The demo
then walks through AP2 checkout mandate creation, payment mandate creation, mock
OTP confirmation, and a final payment receipt.

## Table of Contents

- [Demo Overview](#demo-overview)
- [What Is Google AP2?](#what-is-google-ap2)
- [How to Run](#how-to-run)
- [Demo Flow](#demo-flow)
- [Screenshots](#screenshots)
- [Demo Video](#demo-video)
- [Project Structure](#project-structure)
- [Troubleshooting](#troubleshooting)

## Demo Overview

This project demonstrates how an AI shopping agent can handle a flight purchase
request. It does not book real flights or process real payments. Flights,
payment methods, and OTP confirmation are all backed by mock data.

Main features:

- Natural-language flight search requests
- Mock flight search for destinations such as Tokyo and Hawaii
- Filtering by budget, dates, direct-flight preference, and departure time
  windows
- No-match behavior when the constraints are too strict
- Three matching flight options displayed as cards inside the chat
- Clickable flight selection
- Clickable payment card selection inside the chat
- AP2 checkout and payment mandate flow
- Mock OTP payment confirmation with `123`
- Final payment receipt display

## What Is Google AP2?

Google Agent Payments Protocol(AP2) is a protocol for agent-led commerce flows.
It helps make the user's intent, approval, and payment authorization explicit
when an AI agent helps discover products or services and complete a purchase.

In this demo, AP2 is shown through a flight booking scenario:

- The user gives the agent flight requirements.
- The agent finds matching flight options.
- The user selects the itinerary to purchase.
- The user selects a payment method.
- Checkout and payment mandates are created.
- A mock payment processor completes payment after OTP confirmation.

This repository is based on the Google AP2 sample project, with additional
demo-focused changes such as flight comparison cards, Korean display text,
expanded destination mock data, and clickable payment method cards.

Original project:

```text
https://github.com/google-agentic-commerce/AP2
```

## How to Run

### 1. Clone the repository

```powershell
git clone <your-repository-url>
cd Flight_Shopping_Agent
```

If you already have the project locally, move to the repository root:

```powershell
cd "$env:USERPROFILE\Desktop\gcp\flight_2\Flight_Shopping_Agent"
```

### 2. Prerequisites

- Python 3.11 or higher
- Python 3.12 is recommended on Windows
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/)
- A Google API key from [Google AI Studio](https://aistudio.google.com/apikey)

### 3. Create `.env`

Create a `.env` file in the repository root:

```bash
GOOGLE_API_KEY=your_google_ai_studio_key_here
```

You can use `.env.example` as a reference.

Do not commit your real `.env` file.

### 4. Run on Windows

Run this command from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File .\code\samples\python\scenarios\a2a\human-present\flights\run.ps1 -PythonVersion 3.12
```

Then open:

```text
http://127.0.0.1:8000/dev-ui
```

If PowerShell is already in the repository root, you can also run:

```powershell
.\code\samples\python\scenarios\a2a\human-present\flights\run.ps1
```

### 5. Run on macOS or Linux

From the repository root:

```bash
bash code/samples/python/scenarios/a2a/human-present/flights/run.sh
```

Then open:

```text
http://127.0.0.1:8000/dev-ui
```

## Demo Flow

### 1. Ask the agent to search flights

Enter a request in the chat.

Tokyo example:

```text
Find me a round-trip flight from Incheon to Tokyo under KRW 400,000. Dates do not matter.
```

Hawaii example:

```text
Find me a round-trip flight from Incheon to Hawaii, departing October 22 and returning October 25.
```

To test the no-match case, use a very low budget:

```text
Find me a direct round-trip flight from Incheon to Tokyo under KRW 100,000.
```

### 2. Select a flight card

When the agent finds matching flights, three flight cards appear inside the chat
message flow.

Each card shows:

- Route
- Price
- Direct or stopover status
- Recommendation score
- Departure date
- Return date
- Duration
- Cabin
- Cart ID
- Recommendation summary

Click `이 항공편 선택` on the flight you want. The selection message is
automatically sent to the chat.

### 3. Select a payment card

After flight selection, the agent shows available mock payment methods as cards
inside the chat.

Click `이 카드 선택` on the payment method you want. The payment selection
message is automatically sent to the chat.

### 4. Enter OTP

When the mock payment processor asks for an OTP, enter:

```text
123
```

### 5. Check the final receipt

After payment is complete, the final booking/payment result is available in the
demo UI. Use the `Final Payment Receipt` menu to review completed booking
details.

## Screenshots

These are actual screenshots from the demo.

### 1. Start Screen

![Start screen](docs/images/start.png)

### 2. Flight Search Request

![Flight search demo](docs/images/agent1.png)

### 3. Flight Selection Cards

![Flight selection](docs/images/flight_choice.png)

### 4. After Selecting a Flight

![Flight selected](docs/images/flight_choice_after.png)

### 5. Payment Card Selection

![Payment card selection](docs/images/card_choice.png)

### 6. After Selecting a Payment Card

![Payment card selected](docs/images/card_choice_after.png)

### 7. Enter OTP

![OTP number](docs/images/otp.png)

### 8. Flight Payment Completed

![Final finished](docs/images/finish.png)

### 9. Check the Final Payment Receipt

![Final payment receipt](docs/images/final_record.png)

## Demo Video

A demo video will be added here.

```markdown
[Demo video](docs/videos/flight-shopping-demo.mp4)
```

You can also link to a hosted video, such as YouTube, Google Drive, or a GitHub
Release asset.

```markdown
[Demo video](https://example.com/demo-video)
```

## Project Structure

Flight demo files:

```text
code/samples/python/scenarios/a2a/human-present/flights/
code/samples/python/src/roles/flight_shopping_agent/
code/samples/python/src/roles/flight_merchant_agent/
```

Custom UI patch:

```text
code/samples/python/scenarios/a2a/human-present/flights/patch_adk_ui.py
```

Windows compatibility patch:

```text
code/samples/python/scenarios/a2a/human-present/flights/sitecustomize_windows.py
```

Mock flight data and constraint filtering:

```text
code/samples/python/src/roles/flight_merchant_agent/sub_agents/catalog_agent.py
```

Flight search tool:

```text
code/samples/python/src/roles/flight_shopping_agent/subagents/flight_shopper/tools.py
```

Payment method selection tool:

```text
code/samples/python/src/roles/flight_shopping_agent/subagents/payment_method_collector/tools.py
```

AP2 cart model extension:

```text
code/sdk/python/ap2/models/cart.py
```

## Troubleshooting

### `Directory 'code/samples/python/src/roles' not found`

The script was run from a directory other than the repository root. Move to the
project root and run it again:

```powershell
cd "$env:USERPROFILE\Desktop\gcp\flight_2\Flight_Shopping_Agent"
```

### `WinError 10014` or only some ports are listening

On some Windows environments, Python/uvicorn can fail while opening local
sockets because of the default listen backlog. When that happens, one or more
demo processes on ports `8000` to `8003` may exit immediately.

The Windows `run.ps1` script automatically copies a compatibility patch into
`.venv\Lib\site-packages\sitecustomize.py` to cap `socket.listen()` backlog.

Patch source:

```text
code/samples/python/scenarios/a2a/human-present/flights/sitecustomize_windows.py
```

After startup, all four ports should be in the `Listen` state:

```powershell
Get-NetTCPConnection -LocalPort 8000,8001,8002,8003
```

If you delete and recreate `.venv`, the patch inside `.venv` is removed, but it
will be applied again the next time you run `run.ps1`.

## Notes

- This is a demo project. It does not book real flights or process real
  payments.
- Flights, payment methods, and OTP are mock data.
- The mock OTP value is `123`.
- Do not commit a real `.env` file.

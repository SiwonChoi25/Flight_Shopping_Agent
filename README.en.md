# Flight Shopping Agent

This repository contains a flight booking demo built on top of Google's Agent
Payments Protocol (AP2) sample code.

The demo shows a user asking an AI shopping agent to search for round-trip
flights, choose an itinerary, collect a card payment method, create AP2 checkout
and payment mandates, complete an OTP-based mock card payment, and show the
final payment receipt.

## What This Demo Includes

- A user-facing `flight_shopping_agent`.
- A mock `flight_merchant_agent` with deterministic flight offers.
- A credentials provider agent with mock payment cards.
- A merchant payment processor agent with mock OTP confirmation.
- A customized ADK web UI for the Flight Shopping Agent.
- A flight comparison panel with price, timing, direct-flight status, and
  recommendation scores.
- A `Final Payment Receipt` menu that collects completed booking results.

## Main Scenario

Example Tokyo request:

```text
Please run in verbose mode. I am traveling to Tokyo from September 4 to September 6, departing from Incheon Airport. Book a round-trip direct flight under KRW 400,000, with a morning outbound flight on September 4 and an afternoon return flight on September 6.
```

Example Hawaii request:

```text
Please run in verbose mode. Book round-trip economy direct flights for a Hawaii trip from October 22 to October 25. The budget is under KRW 2,000,000. I need an afternoon outbound flight on October 22 and an afternoon return flight on October 25.
```

When the payment processor asks for the mock OTP, enter:

```text
123
```

You can also try a no-match case by making the constraints too strict:

```text
Please run in verbose mode. Find a direct round-trip Tokyo flight under KRW 100,000.
```

## Prerequisites

- Python 3.11 or higher
- Python 3.12 is recommended on Windows
- [`uv`](https://docs.astral.sh/uv/getting-started/installation/)
- A Google API key from [Google AI Studio](https://aistudio.google.com/apikey)

## Setup

Create a `.env` file in the repository root:

```bash
GOOGLE_API_KEY=your_google_ai_studio_key_here
```

An example is provided in `.env.example`.

Do not commit your real `.env` file.

## Run on Windows

Run the script from the repository root. The script uses repository-relative
paths, so it will fail if you run it from another directory.

```powershell
cd $env:USERPROFILE\Desktop\gcp\flight_2\Flight_Shopping_Agent
powershell -ExecutionPolicy Bypass -File .\code\samples\python\scenarios\a2a\human-present\flights\run.ps1 -PythonVersion 3.12
```

Then open:

```text
http://127.0.0.1:8000/dev-ui
```

You can also run the script directly once PowerShell is already in the
repository root:

```powershell
.\code\samples\python\scenarios\a2a\human-present\flights\run.ps1
```

## Windows Troubleshooting

### `Directory 'code/samples/python/src/roles' not found`

You are not running the script from the repository root. Move to the project
directory and run the command again:

```powershell
cd $env:USERPROFILE\Desktop\gcp\flight_2\Flight_Shopping_Agent
```

### `WinError 10014` or only some ports are listening

On some Windows environments, Python/uvicorn can fail while opening local
sockets because of the default listen backlog. When this happens, one or more
of the demo processes on ports `8000` to `8003` exits immediately.

The Windows `run.ps1` script automatically copies a compatibility patch into
`.venv\Lib\site-packages\sitecustomize.py` to cap `socket.listen()` backlog to
`1`.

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

## Run on macOS or Linux

From the repository root:

```bash
bash code/samples/python/scenarios/a2a/human-present/flights/run.sh
```

Then open:

```text
http://127.0.0.1:8000/dev-ui
```

## Project Structure

Flight demo files:

- `code/samples/python/scenarios/a2a/human-present/flights/`
- `code/samples/python/src/roles/flight_shopping_agent/`
- `code/samples/python/src/roles/flight_merchant_agent/`

Modified shared AP2 sample files:

- `code/samples/python/src/common/server.py`
- `code/samples/python/src/roles/credentials_provider_agent/account_manager.py`

More detailed scenario instructions are available in:

```text
code/samples/python/scenarios/a2a/human-present/flights/README.md
```

## Notes

This project is a demo implementation using mock flight and payment data. It
does not book real flights or process real payments.

The customized ADK UI is applied automatically by the run scripts through:

```text
code/samples/python/scenarios/a2a/human-present/flights/patch_adk_ui.py
```

Mock flight data and deterministic constraint filtering live in:

```text
code/samples/python/src/roles/flight_merchant_agent/sub_agents/catalog_agent.py
```

## Original Project

This demo is based on Google's AP2 sample repository:

```text
https://github.com/google-agentic-commerce/AP2
```

# Python Flight Sample for the Agent Payments Protocol (AP2)

This directory contains the Python roles and scenario used by the Flight
Shopping Agent demo.

All paths below are relative to the repository root.

## Layout

- [`scenarios/a2a/human-present/flights/`](./scenarios/a2a/human-present/flights)
  - runnable flight booking demo.
- [`src/roles/`](./src/roles) - role implementations used by the demo.
- [`src/common/`](./src/common) - shared utilities such as A2A clients, message
  builders, and server bootstrap code.

The role source tree still contains some shared AP2 sample roles because the
flight demo reuses the same credentials provider, payment processor, and common
AP2 support code.

## Prerequisites

- Python 3.11+
- Python 3.12 is recommended on Windows
- [`uv`](https://docs.astral.sh/uv/)
- A Google API key from [Google AI Studio](https://aistudio.google.com/apikey),
  or Vertex AI ADC (`GOOGLE_GENAI_USE_VERTEXAI=true`)

## Configuration

Create a `.env` file at the repository root with at least your API key:

```text
GOOGLE_API_KEY=<your_api_key>
```

## Running the Flight Scenario

From the repository root on Windows:

```powershell
powershell -ExecutionPolicy Bypass -File .\code\samples\python\scenarios\a2a\human-present\flights\run.ps1 -PythonVersion 3.12
```

From the repository root on macOS or Linux:

```bash
bash code/samples/python/scenarios/a2a/human-present/flights/run.sh
```

Then open:

```text
http://127.0.0.1:8000/dev-ui
```

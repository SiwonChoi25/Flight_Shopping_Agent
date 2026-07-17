# AP2 Flight Booking Demo

This sample adapts the AP2 human-present card payment scenario into a mock
round-trip flight booking flow.

The demo starts four local services:

- `flight_shopping_agent`: the user-facing booking agent.
- `flight_merchant_agent`: the mock airline/travel merchant.
- `credentials_provider_agent`: the mock wallet/card provider.
- `merchant_payment_processor_agent`: the mock card payment processor.

The run scripts also apply a small idempotent ADK dev UI patch so a fresh clone
shows the customized Flight Shopping Agent UI, hides unused agent controls, and
adds the final payment receipt menu.

## Setup

Install `uv`, then create a `.env` file in the repository root:

```bash
GOOGLE_API_KEY=your_google_ai_studio_key_here
```

You can also use Vertex AI instead:

```bash
GOOGLE_GENAI_USE_VERTEXAI=true
```

Do not commit your real `.env` file.

## Run on Windows

From the repository root:

```powershell
.\code\samples\python\scenarios\a2a\human-present\flights\run.ps1
```

Open:

```text
http://localhost:8000/dev-ui
```

## Run on macOS or Linux

From the repository root:

```bash
bash code/samples/python/scenarios/a2a/human-present/flights/run.sh
```

Open:

```text
http://localhost:8000/dev-ui
```

## Test Prompts

Tokyo scenario:

```text
Please run in verbose mode. I am traveling to Tokyo from September 4 to September 6, departing from Incheon Airport. Book a round-trip direct flight under KRW 400,000, with a morning outbound flight on September 4 and an afternoon return flight on September 6.
```

Hawaii scenario:

```text
Please run in verbose mode. Book round-trip economy direct flights for a Hawaii trip from October 22 to October 25. The budget is under KRW 2,000,000. I need an afternoon outbound flight on October 22 and an afternoon return flight on October 25.
```

When the payment processor asks for the mock OTP, enter:

```text
123
```

## Mock Data

The flight merchant agent uses deterministic mock flight offers, including:

- Seoul/Incheon to Tokyo round trips for September 4-6.
- Seoul/Incheon to Hawaii round trips for October 22-25.
- Additional routes and price points for filtering by destination, date,
  cabin, direct-flight preference, departure time, return time, and budget.

The credentials provider includes multiple mock card payment methods for the
checkout flow.

## Expected Flow

1. The user asks the flight shopping agent to book a round-trip itinerary.
2. The shopping agent asks the flight merchant agent for matching offers.
3. The user selects an itinerary.
4. The credentials provider returns eligible card payment methods.
5. The shopping agent creates AP2 checkout and payment mandates.
6. The payment processor requests the mock OTP.
7. The user enters `123`.
8. Payment succeeds and the final booking receipt is shown in the agent chat and
   in the final payment receipt menu.

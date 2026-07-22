# Code

All source code used by this Flight Shopping Agent demo lives here.

## `sdk/` - AP2 SDK

The Python AP2 SDK is at [`sdk/python/ap2/`](sdk/python/ap2/) and is exposed by
the root [`pyproject.toml`](../pyproject.toml) as `import ap2`.

It contains:

- `sdk/python/ap2/models/` - Pydantic models for carts, mandates, receipts, and
  payment requests.
- `sdk/python/ap2/schemas/` - canonical JSON Schemas and the generator used to
  emit Python models in `sdk/python/ap2/sdk/generated/`.
- `sdk/python/ap2/sdk/` - runtime SDK utilities for mandates, chain
  verification, SD-JWT helpers, constraints, and disclosure metadata.
- `sdk/python/ap2/tests/` - unit tests for the SDK.

## `samples/` - Flight Demo Implementation

Only the Python flight booking demo is kept in this repository:

- [`samples/python/`](samples/python/) - Python roles and the flight scenario.
- [`samples/certs/`](samples/certs/) - test CA and leaf certificates used by the
  samples for SD-JWT trust verification.

The active runnable scenario is:

```text
samples/python/scenarios/a2a/human-present/flights/
```

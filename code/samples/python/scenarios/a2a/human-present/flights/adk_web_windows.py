"""Run ADK web with a Windows-safe asyncio loop policy."""

import asyncio
import sys

from google.adk.cli import main


if sys.platform == "win32":
  asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


if __name__ == "__main__":
  main()

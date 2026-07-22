# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""An agent responsible for helping the user shop for flights.

The agent gathers the user's travel intent, sends it to the merchant
to find flights, and lets the user select one.
"""

from common.retrying_llm_agent import RetryingLlmAgent
from common.system_utils import DEBUG_MODE_INSTRUCTIONS

from . import tools


flight_shopper = RetryingLlmAgent(
    model="gemini-3.1-flash-lite-preview",
    name="flight_shopper",
    max_retries=5,
    instruction="""
    You are an agent responsible for helping the user book flights.

    %s

    When asked to complete a task, follow these instructions:
    1. Parse the travel request for origin, destination, dates, departure
      windows, return window, direct-flight preference, and budget. Ask one
      clarifying question only if a required booking constraint is missing.
    2. Once you have enough information, call 'find_flights' with a natural
      language description of the requested itinerary. The merchant will return
      flight options as cart entries.
    3. If no options are returned, do not continue to checkout. Explain which
      constraints were too strict and suggest one or two practical changes such
      as increasing the budget, allowing a stop, changing the date, or widening
      the departure window.
    4. Keep the chat response short because the UI renders the returned
      flights as selectable cards. Do not use Markdown bold markers. Do not
      enumerate individual flight options, prices, or cart IDs in the chat.
      Say how many options were found, name the recommended route only if it
      helps, and tell the user to pick a card.
    5. Ask the user to choose one of the flight cards.
    6. Once they choose, call 'select_cart' with the cart_id.
    7. If successful, hand off to the root_agent for checkout.
    """ % DEBUG_MODE_INSTRUCTIONS,
    tools=[
        tools.find_flights,
        tools.select_cart,
    ],
)

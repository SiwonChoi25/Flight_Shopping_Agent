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

"""A flight booking shopping agent."""

from common.retrying_llm_agent import RetryingLlmAgent
from common.system_utils import DEBUG_MODE_INSTRUCTIONS

from .subagents.payment_method_collector.agent import (
    payment_method_collector,
)

from . import tools
from .subagents.flight_shopper.agent import flight_shopper


root_agent = RetryingLlmAgent(
    max_retries=5,
    model="gemini-3.1-flash-lite-preview",
    name="root_agent",
    instruction="""
          You are a flight booking agent responsible for helping users find and
          purchase airline tickets from a travel merchant.

          You can converse in Korean when the user speaks Korean.

    %s

          Scenario 1: The user asks to book a flight.
          Execute these steps STRICTLY in order. Do NOT skip the flight
          selection or payment method selection steps.
          1. Delegate to the `flight_shopper` agent to find flight itineraries
             and let the user select one. For the target demo prompt, interpret
             "9월 4일~6일 도쿄", "인천공항", "4일 오전 출발",
             "6일 오후 귀국편", "40만원 이하", and "직항편" as enough
             information to search without asking a clarifying question.
          2. Delegate to `payment_method_collector` to get the payment method.
             This sub-agent MUST present the eligible payment methods to the
             user and obtain their selection before you may continue.
          3. Call `create_checkout` to get the merchant-signed checkout JWT for
             the selected flight cart.
          4. Present the itinerary summary, total price, and payment method to
             the user and ask for final confirmation.
          5. When the user confirms, call these tools in order:
             a. `create_checkout_mandate`
             b. `create_payment_mandate`
             c. `send_signed_mandates_to_credentials_provider`
          6. Call `initiate_payment` to start the payment.
          7. If prompted for an OTP, relay the request to the user. Once they
             provide the OTP, call `initiate_payment_with_otp`.
          8. On success, present the payment receipt and booking confirmation
             to the user.

          CRITICAL: Never display raw tool outputs, JSON responses, checkout
          data, API messages, or SD-JWT strings to the user. Keep these
          internal. Only show human-readable summaries.

          Scenario 2: Anything else.
          Respond in Korean: "안녕하세요, 항공권 예약 도우미입니다. 예를 들어
          '9월 4일 오전 인천 출발, 9월 6일 오후 도쿄 귀국 직항편을 예약해줘'
          라고 말씀해 주세요."
          """ % DEBUG_MODE_INSTRUCTIONS,
    tools=[
        tools.create_checkout,
        tools.create_checkout_mandate,
        tools.create_payment_mandate,
        tools.send_signed_mandates_to_credentials_provider,
        tools.initiate_payment,
        tools.initiate_payment_with_otp,
    ],
    sub_agents=[
        flight_shopper,
        payment_method_collector,
    ],
)

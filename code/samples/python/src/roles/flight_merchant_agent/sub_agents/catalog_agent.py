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

"""A mock flight catalog for the human-present flight purchase demo."""

import re

from typing import Any

from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import DataPart, Part, Task, TextPart
from ap2.models.cart import CART_DATA_KEY, Cart
from common import message_utils

from .. import storage


_DESTINATION_ALIASES = {
    "tokyo": {"tokyo", "nrt", "hnd", "narita", "haneda", "도쿄", "나리타", "하네다"},
    "hawaii": {"hawaii", "honolulu", "hnl", "하와이", "호놀룰루"},
    "osaka": {"osaka", "kix", "오사카", "간사이"},
    "fukuoka": {"fukuoka", "fuk", "후쿠오카"},
    "bangkok": {"bangkok", "bkk", "방콕"},
    "singapore": {"singapore", "sin", "싱가포르"},
    "taipei": {"taipei", "tpe", "타이베이", "대만"},
    "los angeles": {"los angeles", "la", "lax", "엘에이", "로스앤젤레스"},
    "san francisco": {"san francisco", "sfo", "샌프란시스코"},
    "paris": {"paris", "cdg", "파리"},
    "london": {"london", "lhr", "런던"},
    "jeju": {"jeju", "cju", "제주", "제주도"},
}


_FLIGHT_OFFERS: list[dict[str, Any]] = [
    {
        "cart_id": "flight_icn_nrt_direct_001",
        "item_label": (
            "ICN-NRT round trip, direct: Sep 4 09:20-11:40, "
            "Sep 6 16:35-19:10, economy, 1 adult"
        ),
        "amount": 372000,
        "currency": "KRW",
        "details": {
            "destination": "tokyo",
            "route": "ICN-NRT",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Sep 4",
            "return_date": "Sep 6",
            "outbound_departure": "09:20",
            "return_departure": "16:35",
            "outbound_window": "morning",
            "return_window": "afternoon",
            "duration_minutes": 155,
            "score": 94,
            "recommendation": "Best balance of budget, direct routing, and requested time windows.",
        },
    },
    {
        "cart_id": "flight_icn_hnd_direct_002",
        "item_label": (
            "ICN-HND round trip, direct: Sep 4 10:10-12:25, "
            "Sep 6 17:45-20:20, economy, 1 adult"
        ),
        "amount": 398000,
        "currency": "KRW",
        "details": {
            "destination": "tokyo",
            "route": "ICN-HND",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Sep 4",
            "return_date": "Sep 6",
            "outbound_departure": "10:10",
            "return_departure": "17:45",
            "outbound_window": "morning",
            "return_window": "afternoon",
            "duration_minutes": 150,
            "score": 90,
            "recommendation": "Most convenient Tokyo airport, but close to the budget ceiling.",
        },
    },
    {
        "cart_id": "flight_icn_nrt_direct_003",
        "item_label": (
            "ICN-NRT round trip, direct: Sep 4 08:05-10:30, "
            "Sep 6 15:10-17:45, economy light, 1 adult"
        ),
        "amount": 349000,
        "currency": "KRW",
        "details": {
            "destination": "tokyo",
            "route": "ICN-NRT",
            "stops": 0,
            "cabin": "economy light",
            "outbound_date": "Sep 4",
            "return_date": "Sep 6",
            "outbound_departure": "08:05",
            "return_departure": "15:10",
            "outbound_window": "morning",
            "return_window": "afternoon",
            "duration_minutes": 160,
            "score": 91,
            "recommendation": "Lowest Tokyo fare, with a slightly earlier outbound departure.",
        },
    },
    {
        "cart_id": "flight_icn_hnl_direct_101",
        "item_label": (
            "ICN-HNL round trip, direct: Oct 22 14:30-04:10, "
            "Oct 25 15:20-20:05+1, economy, 1 adult"
        ),
        "amount": 1820000,
        "currency": "KRW",
        "details": {
            "destination": "hawaii",
            "route": "ICN-HNL",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Oct 22",
            "return_date": "Oct 25",
            "outbound_departure": "14:30",
            "return_departure": "15:20",
            "outbound_window": "afternoon",
            "return_window": "afternoon",
            "duration_minutes": 520,
            "score": 95,
            "recommendation": "Strong Hawaii match under budget with both requested time windows.",
        },
    },
    {
        "cart_id": "flight_icn_hnl_direct_102",
        "item_label": (
            "ICN-HNL round trip, direct: Oct 22 18:45-08:35, "
            "Oct 25 16:40-21:30+1, economy saver, 1 adult"
        ),
        "amount": 1945000,
        "currency": "KRW",
        "details": {
            "destination": "hawaii",
            "route": "ICN-HNL",
            "stops": 0,
            "cabin": "economy saver",
            "outbound_date": "Oct 22",
            "return_date": "Oct 25",
            "outbound_departure": "18:45",
            "return_departure": "16:40",
            "outbound_window": "evening",
            "return_window": "afternoon",
            "duration_minutes": 525,
            "score": 87,
            "recommendation": "Under budget, but outbound is later than the afternoon preference.",
        },
    },
    {
        "cart_id": "flight_icn_hnl_1stop_105",
        "item_label": (
            "ICN-HNL round trip, 1 stop via NRT: Oct 22 15:10-07:35, "
            "Oct 25 13:40-22:15+1, economy, 1 adult"
        ),
        "amount": 1580000,
        "currency": "KRW",
        "details": {
            "destination": "hawaii",
            "route": "ICN-NRT-HNL",
            "stops": 1,
            "cabin": "economy",
            "outbound_date": "Oct 22",
            "return_date": "Oct 25",
            "outbound_departure": "15:10",
            "return_departure": "13:40",
            "outbound_window": "afternoon",
            "return_window": "afternoon",
            "duration_minutes": 705,
            "score": 74,
            "recommendation": "Cheapest Hawaii option, but it requires one stop.",
        },
    },
    {
        "cart_id": "flight_icn_kix_direct_201",
        "item_label": (
            "ICN-KIX round trip, direct: Sep 4 12:40-14:25, "
            "Sep 6 18:20-20:15, economy, 1 adult"
        ),
        "amount": 286000,
        "currency": "KRW",
        "details": {
            "destination": "osaka",
            "route": "ICN-KIX",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Sep 4",
            "return_date": "Sep 6",
            "outbound_departure": "12:40",
            "return_departure": "18:20",
            "outbound_window": "afternoon",
            "return_window": "evening",
            "duration_minutes": 110,
            "score": 86,
            "recommendation": "Good Osaka price with direct flights.",
        },
    },
    {
        "cart_id": "flight_icn_fuk_direct_202",
        "item_label": (
            "ICN-FUK round trip, direct: Sep 4 07:55-09:20, "
            "Sep 6 16:10-17:35, economy, 1 adult"
        ),
        "amount": 241000,
        "currency": "KRW",
        "details": {
            "destination": "fukuoka",
            "route": "ICN-FUK",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Sep 4",
            "return_date": "Sep 6",
            "outbound_departure": "07:55",
            "return_departure": "16:10",
            "outbound_window": "morning",
            "return_window": "afternoon",
            "duration_minutes": 85,
            "score": 89,
            "recommendation": "Shortest itinerary in the catalog with a low fare.",
        },
    },
    {
        "cart_id": "flight_icn_bkk_direct_301",
        "item_label": (
            "ICN-BKK round trip, direct: Nov 12 09:35-13:45, "
            "Nov 16 22:20-05:55+1, economy, 1 adult"
        ),
        "amount": 512000,
        "currency": "KRW",
        "details": {
            "destination": "bangkok",
            "route": "ICN-BKK",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Nov 12",
            "return_date": "Nov 16",
            "outbound_departure": "09:35",
            "return_departure": "22:20",
            "outbound_window": "morning",
            "return_window": "evening",
            "duration_minutes": 370,
            "score": 88,
            "recommendation": "Direct Bangkok option with a morning outbound flight.",
        },
    },
    {
        "cart_id": "flight_icn_sin_direct_302",
        "item_label": (
            "ICN-SIN round trip, direct: Nov 12 16:45-22:25, "
            "Nov 16 14:30-22:05, economy, 1 adult"
        ),
        "amount": 638000,
        "currency": "KRW",
        "details": {
            "destination": "singapore",
            "route": "ICN-SIN",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Nov 12",
            "return_date": "Nov 16",
            "outbound_departure": "16:45",
            "return_departure": "14:30",
            "outbound_window": "afternoon",
            "return_window": "afternoon",
            "duration_minutes": 395,
            "score": 90,
            "recommendation": "Clean Singapore match with both flights in the requested afternoon window.",
        },
    },
    {
        "cart_id": "flight_icn_tpe_direct_303",
        "item_label": (
            "ICN-TPE round trip, direct: Oct 3 11:15-13:05, "
            "Oct 6 17:50-21:25, economy, 1 adult"
        ),
        "amount": 326000,
        "currency": "KRW",
        "details": {
            "destination": "taipei",
            "route": "ICN-TPE",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Oct 3",
            "return_date": "Oct 6",
            "outbound_departure": "11:15",
            "return_departure": "17:50",
            "outbound_window": "morning",
            "return_window": "afternoon",
            "duration_minutes": 170,
            "score": 87,
            "recommendation": "Reliable Taipei direct fare under common weekend-trip budgets.",
        },
    },
    {
        "cart_id": "flight_icn_lax_direct_401",
        "item_label": (
            "ICN-LAX round trip, direct: Dec 10 14:40-08:30, "
            "Dec 17 12:10-18:00+1, economy, 1 adult"
        ),
        "amount": 1280000,
        "currency": "KRW",
        "details": {
            "destination": "los angeles",
            "route": "ICN-LAX",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Dec 10",
            "return_date": "Dec 17",
            "outbound_departure": "14:40",
            "return_departure": "12:10",
            "outbound_window": "afternoon",
            "return_window": "afternoon",
            "duration_minutes": 660,
            "score": 92,
            "recommendation": "Best US West Coast fare with direct service.",
        },
    },
    {
        "cart_id": "flight_icn_sfo_direct_402",
        "item_label": (
            "ICN-SFO round trip, direct: Dec 10 16:00-09:45, "
            "Dec 17 13:25-19:20+1, economy, 1 adult"
        ),
        "amount": 1215000,
        "currency": "KRW",
        "details": {
            "destination": "san francisco",
            "route": "ICN-SFO",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Dec 10",
            "return_date": "Dec 17",
            "outbound_departure": "16:00",
            "return_departure": "13:25",
            "outbound_window": "afternoon",
            "return_window": "afternoon",
            "duration_minutes": 650,
            "score": 91,
            "recommendation": "Strong San Francisco option and the lowest long-haul US fare.",
        },
    },
    {
        "cart_id": "flight_icn_cdg_direct_501",
        "item_label": (
            "ICN-CDG round trip, direct: Jan 8 12:20-18:30, "
            "Jan 15 21:00-16:45+1, economy, 1 adult"
        ),
        "amount": 1490000,
        "currency": "KRW",
        "details": {
            "destination": "paris",
            "route": "ICN-CDG",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Jan 8",
            "return_date": "Jan 15",
            "outbound_departure": "12:20",
            "return_departure": "21:00",
            "outbound_window": "afternoon",
            "return_window": "evening",
            "duration_minutes": 760,
            "score": 90,
            "recommendation": "Direct Paris option with a strong fare for Europe.",
        },
    },
    {
        "cart_id": "flight_icn_lhr_direct_502",
        "item_label": (
            "ICN-LHR round trip, direct: Jan 8 10:50-16:45, "
            "Jan 15 19:35-15:25+1, economy, 1 adult"
        ),
        "amount": 1535000,
        "currency": "KRW",
        "details": {
            "destination": "london",
            "route": "ICN-LHR",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Jan 8",
            "return_date": "Jan 15",
            "outbound_departure": "10:50",
            "return_departure": "19:35",
            "outbound_window": "morning",
            "return_window": "evening",
            "duration_minutes": 745,
            "score": 88,
            "recommendation": "Direct London itinerary with a morning outbound departure.",
        },
    },
    {
        "cart_id": "flight_gmp_cju_direct_601",
        "item_label": (
            "GMP-CJU round trip, direct: Aug 14 08:30-09:40, "
            "Aug 17 18:15-19:25, economy, 1 adult"
        ),
        "amount": 164000,
        "currency": "KRW",
        "details": {
            "destination": "jeju",
            "route": "GMP-CJU",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Aug 14",
            "return_date": "Aug 17",
            "outbound_departure": "08:30",
            "return_departure": "18:15",
            "outbound_window": "morning",
            "return_window": "evening",
            "duration_minutes": 70,
            "score": 93,
            "recommendation": "Good Jeju weekend timing with a low domestic fare.",
        },
    },
    {
        "cart_id": "flight_gmp_cju_direct_602",
        "item_label": (
            "GMP-CJU round trip, direct: Aug 14 13:10-14:20, "
            "Aug 17 16:25-17:35, economy, 1 adult"
        ),
        "amount": 142000,
        "currency": "KRW",
        "details": {
            "destination": "jeju",
            "route": "GMP-CJU",
            "stops": 0,
            "cabin": "economy",
            "outbound_date": "Aug 14",
            "return_date": "Aug 17",
            "outbound_departure": "13:10",
            "return_departure": "16:25",
            "outbound_window": "afternoon",
            "return_window": "afternoon",
            "duration_minutes": 70,
            "score": 91,
            "recommendation": "Lowest Jeju fare with both flights in the afternoon.",
        },
    },
]


async def find_items_workflow(
    data_parts: list[dict[str, Any]],
    updater: TaskUpdater,
    current_task: Task | None,
) -> None:
  """Find flights and return them as AP2 Cart objects."""
  catalog_search = message_utils.find_data_part("catalog_search", data_parts)
  if not catalog_search:
    error_message = updater.new_agent_message(
        parts=[Part(root=TextPart(text="Missing catalog_search."))]
    )
    await updater.failed(message=error_message)
    return

  offers = _filter_offers(catalog_search)
  if not offers:
    await updater.add_artifact([
        Part(
            root=DataPart(
                data={
                    "flight_search_summary": {
                        "catalog_search": catalog_search,
                        "result_count": 0,
                        "message": (
                            "No mock flight offers match every requested "
                            "constraint. Try a higher budget, a different "
                            "date, or allowing a stop."
                        ),
                    }
                }
            )
        )
    ])
    await updater.add_artifact([
        Part(root=DataPart(data={"risk_data": _collect_risk_data(updater)})),
    ])
    await updater.complete()
    return

  for offer in offers:
    cart = Cart(**offer)
    storage.set_cart_data(cart.cart_id, cart.model_dump(mode="json"))
    await updater.add_artifact(
        [Part(root=DataPart(data={CART_DATA_KEY: cart.model_dump(mode="json")}))]
    )

  await updater.add_artifact([
      Part(
          root=DataPart(
              data={
                  "flight_search_summary": {
                      "catalog_search": catalog_search,
                      "result_count": len(offers),
                      "destinations": sorted(
                          {offer["details"]["destination"] for offer in offers}
                      ),
                  }
              }
          )
      ),
      Part(root=DataPart(data={"risk_data": _collect_risk_data(updater)})),
  ])
  await updater.complete()


def _filter_offers(catalog_search: str) -> list[dict[str, Any]]:
  query = catalog_search.lower()
  destination = _detect_destination(query)
  budget = _detect_budget_krw(query)
  direct_only = _wants_direct(query)
  outbound_window = _detect_window(query, ("outbound", "departure", "출발"))
  return_window = _detect_window(query, ("return", "귀국", "복귀"))

  offers = []
  for offer in _FLIGHT_OFFERS:
    details = offer["details"]
    if destination and details["destination"] != destination:
      continue
    if budget is not None and offer["amount"] > budget:
      continue
    if direct_only and details["stops"] != 0:
      continue
    if outbound_window and details["outbound_window"] != outbound_window:
      continue
    if return_window and details["return_window"] != return_window:
      continue
    offers.append(offer)

  if not destination and not offers:
    return sorted(_FLIGHT_OFFERS, key=lambda item: item["details"]["score"], reverse=True)[:6]
  return sorted(offers, key=lambda item: (-item["details"]["score"], item["amount"]))


def _detect_destination(query: str) -> str | None:
  for destination, aliases in _DESTINATION_ALIASES.items():
    if any(alias in query for alias in aliases):
      return destination
  return None


def _detect_budget_krw(query: str) -> int | None:
  patterns = [
      (r"(\d+(?:\.\d+)?)\s*만\s*원", 10000),
      (r"(\d+(?:\.\d+)?)\s*만원", 10000),
      (r"krw\s*([\d,]+)", 1),
      (r"([\d,]+)\s*krw", 1),
      (r"([\d,]+)\s*원", 1),
  ]
  budgets = []
  for pattern, multiplier in patterns:
    for match in re.finditer(pattern, query):
      number = float(match.group(1).replace(",", ""))
      budgets.append(int(number * multiplier))
  return max(budgets) if budgets else None


def _wants_direct(query: str) -> bool:
  return any(token in query for token in ("direct", "nonstop", "non-stop", "직항"))


def _detect_window(query: str, anchors: tuple[str, ...]) -> str | None:
  windows = {
      "morning": ("morning", "오전", "아침"),
      "afternoon": ("afternoon", "오후", "낮"),
      "evening": ("evening", "night", "저녁", "밤"),
  }
  anchor_positions = [query.find(anchor) for anchor in anchors if anchor in query]
  if not anchor_positions:
    for window, tokens in windows.items():
      if any(token in query for token in tokens):
        return window
    return None

  best_window = None
  best_distance = None
  for window, tokens in windows.items():
    for token in tokens:
      for match in re.finditer(re.escape(token), query):
        distance = min(abs(match.start() - anchor) for anchor in anchor_positions)
        if best_distance is None or distance < best_distance:
          best_window = window
          best_distance = distance
  return best_window


def _collect_risk_data(updater: TaskUpdater) -> str:
  risk_data = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...fake_flight_risk_data"
  storage.set_risk_data(updater.context_id, risk_data)
  return risk_data

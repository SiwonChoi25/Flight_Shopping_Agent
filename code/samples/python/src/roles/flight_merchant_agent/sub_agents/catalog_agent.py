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

"""A mock flight catalog for the human-present card purchase demo."""

from typing import Any

from a2a.server.tasks.task_updater import TaskUpdater
from a2a.types import DataPart, Part, Task, TextPart
from ap2.models.cart import CART_DATA_KEY, Cart
from common import message_utils

from .. import storage


_FLIGHT_OFFERS = [
    {
        "cart_id": "flight_icn_nrt_direct_001",
        "item_label": (
            "ICN-NRT round trip, direct: Sep 4 09:20-11:40, "
            "Sep 6 16:35-19:10, economy, 1 adult"
        ),
        "amount": 372000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_hnd_direct_002",
        "item_label": (
            "ICN-HND round trip, direct: Sep 4 10:10-12:25, "
            "Sep 6 17:45-20:20, economy, 1 adult"
        ),
        "amount": 398000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_nrt_direct_003",
        "item_label": (
            "ICN-NRT round trip, direct: Sep 4 08:05-10:30, "
            "Sep 6 15:10-17:45, economy light, 1 adult"
        ),
        "amount": 349000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_hnl_direct_101",
        "item_label": (
            "ICN-HNL round trip, direct: Oct 22 14:30-04:10, "
            "Oct 25 15:20-20:05+1, economy, 1 adult"
        ),
        "amount": 1820000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_hnl_direct_102",
        "item_label": (
            "ICN-HNL round trip, direct: Oct 22 18:45-08:35, "
            "Oct 25 16:40-21:30+1, economy saver, 1 adult"
        ),
        "amount": 1945000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_hnl_direct_103",
        "item_label": (
            "ICN-HNL round trip, direct: Oct 22 13:15-03:00, "
            "Oct 25 14:25-19:10+1, economy flex, 1 adult"
        ),
        "amount": 1990000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_hnl_direct_104",
        "item_label": (
            "ICN-HNL round trip, direct: Oct 22 21:05-10:55, "
            "Oct 25 15:55-20:45+1, economy, 1 adult"
        ),
        "amount": 1760000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_hnl_1stop_105",
        "item_label": (
            "ICN-HNL round trip, 1 stop via NRT: Oct 22 15:10-07:35, "
            "Oct 25 13:40-22:15+1, economy, 1 adult"
        ),
        "amount": 1580000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_hnl_direct_106",
        "item_label": (
            "ICN-HNL round trip, direct: Oct 22 16:20-06:05, "
            "Oct 25 18:30-23:15+1, premium economy, 1 adult"
        ),
        "amount": 2450000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_kix_direct_201",
        "item_label": (
            "ICN-KIX round trip, direct: Sep 4 12:40-14:25, "
            "Sep 6 18:20-20:15, economy, 1 adult"
        ),
        "amount": 286000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_fuk_direct_202",
        "item_label": (
            "ICN-FUK round trip, direct: Sep 4 07:55-09:20, "
            "Sep 6 16:10-17:35, economy, 1 adult"
        ),
        "amount": 241000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_bkk_direct_301",
        "item_label": (
            "ICN-BKK round trip, direct: Nov 12 09:35-13:45, "
            "Nov 16 22:20-05:55+1, economy, 1 adult"
        ),
        "amount": 512000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_sin_direct_302",
        "item_label": (
            "ICN-SIN round trip, direct: Nov 12 16:45-22:25, "
            "Nov 16 14:30-22:05, economy, 1 adult"
        ),
        "amount": 638000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_tpe_direct_303",
        "item_label": (
            "ICN-TPE round trip, direct: Oct 3 11:15-13:05, "
            "Oct 6 17:50-21:25, economy, 1 adult"
        ),
        "amount": 326000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_lax_direct_401",
        "item_label": (
            "ICN-LAX round trip, direct: Dec 10 14:40-08:30, "
            "Dec 17 12:10-18:00+1, economy, 1 adult"
        ),
        "amount": 1280000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_sfo_direct_402",
        "item_label": (
            "ICN-SFO round trip, direct: Dec 10 16:00-09:45, "
            "Dec 17 13:25-19:20+1, economy, 1 adult"
        ),
        "amount": 1215000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_cdg_direct_501",
        "item_label": (
            "ICN-CDG round trip, direct: Jan 8 12:20-18:30, "
            "Jan 15 21:00-16:45+1, economy, 1 adult"
        ),
        "amount": 1490000,
        "currency": "KRW",
    },
    {
        "cart_id": "flight_icn_lhr_direct_502",
        "item_label": (
            "ICN-LHR round trip, direct: Jan 8 10:50-16:45, "
            "Jan 15 19:35-15:25+1, economy, 1 adult"
        ),
        "amount": 1535000,
        "currency": "KRW",
    },
]


async def find_items_workflow(
    data_parts: list[dict[str, Any]],
    updater: TaskUpdater,
    current_task: Task | None,
) -> None:
  """Find flights and return them as AP2 Cart objects.

  Use this tool only when the request says 'find products' or contains
  'catalog_search'. The demo catalog is intentionally deterministic so the
  sample can be run without a live airline API.
  """
  catalog_search = message_utils.find_data_part("catalog_search", data_parts)
  if not catalog_search:
    error_message = updater.new_agent_message(
        parts=[Part(root=TextPart(text="Missing catalog_search."))]
    )
    await updater.failed(message=error_message)
    return

  for offer in _FLIGHT_OFFERS:
    cart = Cart(**offer)
    storage.set_cart_data(cart.cart_id, cart.model_dump())
    await updater.add_artifact(
        [Part(root=DataPart(data={CART_DATA_KEY: cart.model_dump()}))]
    )

  risk_data = _collect_risk_data(updater)
  await updater.add_artifact([
      Part(root=DataPart(data={"risk_data": risk_data})),
  ])
  await updater.complete()


def _collect_risk_data(updater: TaskUpdater) -> str:
  risk_data = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...fake_flight_risk_data"
  storage.set_risk_data(updater.context_id, risk_data)
  return risk_data

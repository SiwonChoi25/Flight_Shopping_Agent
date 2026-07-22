"""Patch the installed ADK dev UI for the flight booking demo.

The demo intentionally keeps Google ADK as a dependency instead of vendoring it.
This script applies a small, idempotent runtime patch to the installed package
after `uv sync` so a fresh clone gets the same UI as the local demo:

* show only flight_shopping_agent in /list-apps
* expose /ap2/final-payment-results for the receipt menu
* expose /ap2/flight-options for the flight comparison view
* expose /ap2/payment-options for the payment method picker
* replace the Eval tab with a final payment receipt view
* hide the agent selector and create/edit controls in the dev UI
"""

from __future__ import annotations

import importlib
import re
from pathlib import Path


FIXED_LIST_APPS = '''    @app.get("/list-apps")
    async def list_apps(
        detailed: bool = Query(
            default=False, description="Return detailed app information"
        )
    ) -> list[str] | ListAppsResponse:
      fixed_app_name = os.environ.get("ADK_FIXED_APP_NAME", "flight_shopping_agent")
      if detailed:
        apps_info = self.agent_loader.list_agents_detailed()
        fixed_apps_info = [
            app for app in apps_info if app.get("name") == fixed_app_name
        ]
        if fixed_apps_info:
          apps_info = fixed_apps_info
        return ListAppsResponse(apps=[AppInfo(**app) for app in apps_info])
      apps = self.agent_loader.list_agents()
      return [fixed_app_name] if fixed_app_name in apps else apps
'''


ORIGINAL_LIST_APPS = '''    @app.get("/list-apps")
    async def list_apps(
        detailed: bool = Query(
            default=False, description="Return detailed app information"
        )
    ) -> list[str] | ListAppsResponse:
      if detailed:
        apps_info = self.agent_loader.list_agents_detailed()
        return ListAppsResponse(apps=[AppInfo(**app) for app in apps_info])
      return self.agent_loader.list_agents()
'''


FINAL_PAYMENT_RESULTS_ROUTE = '''
    @app.get("/ap2/final-payment-results", tags=[TAG_DEBUG])
    async def ap2_final_payment_results(
        app_name: str = "flight_shopping_agent", user_id: str = "user"
    ) -> dict[str, Any]:
      list_sessions_response = await self.session_service.list_sessions(
          app_name=app_name, user_id=user_id
      )

      def looks_like_payment_receipt(value: Any) -> bool:
        if not isinstance(value, dict):
          return False
        keys = set(value.keys())
        receipt_keys = {
            "payment_id",
            "payment_request_id",
            "psp_confirmation_id",
            "network_authorization_id",
            "network_confirmation_id",
        }
        if keys.intersection(receipt_keys):
          return True
        root = value.get("root")
        return isinstance(root, dict) and bool(set(root.keys()).intersection(receipt_keys))

      def collect_receipts(value: Any, source: str, receipts: list[dict[str, Any]]) -> None:
        seen = {
            json.dumps(item["data"], sort_keys=True, default=str)
            for item in receipts
        }

        def add(item_source: str, item_data: Any) -> None:
          key = json.dumps(item_data, sort_keys=True, default=str)
          if key not in seen:
            receipts.append({"source": item_source, "data": item_data})
            seen.add(key)

        def walk(obj: Any, path: str) -> None:
          if isinstance(obj, dict):
            for key, nested in obj.items():
              nested_path = f"{path}.{key}" if path else key
              if key in ("payment_receipt", "ap2.PaymentReceipt"):
                add(nested_path, nested)
              elif looks_like_payment_receipt(nested):
                add(nested_path, nested)
              walk(nested, nested_path)
          elif isinstance(obj, list):
            for index, nested in enumerate(obj):
              walk(nested, f"{path}[{index}]")

        walk(value, source)

      def receipt_signature(receipt: Any) -> str:
        if isinstance(receipt, dict):
          root = receipt.get("root") if isinstance(receipt.get("root"), dict) else receipt
          stable_keys = (
              "payment_id",
              "psp_confirmation_id",
              "network_confirmation_id",
              "network_authorization_id",
              "reference",
          )
          stable_values = [str(root.get(key, "")) for key in stable_keys]
          if any(stable_values):
            return "|".join(stable_values)
        return json.dumps(receipt, sort_keys=True, default=str)

      def booking_summary(state: dict[str, Any]) -> dict[str, Any] | None:
        checkout_data = state.get("checkout_data")
        chosen_cart_id = state.get("chosen_cart_id")
        if isinstance(checkout_data, dict):
          summary = {
              "cart_id": checkout_data.get("cart_id") or chosen_cart_id,
              "item_label": checkout_data.get("item_label"),
              "amount": checkout_data.get("amount"),
              "currency": checkout_data.get("currency"),
              "checkout_hash": checkout_data.get("checkout_hash"),
          }
          return {key: value for key, value in summary.items() if value is not None}
        available_carts = state.get("available_carts")
        if isinstance(available_carts, list) and chosen_cart_id:
          for cart in available_carts:
            if isinstance(cart, dict) and cart.get("cart_id") == chosen_cart_id:
              return cart
        return None

      results = []
      for session_summary in list_sessions_response.sessions:
        if session_summary.id.startswith(EVAL_SESSION_ID_PREFIX):
          continue
        session = await self.session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_summary.id,
        )
        if not session:
          continue
        session_data = session.model_dump(mode="json", exclude_none=True)
        receipts: list[dict[str, Any]] = []
        state = session_data.get("state") or {}
        for state_key in ("payment_receipt", "ap2.PaymentReceipt"):
          if state_key in state:
            receipts.append(
                {"source": f"state.{state_key}", "data": state[state_key]}
            )
        collect_receipts(session_data.get("events", []), "events", receipts)
        deduped_receipts = []
        seen_receipt_signatures = set()
        for receipt in receipts:
          signature = receipt_signature(receipt["data"])
          if signature not in seen_receipt_signatures:
            deduped_receipts.append(receipt)
            seen_receipt_signatures.add(signature)
        receipts = deduped_receipts
        if receipts:
          results.append(
              {
                  "session_id": session.id,
                  "last_update_time": session_data.get("last_update_time"),
                  "booking": booking_summary(state),
                  "receipts": receipts,
              }
          )
      return {
          "app_name": app_name,
          "user_id": user_id,
          "count": len(results),
          "results": results,
      }
'''


FLIGHT_OPTIONS_ROUTE = '''
    @app.get("/ap2/flight-options", tags=[TAG_DEBUG])
    async def ap2_flight_options(
        app_name: str = "flight_shopping_agent",
        user_id: str = "user",
        session_id: str | None = None,
    ) -> dict[str, Any]:
      list_sessions_response = await self.session_service.list_sessions(
          app_name=app_name, user_id=user_id
      )

      results = []
      for session_summary in list_sessions_response.sessions:
        if session_summary.id.startswith(EVAL_SESSION_ID_PREFIX):
          continue
        if session_id and session_summary.id != session_id:
          continue
        session = await self.session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_summary.id,
        )
        if not session:
          continue
        session_data = session.model_dump(mode="json", exclude_none=True)
        state = session_data.get("state") or {}
        carts = state.get("available_carts") or []
        summary = state.get("flight_search_summary") or {}
        chosen_cart_id = state.get("chosen_cart_id")
        if carts or summary:
          results.append(
              {
                  "session_id": session.id,
                  "last_update_time": session_data.get("last_update_time"),
                  "chosen_cart_id": chosen_cart_id,
                  "summary": summary,
                  "carts": carts,
              }
          )

      results.sort(key=lambda item: item.get("last_update_time") or 0, reverse=True)
      return {
          "app_name": app_name,
          "user_id": user_id,
          "count": len(results),
          "results": results,
      }
'''


PAYMENT_OPTIONS_ROUTE = '''
    @app.get("/ap2/payment-options", tags=[TAG_DEBUG])
    async def ap2_payment_options(
        app_name: str = "flight_shopping_agent",
        user_id: str = "user",
        session_id: str | None = None,
    ) -> dict[str, Any]:
      list_sessions_response = await self.session_service.list_sessions(
          app_name=app_name, user_id=user_id
      )

      results = []
      for session_summary in list_sessions_response.sessions:
        if session_summary.id.startswith(EVAL_SESSION_ID_PREFIX):
          continue
        if session_id and session_summary.id != session_id:
          continue
        session = await self.session_service.get_session(
            app_name=app_name,
            user_id=user_id,
            session_id=session_summary.id,
        )
        if not session:
          continue
        session_data = session.model_dump(mode="json", exclude_none=True)
        state = session_data.get("state") or {}
        payment_methods = state.get("available_payment_methods") or []
        if isinstance(payment_methods, dict):
          payment_methods = payment_methods.get("payment_method_aliases") or []
        selected_token = state.get("payment_credential_token")
        if payment_methods:
          results.append(
              {
                  "session_id": session.id,
                  "last_update_time": session_data.get("last_update_time"),
                  "payment_methods": payment_methods,
                  "selected_token": selected_token,
              }
          )

      results.sort(key=lambda item: item.get("last_update_time") or 0, reverse=True)
      return {
          "app_name": app_name,
          "user_id": user_id,
          "count": len(results),
          "results": results,
      }
'''


CUSTOM_UI_JS = r'''(function () {
  const APP_NAME = "flight_shopping_agent";
  const DEFAULT_USER = "user";
  const RECEIPT_LABEL = "\uCD5C\uC885\uACB0\uC81C\uC601\uC218\uC99D";
  const FLIGHT_COMPARE_LABEL = "\uD56D\uACF5\uD3B8 \uBE44\uAD50";
  const TOP_TAB_LABELS = new Set(["Trace", "State", "Artifacts", "Sessions", RECEIPT_LABEL]);
  const panelId = "ap2-final-receipt-panel";
  const flightPanelId = "ap2-flight-compare-panel";
  const inlineFlightPickerId = "ap2-inline-flight-picker";
  const inlinePaymentPickerId = "ap2-inline-payment-picker";
  const legacyButtonId = "ap2-final-receipt-button";
  const startedAt = Date.now();
  let lastFlightPickerSignature = "";
  let lastFlightPickerLoadAt = 0;
  let flightPickerLoading = false;
  let lastPaymentPickerSignature = "";
  let lastPaymentPickerLoadAt = 0;
  let paymentPickerLoading = false;

  function textOf(node) {
    return (node && node.textContent ? node.textContent : "").replace(/\s+/g, " ").trim();
  }

  function rectOf(node) {
    return node.getBoundingClientRect();
  }

  function isNearTop(node) {
    const rect = rectOf(node);
    return rect.top >= 0 && rect.top < 150;
  }

  function hideNode(node) {
    if (node) {
      node.style.setProperty("display", "none", "important");
    }
  }

  function findTextNode(label) {
    const nodes = document.querySelectorAll("button, a, [role='button'], [role='tab'], .mat-mdc-tab, .mdc-tab, mat-list-item, .mdc-list-item, div, span");
    return Array.from(nodes).find((node) => textOf(node) === label);
  }

  function renameProductTitle() {
    document.title = "Flight Shopping Agent";
    for (const node of document.querySelectorAll("h1, h2, h3, a, div, span")) {
      const text = textOf(node);
      if (text === "Agent Development Kit" || text === "Flight Shopping Agent") {
        node.textContent = "Flight Shopping Agent";
        node.classList.add("ap2-product-title");
      }
    }
  }

  function hideAgentSelector() {
    const selectorNodes = document.querySelectorAll(
      "mat-form-field, .mat-mdc-form-field, .mat-mdc-text-field-wrapper, .mat-mdc-form-field-flex, mat-select, .mat-mdc-select, button, [role='combobox'], input"
    );
    for (const node of selectorNodes) {
      const rect = rectOf(node);
      const text = textOf(node);
      const looksLikeTopAgentBox =
        rect.top >= 70 &&
        rect.top < 130 &&
        rect.left < 420 &&
        rect.width > 180 &&
        rect.height > 20;
      if ((isNearTop(node) && text.includes(APP_NAME)) || looksLikeTopAgentBox) {
        hideNode(node.closest("mat-form-field, .mat-mdc-form-field, .mat-mdc-text-field-wrapper, button, [role='combobox']") || node);
      }
    }

    for (const node of document.body.querySelectorAll("*")) {
      const rect = rectOf(node);
      const text = textOf(node);
      const isAgentBoxShape =
        rect.top >= 76 &&
        rect.top < 132 &&
        rect.left >= 10 &&
        rect.left < 430 &&
        rect.width > 100 &&
        rect.height >= 24 &&
        rect.height < 60 &&
        (text === "" || text.includes(APP_NAME));
      if (isAgentBoxShape) {
        hideNode(node);
      }
    }
  }

  function hideHeaderAgentActions() {
    const hiddenIconNames = new Set(["+", "add", "edit", "edit_square", "create", "draw", "border_color"]);
    for (const button of document.querySelectorAll("button, [role='button']")) {
      if (!isNearTop(button)) {
        continue;
      }
      const rect = rectOf(button);
      const text = textOf(button).toLowerCase();
      const aria = (button.getAttribute("aria-label") || button.getAttribute("title") || "").toLowerCase();
      const iconText = textOf(button.querySelector("mat-icon, .material-icons, .material-symbols-outlined")).toLowerCase();
      const isAgentActionBand =
        rect.top >= 72 &&
        rect.top < 126 &&
        rect.width <= 80 &&
        text !== "trace" &&
        text !== "state" &&
        text !== "artifacts" &&
        text !== "sessions" &&
        text !== RECEIPT_LABEL.toLowerCase();
      if (
        isAgentActionBand ||
        text.includes("create new agent") ||
        aria.includes("create new agent") ||
        aria.includes("edit agent") ||
        aria.includes("add") ||
        aria.includes("create agent") ||
        aria.includes("new agent") ||
        hiddenIconNames.has(iconText) ||
        hiddenIconNames.has(text)
      ) {
        hideNode(button);
      }
    }

    for (const icon of document.querySelectorAll("mat-icon, .material-icons, .material-symbols-outlined, svg")) {
      const rect = rectOf(icon);
      const text = textOf(icon).toLowerCase();
      const isAgentActionIcon =
        rect.top >= 72 &&
        rect.top < 126 &&
        rect.width <= 40 &&
        rect.height <= 40 &&
        (hiddenIconNames.has(text) || text === "" || text === "+");
      if (isAgentActionIcon) {
        hideNode(icon.closest("button, [role='button']") || icon);
      }
    }
  }

  function setMenuLabel(menuItem) {
    const candidate = Array.from(menuItem.querySelectorAll("*"))
      .reverse()
      .find((node) => {
        const text = textOf(node);
        return text === "Eval" || text === RECEIPT_LABEL;
      });
    if (candidate) {
      candidate.textContent = RECEIPT_LABEL;
    } else {
      menuItem.textContent = RECEIPT_LABEL;
    }
  }

  function setupReceiptMenu() {
    const legacyButton = document.getElementById(legacyButtonId);
    if (legacyButton) {
      legacyButton.remove();
    }

    const evalNode = findTextNode("Eval") || findTextNode(RECEIPT_LABEL);
    const evalItem = evalNode && (evalNode.closest("button, a, [role='button'], [role='tab'], .mat-mdc-tab, .mdc-tab, mat-list-item, .mdc-list-item") || evalNode);
    if (!evalItem) {
      return false;
    }

    setMenuLabel(evalItem);
    evalItem.dataset.ap2ReceiptMenu = "true";
    evalItem.classList.add("ap2-receipt-native-tab", "ap2-top-tab");
    evalItem.removeAttribute("href");
    evalItem.setAttribute("title", RECEIPT_LABEL);
    evalItem.setAttribute("aria-label", RECEIPT_LABEL);

    if (!evalItem.__ap2ReceiptBound) {
      evalItem.__ap2ReceiptBound = true;
      evalItem.addEventListener(
        "click",
        (event) => {
          event.preventDefault();
          event.stopPropagation();
          event.stopImmediatePropagation();
          openPanel();
        },
        true
      );
    }
    return true;
  }

  function compactTopTabs() {
    for (const node of document.querySelectorAll("button, a, [role='button'], [role='tab'], .mat-mdc-tab, .mdc-tab, mat-list-item, .mdc-list-item, div, span")) {
      const text = textOf(node);
      if (TOP_TAB_LABELS.has(text)) {
        const item = node.closest("button, a, [role='button'], [role='tab'], .mat-mdc-tab, .mdc-tab, mat-list-item, .mdc-list-item") || node;
        item.classList.add("ap2-top-tab");
        if (item.parentElement) {
          item.parentElement.classList.add("ap2-top-tab-row");
        }
        const tabList = item.closest(".mat-mdc-tab-list, .mdc-tab-scroller__scroll-content, .mat-mdc-tab-labels");
        if (tabList) {
          tabList.classList.add("ap2-top-tab-row");
        }
      }
    }
  }

  function applyDemoChrome() {
    renameProductTitle();
    hideAgentSelector();
    hideHeaderAgentActions();
    const hasReceiptMenu = setupReceiptMenu();
    compactTopTabs();

    for (const node of document.querySelectorAll("button, a, [role='button'], mat-list-item, .mdc-list-item")) {
      if (textOf(node).includes("Create new agent")) {
        hideNode(node);
      }
    }

    if ((document.querySelector(".ap2-product-title") && hasReceiptMenu) || Date.now() - startedAt > 3500) {
      document.documentElement.classList.remove("ap2-prehide");
    }
  }

  function getUserId() {
    return localStorage.getItem("userId") || localStorage.getItem("adk-user-id") || DEFAULT_USER;
  }

  function getSessionId() {
    return new URLSearchParams(window.location.search).get("session") || "";
  }

  function addCurrentSessionParam(url) {
    const sessionId = getSessionId();
    if (sessionId) {
      url.searchParams.set("session_id", sessionId);
    }
    return url;
  }

  function formatValue(value) {
    if (value === null || value === undefined || value === "") {
      return "-";
    }
    return String(value);
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function receiptRoot(data) {
    if (!data || typeof data !== "object") {
      return {};
    }
    return data.root && typeof data.root === "object" ? data.root : data;
  }

  function renderReceiptCard(sessionResult, receipt, index) {
    const root = receiptRoot(receipt.data);
    const booking = sessionResult.booking || {};
    const status = root.status || root.payment_status || "Success";
    const paymentId = root.payment_id || root.paymentRequestId || root.payment_request_id;
    const pspId = root.psp_confirmation_id || root.pspConfirmationId;
    const networkId = root.network_confirmation_id || root.networkConfirmationId || root.network_authorization_id;
    const issuedAt = root.iat ? new Date(root.iat * 1000).toLocaleString() : "-";
    const amount = booking.amount && booking.currency ? `${Number(booking.amount).toLocaleString()} ${booking.currency}` : "-";

    return `
      <section class="ap2-receipt-card">
        <div class="ap2-receipt-card-header">
          <strong>\uC608\uB9E4 \uACB0\uACFC #${index + 1}</strong>
          <span>${formatValue(status)}</span>
        </div>
        <dl>
          <dt>\uD56D\uACF5\uAD8C</dt><dd>${formatValue(booking.item_label)}</dd>
          <dt>\uACB0\uC81C \uAE08\uC561</dt><dd>${formatValue(amount)}</dd>
          <dt>Cart ID</dt><dd>${formatValue(booking.cart_id)}</dd>
          <dt>\uC138\uC158</dt><dd>${formatValue(sessionResult.session_id)}</dd>
          <dt>\uACB0\uC81C ID</dt><dd>${formatValue(paymentId)}</dd>
          <dt>PSP \uD655\uC778 ID</dt><dd>${formatValue(pspId)}</dd>
          <dt>\uB124\uD2B8\uC6CC\uD06C \uD655\uC778 ID</dt><dd>${formatValue(networkId)}</dd>
          <dt>\uBC1C\uD589 \uC2DC\uAC01</dt><dd>${formatValue(issuedAt)}</dd>
        </dl>
        <details>
          <summary>\uC6D0\uBCF8 JSON</summary>
          <pre>${escapeHtml(JSON.stringify(receipt.data, null, 2))}</pre>
        </details>
      </section>
    `;
  }

  function formatMoney(amount, currency) {
    if (amount === null || amount === undefined || amount === "") {
      return "-";
    }
    const number = Number(amount);
    const formatted = Number.isFinite(number) ? number.toLocaleString() : String(amount);
    return currency ? `${formatted} ${currency}` : formatted;
  }

  function formatStops(stops) {
    if (stops === 0) {
      return "\uC9C1\uD56D";
    }
    if (stops === 1) {
      return "1\uD68C \uACBD\uC720";
    }
    return stops === undefined || stops === null ? "-" : `${stops}\uD68C \uACBD\uC720`;
  }

  function formatKoreanDate(value) {
    const text = String(value || "").trim();
    const match = text.match(/^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2})$/i);
    if (!match) {
      return text || "-";
    }
    const months = {
      jan: 1,
      feb: 2,
      mar: 3,
      apr: 4,
      may: 5,
      jun: 6,
      jul: 7,
      aug: 8,
      sep: 9,
      oct: 10,
      nov: 11,
      dec: 12,
    };
    return `${months[match[1].toLowerCase()]}\uC6D4 ${Number(match[2])}\uC77C`;
  }

  function formatCabin(cabin) {
    const text = String(cabin || "").toLowerCase();
    const labels = {
      "economy": "\uC774\uCF54\uB178\uBBF8",
      "economy light": "\uC774\uCF54\uB178\uBBF8 \uB77C\uC774\uD2B8",
      "economy saver": "\uC774\uCF54\uB178\uBBF8 \uC138\uC774\uBC84",
      "economy flex": "\uC774\uCF54\uB178\uBBF8 \uD50C\uB809\uC2A4",
      "premium economy": "\uD504\uB9AC\uBBF8\uC5C4 \uC774\uCF54\uB178\uBBF8",
    };
    return labels[text] || cabin || "-";
  }

  function formatRecommendation(text) {
    const recommendations = {
      "Best balance of budget, direct routing, and requested time windows.": "\uC608\uC0B0, \uC9C1\uD56D, \uC694\uCCAD\uD55C \uC2DC\uAC04\uB300\uAC00 \uAC00\uC7A5 \uADE0\uD615 \uC88B\uAC8C \uB9DE\uB294 \uC635\uC158\uC785\uB2C8\uB2E4.",
      "Lowest Tokyo fare, with a slightly earlier outbound departure.": "\uB3C4\uCFC4 \uC635\uC158 \uC911 \uAC00\uC7A5 \uC800\uB834\uD558\uC9C0\uB9CC \uCD9C\uBC1C \uC2DC\uAC04\uC774 \uC870\uAE08 \uC774\uB985\uB2C8\uB2E4.",
      "Most convenient Tokyo airport, but close to the budget ceiling.": "\uB3C4\uCFC4 \uB3C4\uC2EC \uC811\uADFC\uC131\uC774 \uC88B\uC740 \uD558\uB124\uB2E4 \uACF5\uD56D \uC635\uC158\uC774\uC9C0\uB9CC \uC608\uC0B0 \uC0C1\uD55C\uC5D0 \uAC00\uAE4C\uC6CC\uC694.",
      "Strong Hawaii match under budget with both requested time windows.": "\uC608\uC0B0 \uB0B4\uC5D0\uC11C \uC694\uCCAD\uD55C \uC2DC\uAC04\uB300\uAE4C\uC9C0 \uC798 \uB9DE\uB294 \uD558\uC640\uC774 \uC9C1\uD56D \uC635\uC158\uC785\uB2C8\uB2E4.",
      "Under budget, but outbound is later than the afternoon preference.": "\uC608\uC0B0 \uB0B4\uC774\uC9C0\uB9CC \uCD9C\uBC1C \uC2DC\uAC04\uC774 \uC694\uCCAD\uD55C \uC624\uD6C4\uBCF4\uB2E4 \uC870\uAE08 \uB2A6\uC2B5\uB2C8\uB2E4.",
      "Cheapest Hawaii option, but it requires one stop.": "\uD558\uC640\uC774 \uC635\uC158 \uC911 \uAC00\uC7A5 \uC800\uB834\uD558\uC9C0\uB9CC 1\uD68C \uACBD\uC720\uAC00 \uD544\uC694\uD569\uB2C8\uB2E4.",
    };
    return recommendations[text] || text || "";
  }

  function renderFlightCard(cart, chosenCartId, index) {
    const details = cart.details || {};
    const isChosen = cart.cart_id && cart.cart_id === chosenCartId;
    const score = details.score || 0;
    const duration = details.duration_minutes ? `${Math.round(details.duration_minutes / 60 * 10) / 10}h` : "-";
    return `
      <section class="ap2-flight-card ${isChosen ? "selected" : ""}">
        <div class="ap2-flight-card-header">
          <div>
            <strong>#${index + 1} ${escapeHtml(details.route || cart.cart_id || "\uD56D\uACF5\uD3B8")}</strong>
            <span>${escapeHtml(formatStops(details.stops))}</span>
          </div>
          <b>${escapeHtml(formatMoney(cart.amount, cart.currency))}</b>
        </div>
        <div class="ap2-flight-score">
          <span>\uCD94\uCC9C \uC810\uC218</span>
          <div><i style="width:${Math.max(0, Math.min(100, Number(score) || 0))}%"></i></div>
          <strong>${escapeHtml(score || "-")}</strong>
        </div>
        <dl>
          <dt>\uCD9C\uBC1C</dt><dd>${escapeHtml(formatKoreanDate(details.outbound_date))} ${escapeHtml(details.outbound_departure || "-")}</dd>
          <dt>\uADC0\uAD6D</dt><dd>${escapeHtml(formatKoreanDate(details.return_date))} ${escapeHtml(details.return_departure || "-")}</dd>
          <dt>\uC18C\uC694</dt><dd>${escapeHtml(duration)}</dd>
          <dt>\uC88C\uC11D</dt><dd>${escapeHtml(formatCabin(details.cabin))}</dd>
          <dt>Cart ID</dt><dd>${escapeHtml(cart.cart_id || "-")}</dd>
        </dl>
        <p>${escapeHtml(formatRecommendation(details.recommendation || cart.item_label || ""))}</p>
        <button type="button" data-ap2-select-flight="${escapeHtml(cart.cart_id || "")}">
          ${isChosen ? "\uC120\uD0DD\uB428" : "\uC774 \uD56D\uACF5\uD3B8 \uC120\uD0DD"}
        </button>
        ${isChosen ? "<em>\uC120\uD0DD\uB41C \uD56D\uACF5\uD3B8</em>" : ""}
      </section>
    `;
  }

  function renderFlightSession(result) {
    const summary = result.summary || {};
    const carts = result.carts || [];
    if (!carts.length) {
      return `
        <section class="ap2-flight-empty">
          <strong>\uC870\uAC74\uC5D0 \uB9DE\uB294 \uD56D\uACF5\uD3B8\uC774 \uC5C6\uC2B5\uB2C8\uB2E4.</strong>
          <p>${escapeHtml(summary.message || "\uC608\uC0B0, \uB0A0\uC9DC, \uC9C1\uD56D \uC870\uAC74\uC744 \uC870\uC815\uD574 \uB2E4\uC2DC \uAC80\uC0C9\uD574\uBCF4\uC138\uC694.")}</p>
          <small>${escapeHtml(summary.catalog_search || "")}</small>
        </section>
      `;
    }
    return `
      <section class="ap2-flight-session">
        <header>
          <div>
            <h3>\uAC80\uC0C9 \uACB0\uACFC ${escapeHtml(carts.length)}\uAC74</h3>
            <p>${escapeHtml(summary.catalog_search || "")}</p>
          </div>
          <span>${escapeHtml(result.session_id || "")}</span>
        </header>
        <div class="ap2-flight-grid">
          ${carts.map((cart, index) => renderFlightCard(cart, result.chosen_cart_id, index)).join("")}
        </div>
      </section>
    `;
  }

  async function loadFlightOptions() {
    const body = document.querySelector(`#${flightPanelId} .ap2-flight-body`);
    if (!body) {
      return;
    }
    body.innerHTML = "<p class='ap2-muted'>\uD56D\uACF5\uD3B8 \uBE44\uAD50 \uB370\uC774\uD130\uB97C \uBD88\uB7EC\uC624\uB294 \uC911\uC785\uB2C8\uB2E4.</p>";
    try {
      const url = addCurrentSessionParam(new URL("/ap2/flight-options", window.location.origin));
      url.searchParams.set("app_name", APP_NAME);
      url.searchParams.set("user_id", getUserId());
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`${response.status} ${response.statusText}`);
      }
      const payload = await response.json();
      const sessions = payload.results || [];
      body.innerHTML = sessions.length
        ? sessions.map(renderFlightSession).join("")
        : "<p class='ap2-muted'>\uC544\uC9C1 \uD56D\uACF5\uD3B8 \uAC80\uC0C9 \uACB0\uACFC\uAC00 \uC5C6\uC2B5\uB2C8\uB2E4. \uBA3C\uC800 \uD56D\uACF5\uAD8C \uAC80\uC0C9\uC744 \uC9C4\uD589\uD574\uC8FC\uC138\uC694.</p>";
      bindFlightSelection(body);
    } catch (error) {
      body.innerHTML = `<p class='ap2-error'>\uD56D\uACF5\uD3B8 \uB370\uC774\uD130\uB97C \uBD88\uB7EC\uC624\uC9C0 \uBABB\uD588\uC2B5\uB2C8\uB2E4: ${escapeHtml(error.message)}</p>`;
    }
  }

  async function fetchLatestFlightResult() {
    try {
      if (!getSessionId()) {
        return null;
      }
      const url = addCurrentSessionParam(new URL("/ap2/flight-options", window.location.origin));
      url.searchParams.set("app_name", APP_NAME);
      url.searchParams.set("user_id", getUserId());
      const response = await fetch(url);
      if (!response.ok) {
        return null;
      }
      const payload = await response.json();
      return (payload.results || [])[0] || null;
    } catch {
      return null;
    }
  }

  function flightPickerSignature(result) {
    if (!result) {
      return "";
    }
    const carts = result.carts || [];
    return [
      flightPickerSearchKey(result),
      result.chosen_cart_id || "",
      carts.length,
    ].join("|");
  }

  function hashText(value) {
    let hash = 0;
    const text = String(value || "");
    for (let index = 0; index < text.length; index += 1) {
      hash = ((hash << 5) - hash + text.charCodeAt(index)) | 0;
    }
    return Math.abs(hash).toString(36);
  }

  function flightPickerSearchKey(result) {
    const carts = result?.carts || [];
    const summary = result?.summary || {};
    return [
      getSessionId(),
      result?.session_id || "",
      summary.catalog_search || "",
      carts.map((cart) => cart.cart_id).join(","),
    ].join("|");
  }

  function paymentPickerSearchKey(result) {
    const methods = result?.payment_methods || [];
    return [getSessionId(), result?.session_id || "", methods.join("|")].join("|");
  }

  function pickerId(prefix, searchKey) {
    return `${prefix}-${hashText(searchKey)}`;
  }

  function findComposerInput() {
    return document.querySelector(
      "textarea[placeholder*='Message'], textarea[aria-label*='Message'], input[placeholder*='Message'], [contenteditable='true']"
    );
  }

  function findComposerHost() {
    const input = findComposerInput();
    if (!input) {
      return null;
    }
    return input.closest(".chat-input, app-chat-panel, mat-card, form") || input.parentElement;
  }

  function findMessageStream() {
    const input = findComposerInput();
    const panel = input?.closest("app-chat-panel") || document.querySelector("app-chat-panel");
    return panel?.querySelector(".chat-messages") || null;
  }

  function findLatestBotMessageHost(messageStream) {
    const botMessages = Array.from(messageStream.querySelectorAll(".bot-message"))
      .filter((node) => !node.querySelector(`[id^="${inlineFlightPickerId}"], [id^="${inlinePaymentPickerId}"]`));
    for (let index = botMessages.length - 1; index >= 0; index -= 1) {
      const node = botMessages[index];
      const text = textOf(node);
      const hasReadableMessage = !!node.querySelector(".message-card p, .message-card div, p");
      const looksLikeToolEvent =
        text.includes("find_flights") ||
        text.includes("transfer_to_agent") ||
        text.includes("select_cart") ||
        text.includes("get_payment_methods");
      if (hasReadableMessage && !looksLikeToolEvent) {
        return node;
      }
    }
    return null;
  }

  function placePickerInLatestBotMessage(picker, messageStream) {
    if (picker.parentElement?.classList?.contains("bot-message")) {
      return true;
    }
    const host = findLatestBotMessageHost(messageStream);
    if (!host) {
      return false;
    }
    host.appendChild(picker);
    return true;
  }

  function setComposerMessage(message) {
    const input = findComposerInput();
    if (!input) {
      return false;
    }
    input.focus();
    if (input.isContentEditable) {
      input.textContent = message;
    } else {
      const setter = Object.getOwnPropertyDescriptor(input.constructor.prototype, "value")?.set;
      if (setter) {
        setter.call(input, message);
      } else {
        input.value = message;
      }
    }
    input.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: message }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }

  function clickSendButton() {
    const buttons = Array.from(document.querySelectorAll("button, [role='button']"));
    const sendButton = buttons.find((button) => {
      const text = textOf(button).toLowerCase();
      const aria = (button.getAttribute("aria-label") || button.getAttribute("title") || "").toLowerCase();
      const iconText = textOf(button.querySelector("mat-icon, .material-icons, .material-symbols-outlined, svg")).toLowerCase();
      return text === "send" || aria.includes("send") || aria.includes("\uC804\uC1A1") || iconText === "send";
    });
    if (sendButton && !sendButton.disabled) {
      sendButton.click();
      return true;
    }
    return false;
  }

  function submitComposerMessage(message) {
    if (!setComposerMessage(message)) {
      return;
    }
    setTimeout(() => {
      if (!clickSendButton()) {
        const input = findComposerInput();
        if (input) {
          input.focus();
          input.dispatchEvent(new KeyboardEvent("keydown", {
            key: "Enter",
            code: "Enter",
            bubbles: true,
            cancelable: true,
          }));
          input.dispatchEvent(new KeyboardEvent("keyup", {
            key: "Enter",
            code: "Enter",
            bubbles: true,
            cancelable: true,
          }));
        }
      }
    }, 120);
  }

  function selectFlight(cartId) {
    if (!cartId) {
      return;
    }
    submitComposerMessage(`\uC774 \uD56D\uACF5\uD3B8\uC73C\uB85C \uC120\uD0DD\uD560\uAC8C: ${cartId}`);
  }

  function selectPaymentMethod(alias) {
    if (!alias) {
      return;
    }
    submitComposerMessage(`\uC774 \uACB0\uC81C\uC218\uB2E8\uC73C\uB85C \uC120\uD0DD\uD560\uAC8C: ${alias}`);
  }

  function bindFlightSelection(root) {
    for (const button of root.querySelectorAll("[data-ap2-select-flight]")) {
      if (button.__ap2FlightSelectBound) {
        continue;
      }
      button.__ap2FlightSelectBound = true;
      button.addEventListener("click", () => selectFlight(button.dataset.ap2SelectFlight || ""));
    }
  }

  function bindPaymentSelection(root) {
    for (const button of root.querySelectorAll("[data-ap2-select-payment]")) {
      if (button.__ap2PaymentSelectBound) {
        continue;
      }
      button.__ap2PaymentSelectBound = true;
      button.addEventListener("click", () => selectPaymentMethod(button.dataset.ap2SelectPayment || ""));
    }
  }

  function renderInlineFlightPicker(result) {
    const carts = (result.carts || []).slice(0, 3);
    const summary = result.summary || {};
    if (!carts.length) {
      return `
        <section class="ap2-inline-flight-empty">
          <div>
            <strong>\uC870\uAC74\uC5D0 \uB9DE\uB294 \uD56D\uACF5\uD3B8\uC774 \uC5C6\uC2B5\uB2C8\uB2E4.</strong>
            <p>${escapeHtml(summary.message || "\uC608\uC0B0, \uB0A0\uC9DC, \uC9C1\uD56D \uC870\uAC74\uC744 \uC870\uC815\uD574 \uB2E4\uC2DC \uAC80\uC0C9\uD574\uBCF4\uC138\uC694.")}</p>
          </div>
        </section>
      `;
    }
    return `
      <section class="ap2-inline-flight-picker-card">
        <header>
          <div>
            <strong>\uAC80\uC0C9\uB41C \uD56D\uACF5\uD3B8 \uC635\uC158</strong>
            <p>\uC6D0\uD558\uB294 \uD56D\uACF5\uD3B8\uC744 \uD074\uB9AD\uD558\uBA74 \uCC44\uD305\uC5D0 \uC120\uD0DD \uBA54\uC2DC\uC9C0\uAC00 \uC785\uB825\uB429\uB2C8\uB2E4.</p>
          </div>
          <span>${escapeHtml(carts.length)} / ${escapeHtml((result.carts || []).length)}\uAC74</span>
        </header>
        <div class="ap2-inline-flight-grid">
          ${carts.map((cart, index) => renderFlightCard(cart, result.chosen_cart_id, index)).join("")}
        </div>
      </section>
    `;
  }

  async function ensureInlineFlightPicker() {
    const now = Date.now();
    if (flightPickerLoading || now - lastFlightPickerLoadAt < 1800) {
      return;
    }
    flightPickerLoading = true;
    lastFlightPickerLoadAt = now;
    const messageStream = findMessageStream();
    if (!messageStream) {
      flightPickerLoading = false;
      return;
    }
    try {
      const result = await fetchLatestFlightResult();
      const signature = flightPickerSignature(result);
      if (!result || !signature) {
        lastFlightPickerSignature = "";
        return;
      }
      const searchKey = flightPickerSearchKey(result);
      const currentPickerId = pickerId(inlineFlightPickerId, searchKey);
      let picker = document.getElementById(currentPickerId);
      if (!picker) {
        picker = document.createElement("div");
        picker.id = currentPickerId;
        picker.dataset.ap2FlightSearchKey = searchKey;
      }
      if (!placePickerInLatestBotMessage(picker, messageStream)) {
        return;
      }
      if (signature !== lastFlightPickerSignature || !picker.innerHTML.trim()) {
        picker.innerHTML = renderInlineFlightPicker(result);
        bindFlightSelection(picker);
        lastFlightPickerSignature = signature;
      }
    } finally {
      flightPickerLoading = false;
    }
  }

  async function fetchLatestPaymentResult() {
    try {
      if (!getSessionId()) {
        return null;
      }
      const url = addCurrentSessionParam(new URL("/ap2/payment-options", window.location.origin));
      url.searchParams.set("app_name", APP_NAME);
      url.searchParams.set("user_id", getUserId());
      const response = await fetch(url);
      if (!response.ok) {
        return null;
      }
      const payload = await response.json();
      return (payload.results || [])[0] || null;
    } catch {
      return null;
    }
  }

  function paymentPickerSignature(result) {
    if (!result) {
      return "";
    }
    const methods = result.payment_methods || [];
    return [paymentPickerSearchKey(result), !!result.selected_token].join("|");
  }

  function renderPaymentMethod(alias, index) {
    const lowerAlias = String(alias || "").toLowerCase();
    const brand = lowerAlias.includes("amex") || lowerAlias.includes("american express")
      ? "American Express"
      : lowerAlias.includes("master")
        ? "Mastercard"
        : lowerAlias.includes("x402")
          ? "x402 Wallet"
          : "\uCE74\uB4DC";
    const ending = String(alias || "").match(/ending in\s+(\d+)/i)?.[1];
    const label = ending ? `\uB05D\uC790\uB9AC ${ending}` : alias;
    return `
      <section class="ap2-payment-card">
        <div>
          <strong>${escapeHtml(brand)}</strong>
          <span>${escapeHtml(label)}</span>
        </div>
        <small>${escapeHtml(alias)}</small>
        <button type="button" data-ap2-select-payment="${escapeHtml(alias)}">\uC774 \uCE74\uB4DC \uC120\uD0DD</button>
      </section>
    `;
  }

  function renderInlinePaymentPicker(result) {
    const methods = result.payment_methods || [];
    if (!methods.length) {
      return "";
    }
    return `
      <section class="ap2-inline-payment-picker-card">
        <header>
          <div>
            <strong>\uACB0\uC81C \uC218\uB2E8 \uC120\uD0DD</strong>
            <p>\uACB0\uC81C\uC5D0 \uC0AC\uC6A9\uD560 \uCE74\uB4DC\uB97C \uD074\uB9AD\uD574 \uC120\uD0DD\uD574\uC8FC\uC138\uC694.</p>
          </div>
        </header>
        <div class="ap2-payment-grid">
          ${methods.map(renderPaymentMethod).join("")}
        </div>
      </section>
    `;
  }

  async function ensureInlinePaymentPicker() {
    const now = Date.now();
    if (paymentPickerLoading || now - lastPaymentPickerLoadAt < 2200) {
      return;
    }
    paymentPickerLoading = true;
    lastPaymentPickerLoadAt = now;
    const messageStream = findMessageStream();
    if (!messageStream) {
      paymentPickerLoading = false;
      return;
    }
    try {
      const result = await fetchLatestPaymentResult();
      const signature = paymentPickerSignature(result);
      if (!result || !signature) {
        lastPaymentPickerSignature = "";
        return;
      }
      const searchKey = paymentPickerSearchKey(result);
      const currentPickerId = pickerId(inlinePaymentPickerId, searchKey);
      let picker = document.getElementById(currentPickerId);
      if (!picker) {
        picker = document.createElement("div");
        picker.id = currentPickerId;
        picker.dataset.ap2PaymentSearchKey = searchKey;
      }
      if (!placePickerInLatestBotMessage(picker, messageStream)) {
        return;
      }
      if (signature !== lastPaymentPickerSignature || !picker.innerHTML.trim()) {
        picker.innerHTML = renderInlinePaymentPicker(result);
        bindPaymentSelection(picker);
        lastPaymentPickerSignature = signature;
      }
    } finally {
      paymentPickerLoading = false;
    }
  }

  async function loadReceipts() {
    const body = document.querySelector(`#${panelId} .ap2-receipt-body`);
    if (!body) {
      return;
    }
    body.innerHTML = "<p class='ap2-muted'>\uCD5C\uC885 \uC608\uB9E4 \uACB0\uACFC\uB97C \uBD88\uB7EC\uC624\uB294 \uC911\uC785\uB2C8\uB2E4.</p>";
    try {
      const url = `/ap2/final-payment-results?app_name=${encodeURIComponent(APP_NAME)}&user_id=${encodeURIComponent(getUserId())}`;
      const response = await fetch(url);
      if (!response.ok) {
        throw new Error(`${response.status} ${response.statusText}`);
      }
      const payload = await response.json();
      const cards = [];
      for (const result of payload.results || []) {
        for (const [index, receipt] of (result.receipts || []).entries()) {
          cards.push(renderReceiptCard(result, receipt, index));
        }
      }
      body.innerHTML = cards.length
        ? cards.join("")
        : "<p class='ap2-muted'>\uC544\uC9C1 \uCD5C\uC885 \uC608\uB9E4 \uACB0\uACFC\uAC00 \uC5C6\uC2B5\uB2C8\uB2E4. \uACB0\uC81C\uAC00 \uC644\uB8CC\uB418\uBA74 \uC608\uB9E4\uD55C \uD56D\uACF5\uAD8C\uACFC \uACB0\uC81C \uC601\uC218\uC99D\uC774 \uC5EC\uAE30\uC5D0 \uBAA8\uC785\uB2C8\uB2E4.</p>";
    } catch (error) {
      body.innerHTML = `<p class='ap2-error'>\uC601\uC218\uC99D\uC744 \uBD88\uB7EC\uC624\uC9C0 \uBABB\uD588\uC2B5\uB2C8\uB2E4: ${escapeHtml(error.message)}</p>`;
    }
  }

  function ensurePanel() {
    if (document.getElementById(panelId)) {
      return;
    }
    const panel = document.createElement("div");
    panel.id = panelId;
    panel.innerHTML = `
      <div class="ap2-receipt-backdrop"></div>
      <aside class="ap2-receipt-sheet" role="dialog" aria-modal="true" aria-label="${RECEIPT_LABEL}">
        <header>
          <div>
            <h2>${RECEIPT_LABEL}</h2>
            <p>\uC644\uB8CC\uB41C \uC608\uB9E4 \uD56D\uACF5\uAD8C\uACFC \uACB0\uC81C \uACB0\uACFC\uB97C \uC138\uC158\uBCC4\uB85C \uBAA8\uC544\uBD05\uB2C8\uB2E4.</p>
          </div>
          <button type="button" class="ap2-icon-button" data-ap2-close aria-label="\uB2EB\uAE30">x</button>
        </header>
        <div class="ap2-receipt-actions">
          <button type="button" data-ap2-refresh>\uC0C8\uB85C\uACE0\uCE68</button>
        </div>
        <div class="ap2-receipt-body"></div>
      </aside>
    `;
    document.body.appendChild(panel);
    panel.querySelector("[data-ap2-close]").addEventListener("click", closePanel);
    panel.querySelector(".ap2-receipt-backdrop").addEventListener("click", closePanel);
    panel.querySelector("[data-ap2-refresh]").addEventListener("click", loadReceipts);
  }

  function ensureFlightPanel() {
    if (document.getElementById(flightPanelId)) {
      return;
    }
    const panel = document.createElement("div");
    panel.id = flightPanelId;
    panel.innerHTML = `
      <div class="ap2-receipt-backdrop"></div>
      <aside class="ap2-receipt-sheet ap2-flight-sheet" role="dialog" aria-modal="true" aria-label="${FLIGHT_COMPARE_LABEL}">
        <header>
          <div>
            <h2>${FLIGHT_COMPARE_LABEL}</h2>
            <p>\uAC80\uC0C9\uB41C \uD56D\uACF5\uD3B8\uC744 \uAC00\uACA9, \uC2DC\uAC04, \uC9C1\uD56D, \uCD94\uCC9C \uC810\uC218\uB85C \uBE44\uAD50\uD569\uB2C8\uB2E4.</p>
          </div>
          <button type="button" class="ap2-icon-button" data-ap2-flight-close aria-label="\uB2EB\uAE30">x</button>
        </header>
        <div class="ap2-receipt-actions">
          <button type="button" data-ap2-flight-refresh>\uC0C8\uB85C\uACE0\uCE68</button>
        </div>
        <div class="ap2-flight-body"></div>
      </aside>
    `;
    document.body.appendChild(panel);
    panel.querySelector("[data-ap2-flight-close]").addEventListener("click", closeFlightPanel);
    panel.querySelector(".ap2-receipt-backdrop").addEventListener("click", closeFlightPanel);
    panel.querySelector("[data-ap2-flight-refresh]").addEventListener("click", loadFlightOptions);
  }

  function ensureFlightButton() {
    const legacyButton = document.getElementById("ap2-flight-compare-button");
    if (legacyButton) {
      legacyButton.remove();
    }
  }

  function openPanel() {
    ensurePanel();
    document.getElementById(panelId).classList.add("open");
    loadReceipts();
  }

  function openFlightPanel() {
    ensureFlightPanel();
    document.getElementById(flightPanelId).classList.add("open");
    loadFlightOptions();
  }

  function closePanel() {
    const panel = document.getElementById(panelId);
    if (panel) {
      panel.classList.remove("open");
    }
  }

  function closeFlightPanel() {
    const panel = document.getElementById(flightPanelId);
    if (panel) {
      panel.classList.remove("open");
    }
  }

  function installStyles() {
    if (document.getElementById("ap2-custom-ui-style")) {
      return;
    }
    const style = document.createElement("style");
    style.id = "ap2-custom-ui-style";
    style.textContent = `
      .ap2-product-title {
        font-size: 20px !important;
        line-height: 1.25 !important;
        font-weight: 700 !important;
      }
      [data-ap2-receipt-menu="true"],
      .ap2-top-tab,
      .ap2-receipt-native-tab {
        background: transparent !important;
        background-color: transparent !important;
        box-shadow: none !important;
        color: inherit !important;
        border-radius: 0 !important;
      }
      .ap2-top-tab {
        min-width: 0 !important;
        max-width: none !important;
        padding-left: 4px !important;
        padding-right: 4px !important;
        flex: 1 1 0 !important;
        justify-content: center !important;
        text-align: center !important;
      }
      [data-ap2-receipt-menu="true"] {
        min-width: 0 !important;
        max-width: none !important;
        font-size: 12px !important;
      }
      .ap2-top-tab-row {
        display: flex !important;
        width: 100% !important;
        max-width: 100% !important;
      }
      #${panelId} {
        display: none;
        position: fixed;
        inset: 0;
        z-index: 9999;
      }
      #${panelId}.open {
        display: block;
      }
      #${flightPanelId} {
        display: none;
        position: fixed;
        inset: 0;
        z-index: 9998;
      }
      #${flightPanelId}.open {
        display: block;
      }
      .ap2-receipt-backdrop {
        position: absolute;
        inset: 0;
        background: rgba(0, 0, 0, .34);
      }
      .ap2-receipt-sheet {
        position: absolute;
        top: 0;
        right: 0;
        width: min(720px, calc(100vw - 28px));
        height: 100%;
        background: var(--mat-sys-surface, #fff);
        color: var(--mat-sys-on-surface, #202124);
        box-shadow: -12px 0 28px rgba(0, 0, 0, .22);
        display: flex;
        flex-direction: column;
      }
      .ap2-receipt-sheet header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 16px;
        padding: 20px 24px 12px;
        border-bottom: 1px solid rgba(128,128,128,.24);
      }
      .ap2-receipt-sheet h2 {
        margin: 0;
        font-size: 20px;
        font-weight: 600;
      }
      .ap2-receipt-sheet p {
        margin: 6px 0 0;
      }
      .ap2-icon-button {
        width: 34px;
        height: 34px;
        border: 0;
        border-radius: 50%;
        background: transparent;
        color: inherit;
        cursor: pointer;
        font: inherit;
      }
      .ap2-icon-button:hover {
        background: rgba(128,128,128,.16);
      }
      .ap2-receipt-actions {
        padding: 12px 24px;
        border-bottom: 1px solid rgba(128,128,128,.18);
      }
      .ap2-receipt-actions button {
        border: 1px solid rgba(128,128,128,.42);
        border-radius: 8px;
        background: transparent;
        color: inherit;
        padding: 8px 12px;
        cursor: pointer;
      }
      .ap2-receipt-body {
        padding: 16px 24px 28px;
        overflow: auto;
      }
      .ap2-flight-sheet {
        width: min(980px, calc(100vw - 28px));
      }
      .ap2-flight-body {
        padding: 16px 24px 28px;
        overflow: auto;
      }
      .ap2-flight-session > header {
        display: flex;
        justify-content: space-between;
        gap: 12px;
        margin-bottom: 14px;
      }
      .ap2-flight-session h3 {
        margin: 0;
        font-size: 18px;
      }
      .ap2-flight-session p {
        margin: 4px 0 0;
        color: var(--mat-sys-on-surface-variant, #5f6368);
      }
      .ap2-flight-session header span {
        max-width: 220px;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
        color: var(--mat-sys-on-surface-variant, #5f6368);
        font-size: 12px;
      }
      .ap2-flight-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
        gap: 12px;
      }
      .ap2-flight-card,
      .ap2-flight-empty {
        border: 1px solid rgba(128,128,128,.28);
        border-radius: 8px;
        padding: 14px;
        background: rgba(255,255,255,.02);
      }
      .ap2-flight-card.selected {
        border-color: #137333;
        box-shadow: 0 0 0 1px #137333 inset;
      }
      .ap2-flight-card-header {
        display: flex;
        justify-content: space-between;
        gap: 10px;
        margin-bottom: 10px;
        min-width: 0;
      }
      .ap2-flight-card-header div {
        display: grid;
        gap: 3px;
        min-width: 0;
      }
      .ap2-flight-card-header strong {
        min-width: 0;
        overflow-wrap: anywhere;
        word-break: break-word;
      }
      .ap2-flight-card-header span {
        color: var(--mat-sys-on-surface-variant, #5f6368);
        font-size: 12px;
        overflow-wrap: anywhere;
      }
      .ap2-flight-card-header b {
        white-space: nowrap;
        justify-self: end;
      }
      .ap2-flight-score {
        display: grid;
        grid-template-columns: 64px 1fr 36px;
        align-items: center;
        gap: 8px;
        margin: 10px 0;
        font-size: 12px;
      }
      .ap2-flight-score div {
        height: 8px;
        border-radius: 999px;
        background: rgba(128,128,128,.18);
        overflow: hidden;
      }
      .ap2-flight-score i {
        display: block;
        height: 100%;
        border-radius: inherit;
        background: #137333;
      }
      .ap2-flight-card dl {
        display: grid;
        grid-template-columns: 70px 1fr;
        gap: 5px 8px;
        margin: 0;
        font-size: 13px;
      }
      .ap2-flight-card dt {
        color: var(--mat-sys-on-surface-variant, #5f6368);
      }
      .ap2-flight-card dd {
        margin: 0;
        min-width: 0;
        overflow-wrap: anywhere;
        word-break: break-word;
      }
      .ap2-flight-card p,
      .ap2-flight-empty p {
        margin: 10px 0 0;
        overflow-wrap: anywhere;
      }
      .ap2-flight-card button {
        width: 100%;
        margin-top: 12px;
        border: 1px solid #0b57d0;
        border-radius: 8px;
        background: #0b57d0;
        color: #fff;
        padding: 9px 10px;
        font-weight: 700;
        cursor: pointer;
      }
      .ap2-flight-card button:hover {
        background: #0842a0;
      }
      .ap2-flight-card em {
        display: inline-block;
        margin-top: 10px;
        color: #137333;
        font-style: normal;
        font-weight: 700;
      }
      [id^="${inlineFlightPickerId}"] {
        width: 100%;
        max-width: 100%;
        margin: 12px 0;
        box-sizing: border-box;
        position: static;
        flex: 0 0 auto;
      }
      [id^="${inlinePaymentPickerId}"] {
        width: 100%;
        max-width: 100%;
        margin: 12px 0;
        box-sizing: border-box;
        position: static;
        flex: 0 0 auto;
      }
      .ap2-inline-flight-picker-card,
      .ap2-inline-flight-empty,
      .ap2-inline-payment-picker-card {
        border: 1px solid rgba(128,128,128,.28);
        border-radius: 8px;
        padding: 14px;
        background: var(--mat-sys-surface-container-low, rgba(255,255,255,.04));
      }
      .ap2-inline-flight-picker-card > header {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 12px;
        margin-bottom: 12px;
      }
      .ap2-inline-payment-picker-card > header {
        margin-bottom: 12px;
      }
      .ap2-inline-payment-picker-card > header strong {
        font-size: 16px;
      }
      .ap2-inline-payment-picker-card > header p {
        margin: 4px 0 0;
        color: var(--mat-sys-on-surface-variant, #5f6368);
      }
      .ap2-inline-flight-picker-card > header strong {
        font-size: 16px;
      }
      .ap2-inline-flight-picker-card > header p,
      .ap2-inline-flight-empty p {
        margin: 4px 0 0;
        color: var(--mat-sys-on-surface-variant, #5f6368);
      }
      .ap2-inline-flight-picker-card > header span {
        white-space: nowrap;
        color: var(--mat-sys-on-surface-variant, #5f6368);
        font-size: 12px;
      }
      .ap2-inline-flight-grid {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 10px;
      }
      .ap2-inline-flight-grid .ap2-flight-card {
        margin: 0;
      }
      @media (max-width: 920px) {
        .ap2-inline-flight-grid {
          grid-template-columns: 1fr;
        }
      }
      .ap2-payment-grid {
        display: grid;
        grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
        gap: 10px;
      }
      .ap2-payment-card {
        border: 1px solid rgba(128,128,128,.28);
        border-radius: 8px;
        padding: 12px;
      }
      .ap2-payment-card div {
        display: grid;
        gap: 4px;
        min-width: 0;
        margin-bottom: 10px;
      }
      .ap2-payment-card strong,
      .ap2-payment-card span {
        overflow-wrap: anywhere;
      }
      .ap2-payment-card span {
        color: var(--mat-sys-on-surface-variant, #5f6368);
        font-size: 13px;
      }
      .ap2-payment-card small {
        display: block;
        min-height: 18px;
        margin-bottom: 10px;
        color: var(--mat-sys-on-surface-variant, #5f6368);
        font-size: 12px;
        overflow-wrap: anywhere;
      }
      .ap2-payment-card button {
        width: 100%;
        border: 1px solid #0b57d0;
        border-radius: 8px;
        background: transparent;
        color: #0b57d0;
        padding: 8px 10px;
        font-weight: 700;
        cursor: pointer;
      }
      .ap2-payment-card button:hover {
        background: rgba(11, 87, 208, .08);
      }
      .ap2-receipt-card {
        border: 1px solid rgba(128,128,128,.28);
        border-radius: 8px;
        padding: 14px;
        margin-bottom: 12px;
      }
      .ap2-receipt-card-header {
        display: flex;
        justify-content: space-between;
        gap: 12px;
        margin-bottom: 10px;
      }
      .ap2-receipt-card-header span {
        color: #137333;
        font-weight: 600;
      }
      .ap2-receipt-card dl {
        display: grid;
        grid-template-columns: 150px 1fr;
        gap: 6px 12px;
        margin: 0;
      }
      .ap2-receipt-card dt {
        color: var(--mat-sys-on-surface-variant, #5f6368);
      }
      .ap2-receipt-card dd {
        margin: 0;
        word-break: break-all;
      }
      .ap2-receipt-card details {
        margin-top: 12px;
      }
      .ap2-receipt-card pre {
        white-space: pre-wrap;
        word-break: break-word;
        padding: 12px;
        border-radius: 8px;
        background: rgba(128,128,128,.12);
        max-height: 340px;
        overflow: auto;
      }
      .ap2-muted {
        color: var(--mat-sys-on-surface-variant, #5f6368);
      }
      .ap2-error {
        color: #b3261e;
      }
    `;
    document.head.appendChild(style);
  }

  function tick() {
    installStyles();
    ensureFlightButton();
    ensureInlineFlightPicker();
    ensureInlinePaymentPicker();
    applyDemoChrome();
  }

  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closePanel();
      closeFlightPanel();
    }
  });
  window.addEventListener("DOMContentLoaded", tick);
  setInterval(tick, 250);
  setTimeout(() => document.documentElement.classList.remove("ap2-prehide"), 4000);
})();
'''


PREHIDE_SNIPPET = (
    '  <script>document.documentElement.classList.add("ap2-prehide");</script>\n'
    '  <style id="ap2-prehide-style">html.ap2-prehide app-root{visibility:hidden!important}</style>\n'
)


CUSTOM_UI_SCRIPT_TAG = '<script src="./ap2-custom-ui.js"></script>'


def upsert_fastapi_route(
    text: str, route_path: str, route_source: str, missing_message: str
) -> str:
  marker = "    @deprecated(\n        \"Please use create_session instead."
  route_pattern = (
      rf"\n    @app\.get\(\"{re.escape(route_path)}\", tags=\[TAG_DEBUG\]\)\n"
      rf"    async def [\s\S]*?\n(?=    @(?:app\.get|deprecated)\()"
  )
  replacement = "\n" + route_source.strip("\n") + "\n"

  if route_path in text:
    text, count = re.subn(route_pattern, replacement, text, count=1)
    if count != 1:
      raise RuntimeError(f"Could not refresh existing AP2 route {route_path}.")
    return text

  if marker not in text:
    raise RuntimeError(missing_message)
  return text.replace(marker, replacement + "\n" + marker, 1)


def patch_adk_web_server() -> None:
  server_module = importlib.import_module("google.adk.cli.adk_web_server")
  server_path = Path(server_module.__file__)
  text = server_path.read_text(encoding="utf-8")

  if "ADK_FIXED_APP_NAME" not in text:
    if ORIGINAL_LIST_APPS not in text:
      raise RuntimeError("Could not find ADK list_apps block to patch.")
    text = text.replace(ORIGINAL_LIST_APPS, FIXED_LIST_APPS)

  text = upsert_fastapi_route(
      text,
      "/ap2/final-payment-results",
      FINAL_PAYMENT_RESULTS_ROUTE,
      "Could not find insertion point for AP2 receipt route.",
  )
  text = upsert_fastapi_route(
      text,
      "/ap2/flight-options",
      FLIGHT_OPTIONS_ROUTE,
      "Could not find insertion point for AP2 flight options route.",
  )
  text = upsert_fastapi_route(
      text,
      "/ap2/payment-options",
      PAYMENT_OPTIONS_ROUTE,
      "Could not find insertion point for AP2 payment options route.",
  )

  server_path.write_text(text, encoding="utf-8", newline="\n")
  print(f"Patched ADK web server: {server_path}")


def patch_browser_assets() -> None:
  cli_module = importlib.import_module("google.adk.cli")
  browser_dir = Path(cli_module.__file__).parent / "browser"
  index_path = browser_dir / "index.html"
  custom_ui_path = browser_dir / "ap2-custom-ui.js"

  index = index_path.read_text(encoding="utf-8")
  if "ap2-prehide-style" not in index:
    index = index.replace('  <meta name="viewport" content="width=device-width, initial-scale=1">\n',
                          '  <meta name="viewport" content="width=device-width, initial-scale=1">\n' + PREHIDE_SNIPPET,
                          1)
  if CUSTOM_UI_SCRIPT_TAG not in index:
    index = index.replace("</body>", CUSTOM_UI_SCRIPT_TAG + "</body>", 1)

  index_path.write_text(index, encoding="utf-8", newline="\n")
  custom_ui_path.write_text(CUSTOM_UI_JS, encoding="utf-8", newline="\n")
  print(f"Patched ADK browser assets: {browser_dir}")


def main() -> None:
  patch_adk_web_server()
  patch_browser_assets()
  print("ADK flight demo UI patch applied.")


if __name__ == "__main__":
  main()

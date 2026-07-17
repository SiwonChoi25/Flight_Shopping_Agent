"""Patch the installed ADK dev UI for the flight booking demo.

The demo intentionally keeps Google ADK as a dependency instead of vendoring it.
This script applies a small, idempotent runtime patch to the installed package
after `uv sync` so a fresh clone gets the same UI as the local demo:

* show only flight_shopping_agent in /list-apps
* expose /ap2/final-payment-results for the receipt menu
* replace the Eval tab with a final payment receipt view
* hide the agent selector and create/edit controls in the dev UI
"""

from __future__ import annotations

import importlib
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


CUSTOM_UI_JS = r'''(function () {
  const APP_NAME = "flight_shopping_agent";
  const DEFAULT_USER = "user";
  const RECEIPT_LABEL = "\uCD5C\uC885\uACB0\uC81C\uC601\uC218\uC99D";
  const TOP_TAB_LABELS = new Set(["Trace", "State", "Artifacts", "Sessions", RECEIPT_LABEL]);
  const panelId = "ap2-final-receipt-panel";
  const legacyButtonId = "ap2-final-receipt-button";
  const startedAt = Date.now();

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

  function openPanel() {
    ensurePanel();
    document.getElementById(panelId).classList.add("open");
    loadReceipts();
  }

  function closePanel() {
    const panel = document.getElementById(panelId);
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
    applyDemoChrome();
  }

  window.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closePanel();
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


def patch_adk_web_server() -> None:
  server_module = importlib.import_module("google.adk.cli.adk_web_server")
  server_path = Path(server_module.__file__)
  text = server_path.read_text(encoding="utf-8")

  if "ADK_FIXED_APP_NAME" not in text:
    if ORIGINAL_LIST_APPS not in text:
      raise RuntimeError("Could not find ADK list_apps block to patch.")
    text = text.replace(ORIGINAL_LIST_APPS, FIXED_LIST_APPS)

  if "/ap2/final-payment-results" not in text:
    marker = "    @deprecated(\n        \"Please use create_session instead."
    if marker not in text:
      raise RuntimeError("Could not find insertion point for AP2 receipt route.")
    text = text.replace(marker, FINAL_PAYMENT_RESULTS_ROUTE + "\n" + marker, 1)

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

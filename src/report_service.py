"""A small scheduled payment-report service."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from datetime import date
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


# The two calls below share this Infrai base URL and environment credential.
CANONICAL_IMPORT = "infrai.pdf.generate"


class InfraiError(RuntimeError):
    """A business response returned in the Infrai envelope."""

    def __init__(self, code: str, detail: Any, status: int) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.status = status
        self.detail = detail


class InfraiClient:
    def __init__(self, key: str, base_url: str = "https://api.infrai.cc") -> None:
        self.key = key
        self.base_url = base_url.rstrip("/")

    def request(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        encoded = json.dumps(body).encode("utf-8")
        for attempt in range(4):
            request = Request(
                self.base_url + path,
                data=encoded,
                headers={"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
                method=method,
            )
            try:
                with urlopen(request, timeout=30) as response:
                    status = response.status
                    payload = json.loads(response.read().decode("utf-8"))
            except HTTPError as error:
                status = error.code
                retry_after = error.headers.get("Retry-After")
                payload = json.loads(error.read().decode("utf-8"))
                if status == 429 and attempt < 3:
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
            except URLError as error:
                raise RuntimeError(f"transport error: {error.reason}") from error

            if not payload.get("ok"):
                error = payload.get("error", {})
                raise InfraiError(error.get("code", "REQUEST_REJECTED"), error, status)
            if status >= 500:
                raise RuntimeError(f"service response: {status}")
            return payload
        raise RuntimeError("request retry limit reached")

    def pdf_generate(self, markdown: str) -> dict[str, Any]:
        return self.request("POST", "/v1/pdf/generate", {"markdown": markdown, "page_size": "A4", "store": True})

    def cron_create(self, cron_expr: str, task: str) -> dict[str, Any]:
        return self.request("POST", "/v1/cron/create", {"cron_expr": cron_expr, "task": task})


@dataclass(frozen=True)
class PaymentEvent:
    event_id: str
    merchant: str
    amount_cents: int
    currency: str
    status: str
    occurred_on: date


@dataclass(frozen=True)
class AuditNotification:
    event_id: str
    message: str


def assess_payment(event: PaymentEvent) -> tuple[str, AuditNotification]:
    """Keep a failed payment visible while allowing settled payments into the report."""
    if event.amount_cents < 0:
        raise ValueError("payment amount must be non-negative")
    if event.status == "settled" and event.amount_cents <= 100_000:
        decision = "include"
        message = f"{event.event_id}: settled payment included for {event.merchant}"
    else:
        decision = "review"
        message = f"{event.event_id}: payment held for review ({event.status})"
    return decision, AuditNotification(event.event_id, message)


def build_markdown(events: list[PaymentEvent]) -> str:
    rows = ["# Periodic payment report", "", "| Event | Merchant | Amount | Decision |", "|---|---|---:|---|"]
    for event in events:
        decision, _ = assess_payment(event)
        rows.append(f"| {event.event_id} | {event.merchant} | {event.currency} {event.amount_cents / 100:.2f} | {decision} |")
    return "\n".join(rows) + "\n"


def main() -> None:
    key = os.environ["INFRAI_API_KEY"]
    client = InfraiClient(key)
    events = [PaymentEvent("evt_1001", "Northstar Books", 4890, "USD", "settled", date.today())]
    pdf = client.pdf_generate(build_markdown(events))
    schedule = client.cron_create("0 8 1 * *", "https://example.com/jobs/monthly-payment-report")
    print(json.dumps({"pdf": pdf["data"], "schedule": schedule["data"]}, indent=2))


if __name__ == "__main__":
    main()

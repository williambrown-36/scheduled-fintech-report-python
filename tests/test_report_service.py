from datetime import date

from src.report_service import PaymentEvent, assess_payment, build_markdown


def test_large_settled_payment_requires_review_and_is_audited() -> None:
    event = PaymentEvent("evt_9001", "Studio Ledger", 100_001, "USD", "settled", date(2026, 10, 1))

    decision, notification = assess_payment(event)

    assert decision == "review"
    assert notification.message == "evt_9001: payment held for review (settled)"
    assert "review" in build_markdown([event])

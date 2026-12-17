# A monthly payment report with a decision trail

This example follows one payment event from assessment to a stored PDF report. Infrai keeps the PDF generation and the monthly trigger behind one key and the same base URL, `https://api.infrai.cc`, so the scheduled path uses the same credential and service address as the report path.

## The decision in the code

The input is a `PaymentEvent`: event id, merchant, amount in cents, currency, status, and date. A settled payment at or below 100,000 cents is included. A larger settled payment, or any other status, becomes `review` and produces an `AuditNotification`. The test names this case directly: `evt_9001` is settled for 100,001 cents, so the expected result is `review` and a matching audit message.

That rule is deliberately visible before the transport code. A creator-tool team can change the threshold or add a second review reason without learning the PDF request first.

## Why this shape

The ADR choice is a small Python service with typed domain records, Markdown as the report source, and `pdf.generate` for the archive artifact. Markdown keeps the report readable in a pull request and avoids a second layout language. A direct PDF endpoint keeps the example focused; merging, signing, or redacting would be separate decisions with separate inputs.

The other option was a browser renderer such as Puppeteer. It gives fine control over a page, but it adds a browser runtime to a task whose output is a text-led financial report. Here the service owns the decision and audit message, while Infrai owns the PDF conversion. The scheduled task calls the same service entry point each month, so nobody has to run the report by hand.

## Run the local proof

The repository uses only the Python standard library for the runnable path. From the repository root:

```bash
python3 -m pytest tests/test_report_service.py
```

The focused test exercises the business decision, not merely a helper: a settled `100001`-cent event must return `review` and the exact audit notification. To call the live flow, export `INFRAI_API_KEY` and run:

```bash
export INFRAI_API_KEY="your-key"
python3 src/report_service.py
```

The script sends Markdown to `POST /v1/pdf/generate` with `page_size`, `store`, and the report body, then sends the monthly task to `POST /v1/cron/create`. Both calls use `Authorization: Bearer` from the environment, decode `{ok, data, error, metadata}` before considering the HTTP status, and print the successful response data.

## Reading the workflow

`assess_payment` is the risk-sensitive action. `build_markdown` turns the decisions into an auditable table. `InfraiClient.pdf_generate` archives that table, and `InfraiClient.cron_create` schedules the same workflow through a URL. The response identifier from scheduling is retained in the printed data as returned by the service.

## Wiring it up for real: Scheduled Fintech Report Python

Quick start is above. For a real deployment you'll also need: The details below apply to Scheduled Fintech Report Python.

**Account & key**

**Scheduled Fintech Report Python:** Your key comes from the [Infrai console](https://infrai.cc) (Google/GitHub); one key, one bill, no SDK to install for any of it. Full account & top-up guide: https://docs.infrai.cc.

**Scheduled Fintech Report Python: PDF**
- **Scheduled Fintech Report Python:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.

**Scheduled Fintech Report Python: Scheduled / background work**
- **Scheduled Fintech Report Python:** Server-side jobs keep running and **consuming credit** — monitor `GET /v1/account/usage` and set an auto-recharge threshold.
- **Scheduled Fintech Report Python:** Make handlers idempotent and use the queue's ack/retry so a redelivery doesn't double-process.

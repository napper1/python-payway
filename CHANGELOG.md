# Changelog

## Unreleased

- **Breaking:** every unsuccessful response without documented error details now raises
  `PaywayError`. Previously an unlisted status such as 408 or 504, or a 404/422 with no
  details, could return an empty model that looked like a success, and a non-JSON error
  body raised `requests.JSONDecodeError`.
- Customer and transaction search methods now time out after 30 seconds, and the GETs
  among them honour `max_retries`.
- `update_contact_details()` looks up and keeps the customer's current receipt preference
  when given a `PayWayCustomer` whose `send_email_receipts` is unset, instead of turning
  receipts off. This sends an extra GET.
- `PayWayCustomer` instances parsed from a response now populate `raw`.
- Hide `PayWayCard.card_number`, `PayWayCard.cvn`, `BankAccount.account_number` and
  `PayWayApiKey.key` from `repr()`.

## 0.1.0

- No API or runtime changes since 0.0.11.

## 0.0.11

- Add `get_latest_api_key()` for PayWay's secret API key renewal endpoint
  (`GET /api-keys/latest`). PayWay generates the next secret key 40 days before the
  current one expires and returns it here, so callers polling daily and persisting the
  result renew without an administrator creating a key in the PayWay website. Returns a
  `PayWayApiKey` with `key_name` (masked, safe to log) and `key` (the secret itself).

## 0.0.10

- Models parsed from a PayWay response now keep that response verbatim on `raw`.
  Parsing is lossy — keys PayWay sends but the dataclass does not declare are dropped
  (a real transaction loses `creditCard.cardScheme` and `creditCard.cardType`), absent
  keys come back as explicit `None`, and aliases rename them (`maskedCardNumber` is
  stored as `cardNumber`) — so `to_dict()` is a projection, not the payload. Callers
  persisting responses for auditing, reconciliation or dispute resolution should store
  `transaction.raw`. Models you construct yourself leave it `None`, and `raw` is not a
  dataclass field, so `to_dict()`, equality and `repr` are unchanged.

## 0.0.9

- Add `search_transactions_by_customer()`, `search_transactions_by_receipt()` and
  `search_transactions_by_order()`, matching PayWay's three documented search paths.
  Parameters are passed as query params and an optional `page` supports pagination.
- **Breaking:** remove `search_transactions(query)`. It built `GET /transactions<query>`, and
  `/transactions` only accepts POST, so any query that wasn't a `/search-*` path failed with
  405 Method Not Allowed. Use the three methods above instead.
- Add an optional `page` argument to `list_customers()`, so results past the first 20
  customers can be reached.
- **Breaking:** `constants.TOKEN_URL` now holds `/single-use-tokens`, the endpoint PayWay
  actually documents. The old value, `/single-use-tokens-redirect`, is not a PayWay endpoint
  and was unused. `constants.TOKEN_NO_REDIRECT` is removed — use `TOKEN_URL`.
- **Breaking:** remove the unused `constants.OWN_BANK_ACCOUNTS_URL`.

## 0.0.8

- Add opt-in transport retries to `Client` via `max_retries` and `retry_delay`
  constructor kwargs, following PayWay's retry guidance: resend on connection
  errors, timeouts and HTTP 429/503 (honouring `Retry-After`), never on other
  status codes, and never for a POST without an `Idempotency-Key`.
- Behaviour is unchanged unless `max_retries` is set — the default (`max_retries=0`)
  keeps the existing single-attempt behaviour.

## 0.0.7

- Simplify model serialization, raise minimum Python to 3.11.

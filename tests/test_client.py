from __future__ import annotations

import copy
import unittest
from unittest.mock import Mock, patch

import pytest
import requests

from payway.client import Client
from payway.exceptions import PaywayError
from payway.model import (
    BankAccount,
    PayWayApiKey,
    PayWayCard,
    PayWayCustomer,
    PayWayPayment,
    PayWayTransaction,
)
from payway.test_utils import load_json_file


class TestClient(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        merchant_id = "TEST"
        bank_account_id = "0000000A"
        publishable_api_key = "TPUBLISHABLE-API-KEY"
        secret_api_key = "TPUBLISHABLE-SECRET"

        cls.client = Client(
            merchant_id=merchant_id,
            bank_account_id=bank_account_id,
            publishable_api_key=publishable_api_key,
            secret_api_key=secret_api_key,
        )
        cls.customer = PayWayCustomer(
            customer_name="John Smith",
            email_address="johnsmith@example.com",
            send_email_receipts=False,  # not available in sandbox
            phone_number="0343232323",
            street="1 Test Street",
            street2="2 Test Street",
            city_name="Sydney",
            state="NSW",
            postal_code="2000",
        )
        cls.card = PayWayCard(
            card_number="4564710000000004",
            cvn="847",
            card_holder_name="Test",
            expiry_date_month="02",
            expiry_date_year="29",
        )
        cls.expired_card = PayWayCard(
            card_number="4564710000000012",
            cvn="963",
            card_holder_name="Test",
            expiry_date_month="02",
            expiry_date_year="15",
        )
        cls.stolen_card = PayWayCard(
            card_number="5163200000000016",
            cvn="728",
            card_holder_name="Test",
            expiry_date_month="12",
            expiry_date_year="29",
        )
        cls.declined_card = PayWayCard(
            card_number="4444333322221111",
            cvn="111",
            card_holder_name="Test",
            expiry_date_month="01",
            expiry_date_year="40",
        )
        cls.payment = PayWayPayment(
            customer_number="",
            transaction_type="payment",
            amount=10,
            currency="aud",
            order_number="5100",
            ip_address="127.0.0.1",
        )
        cls.pre_auth_payment = PayWayPayment(
            customer_number="",
            transaction_type="preAuth",
            amount=2.15,
            currency="aud",
            order_number="5110",
            ip_address="127.0.0.1",
        )
        cls.pre_auth_capture_payment = PayWayPayment(
            transaction_type="capture",
            parent_transaction_id="",
            amount=2.15,
            order_number="5111",
            ip_address="127.0.0.1",
        )
        cls.bank_account = BankAccount(
            account_name="Test",
            bsb="000-000",
            account_number="123456",
        )
        cls.invalid_bank_account = BankAccount(
            account_name="Test",
            bsb="000-001",
            account_number="123456",
        )

    @patch("requests.post")
    def test_create_token(self, mock_post) -> None:
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "singleUseTokenId": "2bcec36f-7b02-43db-b3ec-bfb65acfe272",
            "paymentMethod": "creditCard",
        }

        card = self.card
        token_response, errors = self.client.create_card_token(card)

        self.assertIsNotNone(token_response.token)
        self.assertEqual(token_response.token, "2bcec36f-7b02-43db-b3ec-bfb65acfe272")

    @patch("requests.post")
    def test_create_bank_account_token(self, mock_post) -> None:
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "singleUseTokenId": "3bcec36f-7b02-43db-b3ec-bfb65acfe272",
            "paymentMethod": "bankAccount",
        }
        bank_account = self.bank_account
        token_response, errors = self.client.create_bank_account_token(bank_account)
        token = token_response.token
        self.assertIsNotNone(token)
        self.assertEqual(token, "3bcec36f-7b02-43db-b3ec-bfb65acfe272")

    @patch("requests.post")
    def test_create_customer(self, mock_post) -> None:
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = load_json_file("tests/data/customer.json")
        card = self.card
        token_response, errors = self.client.create_card_token(card)
        customer = self.customer
        customer.token = token_response.token
        payway_customer, customer_errors = self.client.create_customer(customer)
        payway_customer_number = payway_customer.customer_number
        self.assertIsNotNone(payway_customer_number)
        self.assertEqual(payway_customer_number, "98")
        self.assertEqual(payway_customer.customer_name, "Rebecca Turing")
        self.assertEqual(payway_customer.email_address, "bect@example.net")

    @patch("requests.put")
    def test_create_customer_with_custom_id(self, mock_post) -> None:
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = load_json_file("tests/data/customer.json")
        customer = copy.deepcopy(self.customer)
        customer.custom_id = "a123"
        customer.token = "1234"
        payway_customer, customer_errors = self.client.create_customer(customer)
        payway_customer_number = payway_customer.customer_number
        self.assertIsNotNone(payway_customer_number)
        self.assertEqual(payway_customer_number, "98")

    @patch("requests.post")
    def test_process_payment(self, mock_post) -> None:
        # Take payment (using a credit card token)
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = load_json_file("tests/data/transaction.json")
        payment = copy.deepcopy(self.payment)
        payment.customer_number = "1"
        payment.token = "2bcec36f-7b02-43db-b3ec-bfb65acfe272"
        payment.order_number = "5200"
        payment.merchant_id = self.client.merchant_id
        transaction, errors = self.client.process_payment(payment)

        self.assertIsInstance(transaction, PayWayTransaction)
        self.assertIsNone(errors)
        self.assertIsNotNone(transaction.transaction_id)
        self.assertIsNotNone(transaction.receipt_number)
        self.assertEqual(transaction.status, "approved")
        self.assertEqual(transaction.response_code, "11")

    @patch("requests.post")
    def test_process_payment_keeps_the_raw_response(self, mock_post) -> None:
        """
        Parsing drops keys PayWay sent, so ``raw`` keeps the body verbatim for
        callers that persist responses for auditing or dispute resolution.
        """
        response = load_json_file("tests/data/transaction.json")
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = response
        payment = copy.deepcopy(self.payment)
        payment.customer_number = "1"
        payment.token = "2bcec36f-7b02-43db-b3ec-bfb65acfe272"
        payment.order_number = "5200"
        payment.merchant_id = self.client.merchant_id

        transaction, _ = self.client.process_payment(payment)

        self.assertEqual(transaction.raw, response)
        # cardScheme and cardType are not modelled, so only raw still has them.
        self.assertEqual(transaction.raw["creditCard"]["cardScheme"], "visa")
        self.assertNotIn("cardScheme", transaction.to_dict()["creditCard"])
        self.assertEqual(transaction.card.raw, response["creditCard"])

    @patch("requests.post")
    def test_process_payment_with_idempotency_key(self, mock_post) -> None:
        """
        Send a payment using a unique idempotency key to try and avoid duplicate POSTs
        https://www.payway.com.au/docs/rest.html#avoiding-duplicate-posts
        """
        mock_post.return_value.status_code = 200
        # load json file
        mock_post.return_value.json.return_value = load_json_file("tests/data/transaction.json")
        customer_number = "1"
        payment = copy.deepcopy(self.payment)
        payment.customer_number = customer_number
        payment.token = "2bcec36f-7b02-43db-b3ec-bfb65acfe272"
        payment.order_number = "5200"
        payment.merchant_id = self.client.merchant_id
        idempotency_key = "f223179b-da1d-474b-a6fc-b78bc429f76d"
        transaction, errors = self.client.process_payment(
            payment,
            idempotency_key=idempotency_key,
        )
        self.assertIsInstance(transaction, PayWayTransaction)
        self.assertIsNone(errors)
        self.assertIsNotNone(transaction.transaction_id)
        self.assertIsNotNone(transaction.receipt_number)
        self.assertEqual(transaction.status, "approved")
        self.assertEqual(transaction.response_code, "11")

    @patch("requests.get")
    def test_get_transaction_card(self, mock_get) -> None:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = load_json_file("tests/data/card_transaction.json")
        transaction, errors = self.client.get_transaction(
            1179985404,
        )
        self.assertIsNotNone(transaction)
        self.assertIsNotNone(transaction.transaction_id)
        self.assertEqual(transaction.transaction_id, 1179985404)

    @patch("requests.post")
    def test_void(self, mock_post) -> None:
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = load_json_file("tests/data/void_transaction.json")
        void_transaction, void_errors = self.client.void_transaction(1179985404)
        self.assertIsNone(void_errors)
        self.assertIsNotNone(void_transaction)
        self.assertEqual(void_transaction.status, "voided")

    @patch("requests.post")
    def test_refund(self, mock_post) -> None:
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = load_json_file("tests/data/refund_transaction.json")
        transaction, errors = self.client.refund_transaction(
            transaction_id="1179985404",
            amount="100",
        )
        self.assertIsNotNone(transaction)
        self.assertEqual(transaction.status, "refunded")

    @patch("requests.get")
    def test_get_customer(self, mock_get) -> None:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = load_json_file("tests/data/customer.json")
        customer, customer_errors = self.client.get_customer("98")
        self.assertIsNotNone(customer)
        self.assertIsNone(customer_errors)
        self.assertEqual(customer.customer_number, "98")
        self.assertEqual(customer.customer_name, "Rebecca Turing")

    @patch("requests.put")
    def test_update_payment_setup_card(self, mock_post) -> None:
        # update card or bank account in PayWay from token
        mock_post.return_value.status_code = 200
        mock_post.return_value.json.return_value = {
            "stopped": False,
            "paymentMethod": "creditCard",
        }
        ps, ps_errors = self.client.update_payment_setup(
            token="4bcec36f-7b02-43db-b3ec-bfb65acfe272",
            customer_id="1",
        )
        self.assertIsNone(ps_errors)
        self.assertIsNotNone(ps)

    @patch("requests.get")
    def test_get_latest_api_key(self, mock_get) -> None:
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            "keyName": "T10000_SEC...1A4",
            "key": "T10000_SEC_RANDOM_RANDOM_RANDOM_1A4",
        }

        api_key, errors = self.client.get_latest_api_key()

        self.assertIsNone(errors)
        self.assertEqual(api_key.key_name, "T10000_SEC...1A4")
        self.assertEqual(api_key.key, "T10000_SEC_RANDOM_RANDOM_RANDOM_1A4")
        self.assertEqual(mock_get.call_args.kwargs["url"], "https://api.payway.com.au/rest/v1/api-keys/latest")
        self.assertEqual(mock_get.call_args.kwargs["auth"], ("TPUBLISHABLE-SECRET", ""))

    @patch("requests.get")
    def test_get_latest_api_key_returns_the_replacement_key(self, mock_get) -> None:
        """
        PayWay generates the next secret key 40 days before the current one expires and
        returns it here in place of the key that authenticated the request.
        """
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = {
            "keyName": "T10000_SEC...9B2",
            "key": "T10000_SEC_NEXT_NEXT_NEXT_9B2",
        }

        api_key, errors = self.client.get_latest_api_key()

        self.assertIsNone(errors)
        self.assertNotEqual(api_key.key, self.client.secret_api_key)
        self.assertEqual(api_key.key, "T10000_SEC_NEXT_NEXT_NEXT_9B2")

    @patch("requests.get")
    def test_get_latest_api_key_returns_payway_errors(self, mock_get) -> None:
        mock_get.return_value.status_code = 422
        mock_get.return_value.json.return_value = {
            "data": [{"fieldName": "apiKey", "message": "Invalid API key.", "fieldValue": ""}]
        }

        api_key, errors = self.client.get_latest_api_key()

        self.assertIsNone(api_key)
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0].message, "Invalid API key.")

    @patch("requests.get")
    def test_get_latest_api_key_raises_when_the_current_key_is_rejected(self, mock_get) -> None:
        """
        Renewal chains off the live key, so an expired one cannot fetch its replacement -
        recovering needs an administrator to create a key in the PayWay website.
        """
        mock_get.return_value.status_code = 401
        mock_get.return_value.reason = "Unauthorized"
        mock_get.return_value.url = "https://api.payway.com.au/rest/v1/api-keys/latest"

        with self.assertRaises(PaywayError) as context:
            self.client.get_latest_api_key()

        self.assertIn("401", str(context.exception))

    @patch("requests.post")
    def test_unlisted_error_status_raises(self, mock_post: Mock) -> None:
        mock_post.return_value.status_code = 504
        mock_post.return_value.json.return_value = {}

        with pytest.raises(PaywayError, match="504"):
            self.client.process_payment(self.payment)

    @patch("requests.post")
    def test_error_without_details_raises(self, mock_post: Mock) -> None:
        mock_post.return_value.status_code = 422
        mock_post.return_value.json.return_value = {"data": []}

        with pytest.raises(PaywayError, match="422"):
            self.client.process_payment(self.payment)

    @patch("requests.post")
    def test_non_json_gateway_error_raises_payway_error(self, mock_post: Mock) -> None:
        mock_post.return_value.status_code = 502
        mock_post.return_value.json.side_effect = requests.JSONDecodeError("invalid", "", 0)

        with pytest.raises(PaywayError, match="502"):
            self.client.process_payment(self.payment)

    @patch("requests.get")
    def test_non_json_not_found_raises_payway_error(self, mock_get: Mock) -> None:
        mock_get.return_value.status_code = 404
        mock_get.return_value.json.side_effect = requests.JSONDecodeError("invalid", "", 0)

        with pytest.raises(PaywayError, match="404"):
            self.client.get_transaction(1)

    @patch("requests.post")
    def test_non_object_json_error_raises_payway_error(self, mock_post: Mock) -> None:
        mock_post.return_value.status_code = 422
        mock_post.return_value.json.return_value = []

        with pytest.raises(PaywayError, match="422"):
            self.client.process_payment(self.payment)

    @patch("requests.post")
    def test_null_error_details_raises_payway_error(self, mock_post: Mock) -> None:
        mock_post.return_value.status_code = 422
        mock_post.return_value.json.return_value = {"data": None}

        with pytest.raises(PaywayError, match="422"):
            self.client.process_payment(self.payment)

    @patch("requests.get")
    def test_get_customer_keeps_the_raw_response(self, mock_get: Mock) -> None:
        customer_json = load_json_file("tests/data/customer.json")
        mock_get.return_value.status_code = 200
        mock_get.return_value.json.return_value = customer_json

        customer, _ = self.client.get_customer("1")

        self.assertEqual(customer.raw, customer_json)

    def test_repr_hides_secrets(self) -> None:
        card = PayWayCard(card_number="4564710000000004", cvn="847")
        bank_account = BankAccount(account_name="Test", bsb="000-000", account_number="12345678")
        api_key = PayWayApiKey(key_name="T10000_SEC...1A4", key="T10000_SEC_RANDOM_1A4")

        self.assertNotIn("4564710000000004", repr(card))
        self.assertNotIn("847", repr(card))
        self.assertNotIn("12345678", repr(bank_account))
        self.assertNotIn("T10000_SEC_RANDOM_1A4", repr(api_key))


class TestClientRetries(unittest.TestCase):
    def setUp(self) -> None:
        self.client = Client(
            merchant_id="TEST",
            bank_account_id="0000000A",
            publishable_api_key="TPUBLISHABLE-API-KEY",
            secret_api_key="TPUBLISHABLE-SECRET",
            max_retries=2,
            retry_delay=0.1,
        )
        self.payment = PayWayPayment(
            customer_number="1",
            transaction_type="payment",
            amount=10,
            currency="aud",
            order_number="5100",
            ip_address="127.0.0.1",
        )
        self.transaction_json = load_json_file("tests/data/transaction.json")

    @patch("payway.base.time.sleep")
    @patch("requests.post")
    def test_connection_error_then_success_resends_same_idempotency_key(self, mock_post, mock_sleep) -> None:
        success = Mock(status_code=200)
        success.json.return_value = self.transaction_json
        mock_post.side_effect = [requests.ConnectionError("connection reset"), success]
        transaction, errors = self.client.process_payment(self.payment, idempotency_key="key-123")
        self.assertIsNone(errors)
        self.assertEqual(transaction.status, "approved")
        self.assertEqual(mock_post.call_count, 2)
        keys = [call.kwargs["headers"]["Idempotency-Key"] for call in mock_post.call_args_list]
        self.assertEqual(keys, ["key-123", "key-123"])

    @patch("payway.base.time.sleep")
    @patch("requests.post")
    def test_429_waits_then_succeeds(self, mock_post, mock_sleep) -> None:
        success = Mock(status_code=200)
        success.json.return_value = self.transaction_json
        mock_post.side_effect = [Mock(status_code=429, headers={}), success]
        transaction, errors = self.client.process_payment(self.payment, idempotency_key="key-123")
        self.assertIsNone(errors)
        self.assertEqual(transaction.status, "approved")
        self.assertEqual(mock_post.call_count, 2)
        mock_sleep.assert_called_once_with(0.1)

    @patch("payway.base.time.sleep")
    @patch("requests.post")
    def test_429_honours_retry_after_header(self, mock_post, mock_sleep) -> None:
        success = Mock(status_code=200)
        success.json.return_value = self.transaction_json
        mock_post.side_effect = [Mock(status_code=429, headers={"Retry-After": "3"}), success]
        transaction, errors = self.client.process_payment(self.payment, idempotency_key="key-123")
        self.assertIsNone(errors)
        mock_sleep.assert_called_once_with(3.0)

    @patch("payway.base.time.sleep")
    @patch("requests.post")
    def test_503_exhausting_retries_raises_failure(self, mock_post, mock_sleep) -> None:
        mock_post.side_effect = [Mock(status_code=503, headers={}) for _ in range(3)]
        with self.assertRaises(PaywayError):
            self.client.process_payment(self.payment, idempotency_key="key-123")
        self.assertEqual(mock_post.call_count, 3)

    @patch("payway.base.time.sleep")
    @patch("requests.post")
    def test_500_is_not_retried(self, mock_post, mock_sleep) -> None:
        response = Mock(status_code=500)
        response.json.side_effect = requests.JSONDecodeError("invalid", "", 0)
        mock_post.return_value = response
        with self.assertRaises(PaywayError):
            self.client.process_payment(self.payment, idempotency_key="key-123")
        self.assertEqual(mock_post.call_count, 1)
        mock_sleep.assert_not_called()

    @patch("payway.base.time.sleep")
    @patch("requests.post")
    def test_post_without_idempotency_key_is_not_retried(self, mock_post, mock_sleep) -> None:
        mock_post.side_effect = requests.ConnectionError("connection reset")
        with self.assertRaises(requests.ConnectionError):
            self.client.process_payment(self.payment)
        self.assertEqual(mock_post.call_count, 1)
        mock_sleep.assert_not_called()

    @patch("payway.base.time.sleep")
    @patch("requests.post")
    def test_max_retries_zero_default_is_single_attempt(self, mock_post, mock_sleep) -> None:
        client = Client(
            merchant_id="TEST",
            bank_account_id="0000000A",
            publishable_api_key="TPUBLISHABLE-API-KEY",
            secret_api_key="TPUBLISHABLE-SECRET",
        )
        mock_post.side_effect = requests.ConnectionError("connection reset")
        with self.assertRaises(requests.ConnectionError):
            client.process_payment(self.payment, idempotency_key="key-123")
        self.assertEqual(mock_post.call_count, 1)
        mock_sleep.assert_not_called()

    @patch("payway.base.time.sleep")
    @patch("requests.get")
    def test_get_is_retried_on_connection_error(self, mock_get, mock_sleep) -> None:
        success = Mock(status_code=200)
        success.json.return_value = self.transaction_json
        mock_get.side_effect = [requests.ConnectionError("connection reset"), success]
        transaction, errors = self.client.get_transaction(1179985404)
        self.assertIsNone(errors)
        self.assertIsNotNone(transaction.transaction_id)
        self.assertEqual(mock_get.call_count, 2)

    @patch("payway.base.time.sleep")
    @patch("requests.Session.get")
    def test_search_is_retried_on_timeout(self, mock_get: Mock, mock_sleep: Mock) -> None:
        mock_get.side_effect = [requests.Timeout("timed out"), Mock(status_code=200)]

        self.client.search_transactions_by_customer(1)

        self.assertEqual(mock_get.call_count, 2)
        mock_sleep.assert_called_once_with(0.1)

    @patch("payway.base.time.sleep")
    @patch("requests.Session.get")
    def test_list_customers_is_retried_on_timeout(self, mock_get: Mock, mock_sleep: Mock) -> None:
        mock_get.side_effect = [requests.Timeout("timed out"), Mock(status_code=200)]

        self.client.list_customers()

        self.assertEqual(mock_get.call_count, 2)
        mock_sleep.assert_called_once_with(0.1)

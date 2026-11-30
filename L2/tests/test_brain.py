import json
import os
import tempfile
import unittest
from pathlib import Path

from pydantic import ValidationError

from app.brain.brain import ProcessRequest, SessionRequest, converse, health, ledger, process_compat, summary
from app.brain.ledger import (
    get_customer_balance,
    get_daily_totals,
    init_db,
    seed_customer,
)
from app.brain.matcher import match_customer
from app.brain.nlu import extract_intent_and_entities
from app.brain.numbers import normalize_spoken_number
from app.main import app


class TestNumberNormalizer(unittest.TestCase):
    def test_hindi_composite_numbers(self):
        self.assertEqual(normalize_spoken_number("do sau pachaas", "hi"), 250)
        self.assertEqual(normalize_spoken_number("paanch sau", "hi"), 500)
        self.assertEqual(normalize_spoken_number("ek hazaar do sau tees", "hi"), 1230)
        self.assertEqual(normalize_spoken_number("saath rupay", "hi"), 60)
        self.assertEqual(normalize_spoken_number("sattar rupay", "hi"), 70)
        self.assertEqual(normalize_spoken_number("assi rupay", "hi"), 80)

    def test_hindi_colloquial_fractions(self):
        self.assertEqual(normalize_spoken_number("dedh sau", "hi"), 150)
        self.assertEqual(normalize_spoken_number("dhai sau", "hi"), 250)
        self.assertEqual(normalize_spoken_number("sava sau", "hi"), 125)
        self.assertEqual(normalize_spoken_number("sadhe teen sau", "hi"), 350)

    def test_english_numbers_and_digits(self):
        self.assertEqual(normalize_spoken_number("two hundred fifty", "en"), 250)
        self.assertEqual(normalize_spoken_number("one thousand five hundred", "en"), 1500)
        self.assertEqual(normalize_spoken_number("Rs 1,250/-", "en"), 1250)


class TestCustomerMatcher(unittest.TestCase):
    def test_phonetic_and_fuzzy_match(self):
        existing = ["Ramesh", "Shukla", "Vikram"]
        res = match_customer("Rames", existing)
        self.assertIn(res.status, {"exact", "fuzzy"})
        self.assertEqual(res.matched_name, "Ramesh")

        res_phon = match_customer("Sukla", existing)
        self.assertEqual(res_phon.status, "fuzzy")
        self.assertEqual(res_phon.matched_name, "Shukla")

    def test_ambiguous_customer_detection(self):
        existing = ["Ramesh Verma", "Ramesh Gupta", "Suresh"]
        res = match_customer("Ramesh", existing)
        self.assertEqual(res.status, "ambiguous")
        self.assertEqual(set(res.candidates), {"Ramesh Verma", "Ramesh Gupta"})


class TestNLU(unittest.TestCase):
    def test_core_intents(self):
        credit = extract_intent_and_entities("Ramesh ko do sau pachaas rupay udhaar likh do", "hi")
        self.assertEqual(credit.type, "credit_given")
        self.assertEqual(credit.party, "Ramesh")
        self.assertEqual(credit.amount, 250)

        payment = extract_intent_and_entities("Suresh ne 500 jama kiye", "hi")
        self.assertEqual(payment.type, "payment_received")
        self.assertEqual(payment.party, "Suresh")
        self.assertEqual(payment.amount, 500)

        query = extract_intent_and_entities("How much does Ramesh owe", "en")
        self.assertEqual(query.type, "query")
        self.assertEqual(query.party, "Ramesh")

        correction = extract_intent_and_entities("last entry galat tha, 150 kar do", "hi")
        self.assertEqual(correction.type, "undo")
        self.assertEqual(correction.amount, 150)


class TestBrainAPIAndDialogue(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_ledger.db")
        self._orig_env = {
            "DB_PATH": os.environ.get("DB_PATH"),
            "MOCK_MODE": os.environ.get("MOCK_MODE"),
            "L2_MODE": os.environ.get("L2_MODE"),
            "LLM_API_KEY": os.environ.get("LLM_API_KEY"),
        }
        os.environ["DB_PATH"] = self.db_path
        os.environ["MOCK_MODE"] = "0"
        os.environ["L2_MODE"] = "lite"
        os.environ["LLM_API_KEY"] = ""
        init_db(self.db_path)

    def tearDown(self):
        for k, v in self._orig_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.tmpdir.cleanup()

    def _post_converse(self, session_id: str, text: str, language: str = "hi", confidence: float = 0.95) -> dict:
        req = SessionRequest(
            session_id=session_id,
            text=text,
            language=language,
            confidence=confidence,
        )
        return converse(req).model_dump()

    def test_routes_registered_and_schema_validation(self):
        paths = {route.path for route in app.routes}
        self.assertTrue({"/health", "/converse", "/ledger", "/summary", "/process"}.issubset(paths))
        with self.assertRaises(ValidationError):
            SessionRequest(session_id="s0", text="hi", language="en", confidence=1.5)

    def test_process_compat_and_pending_metadata(self):
        seed_customer(self.db_path, "Ramesh Verma")
        seed_customer(self.db_path, "Ramesh Gupta")

        d1 = self._post_converse("s-compat", "Add 200 credit for Ramesh", "en", 0.95)
        self.assertTrue(d1["needs_confirmation"])
        self.assertEqual(d1["pending_reason"], "ambiguous_customer")
        self.assertEqual(set(d1["candidates"]), {"Ramesh Verma", "Ramesh Gupta"})

        p1 = process_compat(ProcessRequest(session_id="s-compat2", text="Add 150 credit for Amit", language="en")).model_dump()
        self.assertTrue(p1["action"]["requiresConfirmation"])
        self.assertIn("Amit", p1["reply"])

    def test_health_no_keys_required(self):
        data = health()
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["mode"], "lite")
        self.assertEqual(data["llm_status"], "key not set")

    def test_core_flow_confirm_then_query(self):
        # First entry requires confirmation and does not save prematurely
        d1 = self._post_converse("s1", "Ramesh ko do sau pachaas rupay udhaar likh do", "hi", 0.95)
        self.assertEqual(d1["action"], "credit_given")
        self.assertTrue(d1["needs_confirmation"])
        self.assertEqual(get_customer_balance(self.db_path, "Ramesh"), 0)

        # User confirms
        d2 = self._post_converse("s1", "haan", "hi", 0.95)
        self.assertFalse(d2["needs_confirmation"])
        self.assertEqual(get_customer_balance(self.db_path, "Ramesh"), 250)
        self.assertLessEqual(len(d2["reply_text"].split()), 14)

        # Repeat customer normal amount saves directly without confirmation
        d3 = self._post_converse("s1", "Ramesh ne 100 rupay jama kiye", "hi", 0.95)
        self.assertEqual(d3["action"], "payment_received")
        self.assertFalse(d3["needs_confirmation"])
        self.assertEqual(get_customer_balance(self.db_path, "Ramesh"), 150)

        # Query balance
        d4 = self._post_converse("s1", "How much does Ramesh owe?", "en", 0.95)
        self.assertEqual(d4["action"], "query")
        self.assertIn("150", d4["reply_text"])

        # Ledger and summary endpoints reflect current state
        led = ledger(session_id="s1")
        self.assertEqual(len(led["entries"]), 2)
        summ = summary()
        self.assertEqual(summ["daily"]["credit_total"], 250)
        self.assertEqual(summ["daily"]["payment_total"], 100)

    def test_low_confidence_repeat_once_then_typed_fallback(self):
        d1 = self._post_converse("s2", "Ramesh ko 500 udhaar", "en", 0.4)
        self.assertTrue(d1["needs_confirmation"])
        self.assertIn("repeat", d1["reply_text"].lower())
        self.assertEqual(get_customer_balance(self.db_path, "Ramesh"), 0)

        d2 = self._post_converse("s2", "Ramesh ko 500 udhaar", "en", 0.4)
        self.assertTrue(d2["needs_confirmation"])
        self.assertIn("typed", d2["reply_text"].lower())
        self.assertEqual(get_customer_balance(self.db_path, "Ramesh"), 0)

    def test_large_amount_requires_confirmation_and_cancel_works(self):
        seed_customer(self.db_path, "Suresh")
        self._post_converse("s3", "Suresh ko 100 udhaar likho", "hi", 0.95)
        self._post_converse("s3", "haan", "hi", 0.95)

        d_big = self._post_converse("s3", "Suresh ko 3500 udhaar likho", "hi", 0.95)
        self.assertTrue(d_big["needs_confirmation"])
        self.assertEqual(get_customer_balance(self.db_path, "Suresh"), 100)

        d_cancel = self._post_converse("s3", "nahi", "hi", 0.95)
        self.assertFalse(d_cancel["needs_confirmation"])
        self.assertEqual(get_customer_balance(self.db_path, "Suresh"), 100)

    def test_ambiguous_customer_clarification_flow(self):
        seed_customer(self.db_path, "Ramesh Verma")
        seed_customer(self.db_path, "Ramesh Gupta")

        d1 = self._post_converse("s4", "Add 200 credit for Ramesh", "en", 0.95)
        self.assertTrue(d1["needs_confirmation"])
        self.assertIn("Ramesh Verma", d1["reply_text"])
        self.assertIn("Ramesh Gupta", d1["reply_text"])

        d2 = self._post_converse("s4", "Ramesh Gupta", "en", 0.95)
        self.assertTrue(d2["needs_confirmation"])
        d3 = self._post_converse("s4", "yes", "en", 0.95)
        self.assertFalse(d3["needs_confirmation"])
        self.assertEqual(get_customer_balance(self.db_path, "Ramesh Gupta"), 200)
        self.assertEqual(get_customer_balance(self.db_path, "Ramesh Verma"), 0)

    def test_undo_and_correction_and_daily_totals(self):
        seed_customer(self.db_path, "Amit")
        self._post_converse("s5", "Add 300 credit for Amit", "en", 0.95)
        self._post_converse("s5", "yes", "en", 0.95)
        self.assertEqual(get_customer_balance(self.db_path, "Amit"), 300)

        d_corr = self._post_converse("s5", "last entry galat tha, 150 kar do", "hi", 0.95)
        self.assertEqual(d_corr["action"], "undo")
        self.assertEqual(get_customer_balance(self.db_path, "Amit"), 150)

        totals = get_daily_totals(self.db_path)
        self.assertEqual(totals["credit_total"], 150)

        d_undo = self._post_converse("s5", "undo last entry", "en", 0.95)
        self.assertEqual(d_undo["action"], "undo")
        self.assertEqual(get_customer_balance(self.db_path, "Amit"), 0)

    def test_mock_mode_and_pro_without_key(self):
        os.environ["MOCK_MODE"] = "1"
        d_mock = self._post_converse("s6", "anything", "en", 0.95)
        self.assertIn("Mock mode", d_mock["reply_text"])

        os.environ["MOCK_MODE"] = "0"
        os.environ["L2_MODE"] = "pro"
        os.environ["LLM_API_KEY"] = ""
        h = health()
        self.assertEqual(h["mode"], "pro")
        self.assertEqual(h["llm_status"], "key not set")

        d_pro = self._post_converse("s6", "Add 100 credit for Neha", "en", 0.95)
        self.assertTrue(d_pro["needs_confirmation"])

    def test_100_sentence_dataset_accuracy(self):
        dataset_path = Path(__file__).resolve().parent / "dataset_100.json"
        samples = json.loads(dataset_path.read_text(encoding="utf-8"))
        self.assertEqual(len(samples), 100)

        correct = 0
        for row in samples:
            res = extract_intent_and_entities(row["text"], row["language"])
            exp_party = row["expected_party"]
            ok_party = (
                (res.party == exp_party)
                if exp_party is not None
                else (res.party is None or res.is_daily_query or res.type == "undo")
            )
            if res.type == row["expected_type"] and res.amount == row["expected_amount"] and ok_party:
                correct += 1

        accuracy = correct / len(samples)
        self.assertGreaterEqual(accuracy, 0.95)


if __name__ == "__main__":
    unittest.main()

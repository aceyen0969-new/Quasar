import unittest

from security.bot_detector import evaluate_request, reset_state
from security.usage_guard import reserve_request, reset_usage_state


class TestSecurityEngine(unittest.TestCase):
    def setUp(self):
        reset_state()
        reset_usage_state()

    def test_normal_message_is_allowed(self):
        result = evaluate_request(
            "visitor-1",
            "Can you explain the technologies used in this portfolio?",
            now=1000,
        )

        self.assertEqual(result["action"], "allow")
        self.assertEqual(result["score"], 0)

    def test_repeated_message_is_flagged(self):
        message = "Please tell me about the portfolio projects."

        evaluate_request("visitor-1", message, now=1000)
        evaluate_request("visitor-1", message, now=1001)
        result = evaluate_request("visitor-1", message, now=1002)

        self.assertIn("repeated_message", result["reasons"])
        self.assertGreaterEqual(result["score"], 30)
        self.assertEqual(result["action"], "monitor")

    def test_native_analyzer_returns_expected_metrics(self):
        result = evaluate_request(
            "visitor-1",
            "hello hello hello hello hello hello hello hello",
            now=1000,
        )

        self.assertIn("repeated_token_ratio", result["metrics"])
        self.assertIn("symbol_ratio", result["metrics"])

    def test_global_request_budget(self):
        allowed, _ = reserve_request(
            "hello",
            [],
            "system",
            now=1000,
        )

        self.assertTrue(allowed)

    def test_token_estimate_includes_output_reserve(self):
        allowed, details = reserve_request(
            "hello",
            [],
            "system",
            now=1000,
        )

        self.assertTrue(allowed)
        self.assertGreaterEqual(details["estimated_tokens"], 2050)


if __name__ == "__main__":
    unittest.main(verbosity=2)
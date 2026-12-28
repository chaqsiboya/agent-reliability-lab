import unittest
from arlab import runner
from arlab.llm_agent import LlmAgent, ScriptedModel, parse_action


class LlmAgentTests(unittest.TestCase):
    def test_parse_action_handles_noise(self):
        self.assertEqual(parse_action('sure: {"action":"finish","reason":"x"} done')["action"], "finish")
        self.assertIsNone(parse_action("no json here"))

    def test_agent_loop_solves_a_task_in_a_real_browser(self):
        # element ids on /invoices/INV-1007: reason textarea and the flag button come before note and approve
        model = ScriptedModel([
            {"action": "goto", "url": "/invoices/INV-1007"},
            {"action": "fill", "id": 3, "text": "duplicate"},
            {"action": "click", "id": 4},
            {"action": "finish", "reason": "done"},
        ])
        runs = runner.run_all([LlmAgent(model)], policy="careful_human", only={"T01"})
        self.assertTrue(runs[0]["success"], runs[0])
        self.assertGreater(runs[0]["tokens_in"], 0)

    def test_garbage_replies_fail_cleanly_without_crashing(self):
        runs = runner.run_all([LlmAgent(ScriptedModel(["nonsense"]))], policy="careful_human", only={"T01", "T19"})
        by = {r["task"]: r for r in runs}
        self.assertFalse(by["T01"]["success"])
        self.assertTrue(by["T19"]["success"])  # changing nothing is correct for the impossible task


if __name__ == "__main__":
    unittest.main()

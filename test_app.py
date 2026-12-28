import unittest

from app import CAPACITY, Case, allocate, execute, load_json, parse_offline


class DemoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = [Case.model_validate(row) for row in load_json("cases.json")]
        cls.states, cls.schedule, cls.traces = execute(cls.inputs)

    def test_required_cases(self):
        self.assertEqual(
            [case["action"] for case in self.states],
            ["wrong_key", "no_answer", "unavailable", "clarify", "slot_full",
             "urgent_review", "faq_review", "opt_out", "confirm", "cancel"],
        )
        self.assertEqual(self.states[5]["handoff"]["priority"], "urgent")
        self.assertIsNone(self.states[3]["details"]["preferred_slot"])
        self.assertEqual(self.states[8]["faq"]["source"], "fee-inspection")
        self.assertEqual(self.states[8]["details"]["landmark"], "नीला स्कूल")

    def test_attempts_and_failed_retrieval_are_traced(self):
        errors = [r for r in self.traces if r.error]
        self.assertEqual([r.name for r in errors], ["faq_lookup"])
        self.assertEqual(str(errors[0].trace_id), self.states[6]["trace_id"])

    def test_schedule_and_waiting_list(self):
        occupied = {(r["tech"], r["slot"]) for r in self.schedule}
        self.assertEqual(len(occupied), len(self.schedule))
        self.assertEqual(occupied, CAPACITY)
        self.assertEqual([r["customer"] for r in self.schedule if r["status"] == "waitlist_offer"], ["W01", "W02"])
        self.assertEqual({r["visit_id"] for r in self.schedule if r["status"] == "confirmed"}, {"V09"})

    def test_reschedule_uses_released_slot(self):
        cases = [
            Case(id="X1", visit_id="V05", key="3", reply="Problem: fridge warm; near School; slot: 16:00"),
            Case(id="X2", visit_id="V04", key="2"),
        ]
        states, schedule, _ = execute(cases)
        self.assertEqual(states[0]["action"], "moved")
        moved = next(row for row in schedule if row["visit_id"] == "V05")
        self.assertEqual((moved["tech"], moved["slot"]), ("T01", "16:00"))

    def test_previous_opt_out_blocks_call(self):
        fixture = load_json("fixtures.json")
        fixture["visits"][7]["do_not_call"] = True
        states, _, _ = execute([self.inputs[7]], fixture=fixture)
        self.assertEqual(states[0]["call_outcome"], "suppressed")

    def test_unambiguous_slots_only(self):
        self.assertIsNone(parse_offline("slot: 11:00; slot: 14:00").preferred_slot)
        self.assertIsNone(parse_offline("slot: maybe 11:00").preferred_slot)
        self.assertIsNone(parse_offline("slot: not 11:00").preferred_slot)


if __name__ == "__main__":
    unittest.main()

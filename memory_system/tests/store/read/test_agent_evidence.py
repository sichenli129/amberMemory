"""view.evidence (0.6.0): an agent reads the sources behind a memory it can see,
never another agent's private source, never through a hidden memory.

All data is synthetic.
"""

import unittest

from memory_system import NotFoundError, ValidationError
from memory_system.tests.testkit import AGENT_A, AGENT_B, OWNER, StoreTestBase

UNKNOWN_ID = "00000000-0000-4000-8000-999999999999"


class AgentEvidenceTests(StoreTestBase):
    def test_a_shared_memory_shows_its_evidence_primary_first(self):
        primary = self.fx.make_source(self.cmd(), content="I moved to Clementi last week.")
        memory = self.fx.make_memory(self.cmd(), primary, text="The owner lives in Clementi.")
        support = self.fx.make_source(self.cmd(), content="My new address is in Clementi.")
        self.store.add_memory_source(OWNER, self.cmd(), memory_id=memory,
                                       source_id=support, evidence_role="supporting",
                                       expected_version=1)
        found = self.store.agent_view(AGENT_A).evidence(memory)
        self.assertEqual([e.content for e in found],
                         ["I moved to Clementi last week.", "My new address is in Clementi."])
        self.assertEqual([e.evidence_role for e in found], ["primary", "supporting"])
        self.assertEqual(found[0].speaker_role, "user")
        self.assertFalse(hasattr(found[0], "metadata_json"))
        self.assertFalse(hasattr(found[0], "conversation_id"))

    def test_another_agents_private_source_is_never_shown(self):
        shared = self.fx.make_source(self.cmd(), content="Shared evidence.")
        memory = self.fx.make_memory(self.cmd(), shared, text="A shared fact.")
        private = self.fx.make_source(self.cmd(), content="Agent B's private note.",
                                      actor=AGENT_B, agent_id=AGENT_B.actor_id)
        self.store.add_memory_source(OWNER, self.cmd(), memory_id=memory,
                                       source_id=private, evidence_role="supporting",
                                       expected_version=1)
        seen_by_a = [e.content for e in self.store.agent_view(AGENT_A).evidence(memory)]
        seen_by_b = [e.content for e in self.store.agent_view(AGENT_B).evidence(memory)]
        self.assertEqual(seen_by_a, ["Shared evidence."])
        self.assertEqual(seen_by_b, ["Shared evidence.", "Agent B's private note."])

    def test_a_hidden_or_unknown_memory_gives_the_same_error(self):
        source = self.fx.make_source(self.cmd())
        private = self.fx.make_memory(self.cmd(), source, text="B only.", actor=AGENT_B,
                                      scope_type="agent_private", agent_id=AGENT_B.actor_id)
        deleted = self.fx.make_memory(self.cmd(), source, text="Gone.")
        self.store.soft_delete_memory(OWNER, self.cmd(), memory_id=deleted,
                                      expected_version=1, reason="test")
        view = self.store.agent_view(AGENT_A)
        for memory_id in (private, deleted, UNKNOWN_ID):
            with self.assertRaises(NotFoundError):
                view.evidence(memory_id)
        with self.assertRaises(ValidationError):
            view.evidence("not-a-uuid")

    def test_an_older_version_needs_include_history(self):
        source = self.fx.make_source(self.cmd(), content="I lived in the dorm.")
        old = self.fx.make_memory(self.cmd(), source, text="The owner lives in the dorm.")
        newer = self.fx.make_source(self.cmd(), content="I moved out of the dorm.")
        self.store.supersede_memory(
            OWNER, self.cmd(), old_memory_id=old, expected_old_version=1,
            text="The owner lives in Clementi.", memory_type="semantic", subject_type="user",
            subject_id="test-owner", attributed_to="user", scope_type="shared",
            content_mode="factual", epistemic_status="asserted",
            event_status="not_applicable", evidence=[(newer, "primary")])
        view = self.store.agent_view(AGENT_A)
        with self.assertRaises(NotFoundError):
            view.evidence(old)
        self.assertEqual([e.content for e in view.evidence(old, include_history=True)],
                         ["I lived in the dorm."])

    def test_it_never_writes(self):
        _source, memory = self.fx.source_and_memory(self.cmd(), self.cmd())
        before = len(self.store.list_operations(limit=1000))
        self.store.agent_view(AGENT_A).evidence(memory)
        self.assertEqual(len(self.store.list_operations(limit=1000)), before)


if __name__ == "__main__":
    unittest.main()

import unittest

from src.api.evidence_normalization import normalize_candidate_drugs_evidence


class TestEvidenceNormalization(unittest.TestCase):
    def test_sets_relation_defaults_when_missing(self):
        candidate_drugs = [
            {
                "drug": "X",
                "supporting_facts": [{"source": "A", "target": "B"}],
                "contraindications": [{"source": "A", "target": "C"}],
            }
        ]

        normalize_candidate_drugs_evidence(candidate_drugs)

        self.assertEqual(candidate_drugs[0]["supporting_facts"][0]["relation"], "TREATS")
        self.assertEqual(candidate_drugs[0]["contraindications"][0]["relation"], "CONTRAINDICATED_WITH")

    def test_does_not_override_existing_relation(self):
        candidate_drugs = [
            {
                "drug": "X",
                "supporting_facts": [{"source": "A", "target": "B", "relation": "CUSTOM"}],
                "contraindications": [{"source": "A", "target": "C", "relation": "CUSTOM2"}],
            }
        ]

        normalize_candidate_drugs_evidence(candidate_drugs)

        self.assertEqual(candidate_drugs[0]["supporting_facts"][0]["relation"], "CUSTOM")
        self.assertEqual(candidate_drugs[0]["contraindications"][0]["relation"], "CUSTOM2")

    def test_ignores_non_dict_items(self):
        candidate_drugs = [
            {
                "drug": "X",
                "supporting_facts": ["not-a-dict"],
                "contraindications": [None],
            }
        ]

        normalize_candidate_drugs_evidence(candidate_drugs)

        self.assertEqual(candidate_drugs[0]["supporting_facts"][0], "not-a-dict")
        self.assertIsNone(candidate_drugs[0]["contraindications"][0])


if __name__ == "__main__":
    unittest.main()

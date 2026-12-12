from capstone.eval.golden import compare
from capstone.llm import lexical_judge

ABSTRACT = "We propose a sparse attention method. It reduces memory by half on long documents."


def test_lexical_judge_flags_invented_claims():
    assert lexical_judge(ABSTRACT, "The method reduces memory by half.")["verdict"] == "faithful"
    bad = lexical_judge(ABSTRACT, "It wins every benchmark and cures cancer overnight.")
    assert bad["verdict"] == "unfaithful"


def test_compare_counts_agreement():
    golden = [
        {"id": "a", "narration": "Sparse attention reduces memory by half.", "label": "faithful"},
        {
            "id": "b",
            "narration": "It beats humans at chess tournaments globally.",
            "label": "unfaithful",
        },
        {"id": "c", "narration": "Unlabelled.", "label": ""},
    ]
    res = compare(golden, {"a": ABSTRACT, "b": ABSTRACT, "c": ABSTRACT}, lexical_judge)
    assert res["labelled"] == 2 and res["accuracy"] == 1.0

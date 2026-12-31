import pytest

from evals.agreement import Agreement, compare


def test_pairs_only_answers_graded_by_both():
    person = {"a": False, "b": False, "c": True, "d": True, "only_person": True}
    check = {"a": False, "b": True, "c": False, "d": True, "only_check": False}
    assert compare(person, check) == Agreement(caught=1, missed=1, accused=1, confirmed=1)


@pytest.mark.parametrize("agreement, kappa", [
    (Agreement(5, 0, 0, 5), 1.0),
    (Agreement(1, 1, 1, 1), 0.0),
    # 90% raw agreement from a check that never accuses anyone: worth nothing.
    (Agreement(caught=0, missed=1, accused=0, confirmed=9), 0.0),
])
def test_kappa_discounts_chance(agreement, kappa):
    assert agreement.kappa == pytest.approx(kappa)

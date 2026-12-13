from datetime import datetime, timedelta, timezone

import pytest

from services.srs_algorithm import calculate_sm2


def _utc_today_naive() -> datetime:
    return datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=None)


class TestCalculateSM2:
    def test_first_review_easy_grade_3(self):
        iterations, interval, ease_factor, status, next_date = calculate_sm2(
            grade=3, iterations=0, interval=1, ease_factor=2.5
        )
        assert iterations == 1
        assert interval == 1
        assert ease_factor == pytest.approx(2.6)
        assert status == "learning"
        assert next_date == _utc_today_naive() + timedelta(days=1)

    def test_first_review_hard_grade_2(self):
        iterations, interval, ease_factor, status, next_date = calculate_sm2(
            grade=2, iterations=0, interval=1, ease_factor=2.5
        )
        assert iterations == 1
        assert interval == 1
        # sm2_grade=3 -> delta = 0.1 - 2*(0.08 + 2*0.02) = -0.14
        assert ease_factor == pytest.approx(2.36)
        assert status == "learning"
        assert next_date == _utc_today_naive() + timedelta(days=1)

    def test_second_review_sets_interval_to_3(self):
        iterations, interval, ease_factor, status, next_date = calculate_sm2(
            grade=3, iterations=1, interval=1, ease_factor=2.5
        )
        assert iterations == 2
        assert interval == 3
        assert ease_factor == pytest.approx(2.6)
        assert status == "learning"
        assert next_date == _utc_today_naive() + timedelta(days=3)

    def test_subsequent_review_multiplies_interval_by_ease_factor(self):
        iterations, interval, ease_factor, status, next_date = calculate_sm2(
            grade=3, iterations=2, interval=3, ease_factor=2.5
        )
        assert iterations == 3
        assert interval == round(3 * 2.5)
        assert ease_factor == pytest.approx(2.6)
        assert status == "learning"
        assert next_date == _utc_today_naive() + timedelta(days=interval)

    def test_forgot_grade_1_resets_iterations_and_interval(self):
        iterations, interval, ease_factor, status, next_date = calculate_sm2(
            grade=1, iterations=5, interval=20, ease_factor=2.5
        )
        assert iterations == 0
        assert interval == 1
        # sm2_grade=1 -> delta = 0.1 - 4*(0.08 + 4*0.02) = -0.54
        assert ease_factor == pytest.approx(1.96)
        assert status == "learning"
        assert next_date == _utc_today_naive() + timedelta(days=1)

    def test_ease_factor_never_drops_below_minimum(self):
        _, _, ease_factor, _, _ = calculate_sm2(
            grade=1, iterations=2, interval=5, ease_factor=1.35
        )
        assert ease_factor == pytest.approx(1.3)

    def test_mastered_status_when_interval_exceeds_40(self):
        iterations, interval, ease_factor, status, _ = calculate_sm2(
            grade=3, iterations=4, interval=20, ease_factor=2.5
        )
        assert iterations == 5
        assert interval == 50
        assert ease_factor == pytest.approx(2.6)
        assert status == "mastered"

    def test_learning_status_when_interval_is_exactly_40(self):
        _, interval, _, status, _ = calculate_sm2(
            grade=3, iterations=4, interval=16, ease_factor=2.5
        )
        assert interval == 40
        assert status == "learning"

    def test_overdue_penalty_applied_and_capped(self):
        today = _utc_today_naive()

        # 5 days overdue -> penalty = 0.02 * 5 = 0.10
        _, _, ease_5_days, _, _ = calculate_sm2(
            grade=3,
            iterations=2,
            interval=5,
            ease_factor=2.5,
            next_review_date=today - timedelta(days=5),
        )
        assert ease_5_days == pytest.approx(2.6 - 0.10)

        # 30 days overdue -> penalty capped at 0.20
        _, _, ease_30_days, _, _ = calculate_sm2(
            grade=3,
            iterations=2,
            interval=5,
            ease_factor=2.5,
            next_review_date=today - timedelta(days=30),
        )
        assert ease_30_days == pytest.approx(2.6 - 0.20)

    def test_overdue_penalty_accepts_timezone_aware_date(self):
        scheduled_aware = datetime.now(timezone.utc) - timedelta(days=3)
        _, _, ease_factor, _, _ = calculate_sm2(
            grade=3,
            iterations=1,
            interval=1,
            ease_factor=2.5,
            next_review_date=scheduled_aware,
        )
        # Penalty should be around 0.06 (or 0.04/0.08 depending on local TZ boundary), strictly less than 2.6
        assert ease_factor < 2.6
        assert ease_factor >= 2.4

    def test_overdue_penalty_not_applied_for_grade_1(self):
        today = _utc_today_naive()
        _, _, ease_without_date, _, _ = calculate_sm2(
            grade=1, iterations=2, interval=5, ease_factor=2.5, next_review_date=None
        )
        _, _, ease_with_overdue, _, _ = calculate_sm2(
            grade=1,
            iterations=2,
            interval=5,
            ease_factor=2.5,
            next_review_date=today - timedelta(days=10),
        )
        assert ease_with_overdue == pytest.approx(ease_without_date)

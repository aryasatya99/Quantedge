"""
Unit Tests: DeleteMLWalkForwardRunUseCase
"""

import uuid
from datetime import datetime, timezone

import pytest

from app.application.use_cases.delete_ml_walk_forward_run import DeleteMLWalkForwardRunUseCase
from app.domain.entities.ml_walk_forward_run import MLWalkForwardRun
from app.domain.exceptions.domain_exceptions import (
    MLWalkForwardRunNotFoundError,
    UnauthorizedMLWalkForwardRunAccessError,
)
from app.domain.value_objects.analysis_availability import AnalysisAvailability
from tests.fakes.fake_ml_walk_forward_run_repository import FakeMLWalkForwardRunRepository

USER_A = uuid.uuid4()
USER_B = uuid.uuid4()


def _run(user_id: uuid.UUID, symbol="AAPL") -> MLWalkForwardRun:
    return MLWalkForwardRun(
        id=uuid.uuid4(),
        user_id=user_id,
        symbol=symbol,
        window_mode="rolling",
        training_window=130,
        prediction_horizon=1,
        retrain_every=15,
        status=AnalysisAvailability.AVAILABLE,
        reason=None,
        observations_used=170,
        num_predictions=40,
        num_evaluable_predictions=39,
        ml_accuracy=0.55,
        ml_precision=0.5,
        ml_recall=0.5,
        ml_f1_score=0.5,
        ml_roc_auc=0.5,
        total_return=0.1,
        annualized_return=0.2,
        annualized_volatility=0.15,
        sharpe_ratio=1.3,
        max_drawdown=0.05,
        num_trades=5,
        win_rate=0.6,
        equity_curve=[10_000.0, 10_500.0],
        created_at=datetime.now(timezone.utc),
    )


@pytest.fixture
def repository() -> FakeMLWalkForwardRunRepository:
    return FakeMLWalkForwardRunRepository()


class TestDeleteMLWalkForwardRunUseCase:
    async def test_owner_can_delete_their_own_run(self, repository):
        run = _run(USER_A)
        await repository.save(run)
        use_case = DeleteMLWalkForwardRunUseCase(repository)

        await use_case.execute(run.id, USER_A)

        assert await repository.find_by_id(run.id) is None

    async def test_nonexistent_run_raises_not_found(self, repository):
        use_case = DeleteMLWalkForwardRunUseCase(repository)

        with pytest.raises(MLWalkForwardRunNotFoundError):
            await use_case.execute(uuid.uuid4(), USER_A)

    async def test_non_owner_cannot_delete_another_users_run(self, repository):
        run = _run(USER_A)
        await repository.save(run)
        use_case = DeleteMLWalkForwardRunUseCase(repository)

        with pytest.raises(UnauthorizedMLWalkForwardRunAccessError):
            await use_case.execute(run.id, USER_B)

        # Run must survive the rejected attempt -- ownership check happens BEFORE deletion.
        assert await repository.find_by_id(run.id) is not None

    async def test_ownership_is_checked_before_repository_delete_is_called(self, repository):
        """Verifies the use case reads via find_by_id and only calls delete() after the ownership check passes."""
        run = _run(USER_A)
        await repository.save(run)

        delete_calls: list[uuid.UUID] = []
        original_delete = repository.delete

        async def _tracking_delete(run_id: uuid.UUID) -> None:
            delete_calls.append(run_id)
            await original_delete(run_id)

        repository.delete = _tracking_delete
        use_case = DeleteMLWalkForwardRunUseCase(repository)

        with pytest.raises(UnauthorizedMLWalkForwardRunAccessError):
            await use_case.execute(run.id, USER_B)
        assert delete_calls == []  # delete() must NOT be called when ownership check fails

        await use_case.execute(run.id, USER_A)
        assert delete_calls == [run.id]  # delete() IS called (exactly once) for the rightful owner

    async def test_deleting_one_users_run_does_not_affect_another_users_runs(self, repository):
        run_a = _run(USER_A)
        run_b = _run(USER_B)
        await repository.save(run_a)
        await repository.save(run_b)
        use_case = DeleteMLWalkForwardRunUseCase(repository)

        await use_case.execute(run_a.id, USER_A)

        assert await repository.find_by_id(run_a.id) is None
        assert await repository.find_by_id(run_b.id) is not None

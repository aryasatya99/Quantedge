"""
Unit Tests: GetMLWalkForwardRunUseCase / ListMLWalkForwardRunsUseCase
"""

import uuid
from datetime import datetime, timezone

import pytest

from app.application.use_cases.get_ml_walk_forward_run import (
    GetMLWalkForwardRunUseCase,
    ListMLWalkForwardRunsUseCase,
)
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


class TestGetMLWalkForwardRunUseCase:
    async def test_owner_can_retrieve_their_run(self, repository):
        run = _run(USER_A)
        await repository.save(run)
        use_case = GetMLWalkForwardRunUseCase(repository)

        result = await use_case.execute(run.id, USER_A)

        assert result.id == run.id
        assert result.symbol == "AAPL"

    async def test_nonexistent_run_raises_not_found(self, repository):
        use_case = GetMLWalkForwardRunUseCase(repository)

        with pytest.raises(MLWalkForwardRunNotFoundError):
            await use_case.execute(uuid.uuid4(), USER_A)

    async def test_non_owner_cannot_retrieve_another_users_run(self, repository):
        run = _run(USER_A)
        await repository.save(run)
        use_case = GetMLWalkForwardRunUseCase(repository)

        with pytest.raises(UnauthorizedMLWalkForwardRunAccessError):
            await use_case.execute(run.id, USER_B)


class TestListMLWalkForwardRunsUseCase:
    async def test_lists_only_the_caller_users_runs(self, repository):
        run_a1 = _run(USER_A, symbol="AAPL")
        run_a2 = _run(USER_A, symbol="MSFT")
        run_b = _run(USER_B, symbol="AAPL")
        for run in (run_a1, run_a2, run_b):
            await repository.save(run)

        use_case = ListMLWalkForwardRunsUseCase(repository)
        results = await use_case.execute(USER_A)

        assert {r.id for r in results} == {run_a1.id, run_a2.id}

    async def test_returns_empty_list_when_user_has_no_runs(self, repository):
        use_case = ListMLWalkForwardRunsUseCase(repository)
        results = await use_case.execute(USER_A)
        assert results == []

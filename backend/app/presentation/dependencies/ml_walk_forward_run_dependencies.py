"""
Dependency Injection: ML Walk-Forward Run (persisted, per-user) Use Cases
"""

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.application.use_cases.delete_ml_walk_forward_run import DeleteMLWalkForwardRunUseCase
from app.application.use_cases.get_ml_walk_forward_run import (
    GetMLWalkForwardRunUseCase,
    ListMLWalkForwardRunsUseCase,
)
from app.application.use_cases.run_ml_walk_forward_backtest import (
    RunMLWalkForwardBacktestUseCase,
)
from app.application.use_cases.save_ml_walk_forward_run import SaveMLWalkForwardRunUseCase
from app.infrastructure.database.session import get_db_session
from app.infrastructure.repositories.postgres_ml_walk_forward_run_repository import (
    PostgreSQLMLWalkForwardRunRepository,
)
from app.presentation.dependencies.ml_walk_forward_dependencies import (
    get_run_ml_walk_forward_backtest_use_case,
)


async def get_save_ml_walk_forward_run_use_case(
    session: AsyncSession = Depends(get_db_session),
    run_backtest_use_case: RunMLWalkForwardBacktestUseCase = Depends(
        get_run_ml_walk_forward_backtest_use_case
    ),
) -> SaveMLWalkForwardRunUseCase:
    return SaveMLWalkForwardRunUseCase(
        run_backtest_use_case, PostgreSQLMLWalkForwardRunRepository(session)
    )


async def get_get_ml_walk_forward_run_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> GetMLWalkForwardRunUseCase:
    return GetMLWalkForwardRunUseCase(PostgreSQLMLWalkForwardRunRepository(session))


async def get_list_ml_walk_forward_runs_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> ListMLWalkForwardRunsUseCase:
    return ListMLWalkForwardRunsUseCase(PostgreSQLMLWalkForwardRunRepository(session))


async def get_delete_ml_walk_forward_run_use_case(
    session: AsyncSession = Depends(get_db_session),
) -> DeleteMLWalkForwardRunUseCase:
    return DeleteMLWalkForwardRunUseCase(PostgreSQLMLWalkForwardRunRepository(session))

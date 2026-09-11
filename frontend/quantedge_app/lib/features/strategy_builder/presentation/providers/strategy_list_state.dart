import '../../domain/strategy_definition.dart';

sealed class StrategyListState {
  const StrategyListState();

  const factory StrategyListState.initial() = StrategyListInitial;
  const factory StrategyListState.loading() = StrategyListLoading;
  const factory StrategyListState.success(List<StrategyDefinition> strategies) =
      StrategyListSuccess;
  const factory StrategyListState.empty() = StrategyListEmpty;
  const factory StrategyListState.error(String message) = StrategyListError;
}

class StrategyListInitial extends StrategyListState {
  const StrategyListInitial();
}

class StrategyListLoading extends StrategyListState {
  const StrategyListLoading();
}

class StrategyListSuccess extends StrategyListState {
  final List<StrategyDefinition> strategies;
  const StrategyListSuccess(this.strategies);
}

class StrategyListEmpty extends StrategyListState {
  const StrategyListEmpty();
}

class StrategyListError extends StrategyListState {
  final String message;
  const StrategyListError(this.message);
}

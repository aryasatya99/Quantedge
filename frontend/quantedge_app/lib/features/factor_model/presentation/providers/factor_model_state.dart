import '../../domain/factor_model.dart';

sealed class FactorModelState {
  const FactorModelState();

  const factory FactorModelState.initial() = FactorModelInitial;
  const factory FactorModelState.loading() = FactorModelLoading;
  const factory FactorModelState.success(FactorModelResult result) =
      FactorModelSuccess;
  const factory FactorModelState.empty() = FactorModelEmpty;
  const factory FactorModelState.error(String message) = FactorModelError;
}

class FactorModelInitial extends FactorModelState {
  const FactorModelInitial();
}

class FactorModelLoading extends FactorModelState {
  const FactorModelLoading();
}

class FactorModelSuccess extends FactorModelState {
  final FactorModelResult result;
  const FactorModelSuccess(this.result);
}

class FactorModelEmpty extends FactorModelState {
  const FactorModelEmpty();
}

class FactorModelError extends FactorModelState {
  final String message;
  const FactorModelError(this.message);
}

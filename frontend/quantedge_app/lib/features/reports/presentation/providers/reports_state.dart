import '../../domain/portfolio_report.dart';

sealed class ReportsState {
  const ReportsState();

  const factory ReportsState.initial() = ReportsInitial;
  const factory ReportsState.loading() = ReportsLoading;
  const factory ReportsState.success(PortfolioReport report) = ReportsSuccess;
  const factory ReportsState.empty() = ReportsEmpty;
  const factory ReportsState.error(String message) = ReportsError;
}

class ReportsInitial extends ReportsState {
  const ReportsInitial();
}

class ReportsLoading extends ReportsState {
  const ReportsLoading();
}

class ReportsSuccess extends ReportsState {
  final PortfolioReport report;
  const ReportsSuccess(this.report);
}

class ReportsEmpty extends ReportsState {
  const ReportsEmpty();
}

class ReportsError extends ReportsState {
  final String message;
  const ReportsError(this.message);
}

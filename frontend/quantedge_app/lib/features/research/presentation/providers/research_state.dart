import '../../domain/research_result.dart';

sealed class ResearchState {
  const ResearchState();

  const factory ResearchState.initial() = ResearchInitial;
  const factory ResearchState.loading() = ResearchLoading;
  const factory ResearchState.success(ResearchAnalysisResult result) =
      ResearchSuccess;
  const factory ResearchState.error(String message) = ResearchError;
}

class ResearchInitial extends ResearchState {
  const ResearchInitial();
}

class ResearchLoading extends ResearchState {
  const ResearchLoading();
}

class ResearchSuccess extends ResearchState {
  final ResearchAnalysisResult result;
  const ResearchSuccess(this.result);
}

class ResearchError extends ResearchState {
  final String message;
  const ResearchError(this.message);
}

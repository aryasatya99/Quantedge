import '../../domain/news_article.dart';

sealed class NewsState {
  const NewsState();

  const factory NewsState.initial() = NewsInitial;
  const factory NewsState.loading() = NewsLoading;
  const factory NewsState.success(NewsPage page) = NewsSuccess;
  const factory NewsState.empty() = NewsEmpty;
  const factory NewsState.error(String message) = NewsError;
}

class NewsInitial extends NewsState {
  const NewsInitial();
}

class NewsLoading extends NewsState {
  const NewsLoading();
}

class NewsSuccess extends NewsState {
  final NewsPage page;
  const NewsSuccess(this.page);
}

class NewsEmpty extends NewsState {
  const NewsEmpty();
}

class NewsError extends NewsState {
  final String message;
  const NewsError(this.message);
}

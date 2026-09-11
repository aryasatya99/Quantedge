/// Domain Entity: NewsArticle
///
/// Merepresentasikan satu artikel berita pasar finansial, diambil dari
/// GET /news. `image_url`/`article_url` bertipe nullable karena tidak
/// semua artikel (terutama dari provider demo) punya gambar/link
/// eksternal -- UI wajib menyembunyikan elemen terkait, bukan
/// menampilkan placeholder kosong.
class NewsArticle {
  final String id;
  final String headline;
  final String summary;
  final String source;
  final DateTime publishedAt;
  final String category;
  final List<String> symbols;
  final String? imageUrl;
  final String? articleUrl;

  const NewsArticle({
    required this.id,
    required this.headline,
    required this.summary,
    required this.source,
    required this.publishedAt,
    required this.category,
    required this.symbols,
    required this.imageUrl,
    required this.articleUrl,
  });

  factory NewsArticle.fromJson(Map<String, dynamic> json) {
    return NewsArticle(
      id: json['id'] as String,
      headline: json['headline'] as String,
      summary: json['summary'] as String,
      source: json['source'] as String,
      publishedAt: DateTime.parse(json['published_at'] as String).toLocal(),
      category: json['category'] as String,
      symbols:
          (json['symbols'] as List<dynamic>).map((s) => s as String).toList(),
      imageUrl: json['image_url'] as String?,
      articleUrl: json['article_url'] as String?,
    );
  }
}

/// Halaman hasil GET /news beserta metadata pagination.
class NewsPage {
  final List<NewsArticle> articles;
  final int page;
  final int pageSize;
  final int total;
  final int totalPages;

  const NewsPage({
    required this.articles,
    required this.page,
    required this.pageSize,
    required this.total,
    required this.totalPages,
  });

  factory NewsPage.fromJson(Map<String, dynamic> json) {
    return NewsPage(
      articles: (json['articles'] as List<dynamic>)
          .map((a) => NewsArticle.fromJson(a as Map<String, dynamic>))
          .toList(),
      page: json['page'] as int,
      pageSize: json['page_size'] as int,
      total: json['total'] as int,
      totalPages: json['total_pages'] as int,
    );
  }
}

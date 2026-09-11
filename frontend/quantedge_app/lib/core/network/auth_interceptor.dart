import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/auth/data/secure_storage_service.dart';
import '../../features/auth/presentation/providers/auth_notifier.dart';
import '../constants/app_constants.dart';

/// Menyisipkan access token ke setiap request, dan secara otomatis mencoba
/// refresh token sekali saat menerima 401 sebelum mengulangi request asli.
/// Request refresh dijalankan lewat Dio polos (tanpa interceptor ini) supaya
/// tidak memicu ulang dirinya sendiri.
class AuthInterceptor extends Interceptor {
  final SecureStorageService _storageService;
  final Dio _refreshDio;
  final Ref _ref;

  Future<String?>? _pendingRefresh;

  AuthInterceptor(this._storageService, this._refreshDio, this._ref);

  @override
  Future<void> onRequest(
    RequestOptions options,
    RequestInterceptorHandler handler,
  ) async {
    final token = await _storageService.getAccessToken();
    if (token != null) {
      options.headers['Authorization'] = 'Bearer $token';
    }
    handler.next(options);
  }

  @override
  Future<void> onError(
      DioException err, ErrorInterceptorHandler handler) async {
    final isUnauthorized = err.response?.statusCode == 401;
    final isRefreshCall = err.requestOptions.path.contains('/auth/refresh');
    final alreadyRetried = err.requestOptions.extra['retried'] == true;

    if (!isUnauthorized || isRefreshCall || alreadyRetried) {
      handler.next(err);
      return;
    }

    final newAccessToken = await _refreshAccessToken();
    if (newAccessToken == null) {
      await _storageService.clearTokens();
      _ref.read(authNotifierProvider.notifier).forceLogout();
      handler.next(err);
      return;
    }

    final retryOptions = err.requestOptions;
    retryOptions.headers['Authorization'] = 'Bearer $newAccessToken';
    retryOptions.extra['retried'] = true;

    try {
      final response = await _refreshDio.fetch(retryOptions);
      handler.resolve(response);
    } on DioException catch (e) {
      handler.next(e);
    }
  }

  /// Menggabungkan refresh yang bersamaan menjadi satu request saja, supaya
  /// beberapa request yang gagal 401 secara serentak tidak memicu banyak
  /// panggilan refresh sekaligus.
  Future<String?> _refreshAccessToken() {
    return _pendingRefresh ??= _performRefresh().whenComplete(() {
      _pendingRefresh = null;
    });
  }

  Future<String?> _performRefresh() async {
    final refreshToken = await _storageService.getRefreshToken();
    if (refreshToken == null) return null;

    try {
      final response = await _refreshDio.post(
        '${AppConstants.baseUrl}/auth/refresh',
        data: {'refresh_token': refreshToken},
      );
      final data = response.data as Map<String, dynamic>;
      final newAccessToken = data['access_token'] as String;
      final newRefreshToken = data['refresh_token'] as String;
      await _storageService.saveTokens(
        accessToken: newAccessToken,
        refreshToken: newRefreshToken,
      );
      return newAccessToken;
    } on DioException {
      return null;
    }
  }
}

import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/auth_exception.dart';
import '../domain/auth_tokens.dart';
import '../domain/auth_user.dart';

class AuthRepository {
  final Dio _dio;

  AuthRepository({Dio? dio}) : _dio = dio ?? Dio();

  Future<(AuthUser, AuthTokens)> register({
    required String email,
    required String password,
    required String fullName,
  }) async {
    try {
      final response = await _dio.post(
        '${AppConstants.baseUrl}/auth/register',
        data: {'email': email, 'password': password, 'full_name': fullName},
      );
      return (
        AuthUser.fromJson(response.data as Map<String, dynamic>),
        AuthTokens.fromJson(response.data as Map<String, dynamic>),
      );
    } on DioException catch (e) {
      throw _mapDioException(e);
    }
  }

  Future<(AuthUser, AuthTokens)> login({
    required String email,
    required String password,
  }) async {
    try {
      final response = await _dio.post(
        '${AppConstants.baseUrl}/auth/login',
        data: {'email': email, 'password': password},
      );
      return (
        AuthUser.fromJson(response.data as Map<String, dynamic>),
        AuthTokens.fromJson(response.data as Map<String, dynamic>),
      );
    } on DioException catch (e) {
      throw _mapDioException(e);
    }
  }

  Future<AuthTokens> refreshToken(String refreshToken) async {
    try {
      final response = await _dio.post(
        '${AppConstants.baseUrl}/auth/refresh',
        data: {'refresh_token': refreshToken},
      );
      return AuthTokens.fromJson(response.data as Map<String, dynamic>);
    } on DioException catch (e) {
      throw _mapDioException(e);
    }
  }

  Future<void> logout(String refreshToken) async {
    try {
      await _dio.post(
        '${AppConstants.baseUrl}/auth/logout',
        data: {'refresh_token': refreshToken},
      );
    } on DioException catch (e) {
      throw _mapDioException(e);
    }
  }

  Future<void> changePassword({
    required String currentPassword,
    required String newPassword,
  }) async {
    try {
      await _dio.post(
        '${AppConstants.baseUrl}/auth/change-password',
        data: {
          'current_password': currentPassword,
          'new_password': newPassword
        },
      );
    } on DioException catch (e) {
      throw _mapDioException(e);
    }
  }

  /// Meminta reset password untuk [email].
  ///
  /// Backend SELALU merespons dengan pesan generik yang sama baik email
  /// terdaftar maupun tidak (mencegah user enumeration), dan TIDAK PERNAH
  /// mengembalikan reset token lewat response ini -- token dikirim lewat
  /// email user. Method ini karena itu tidak mengembalikan apa pun selain
  /// menandakan permintaan berhasil dikirim (tidak melempar exception).
  Future<void> requestPasswordReset(String email) async {
    try {
      await _dio.post(
        '${AppConstants.baseUrl}/auth/forgot-password',
        data: {'email': email},
      );
    } on DioException catch (e) {
      throw _mapDioException(e);
    }
  }

  Future<void> resetPassword({
    required String resetToken,
    required String newPassword,
  }) async {
    try {
      await _dio.post(
        '${AppConstants.baseUrl}/auth/reset-password',
        data: {'reset_token': resetToken, 'new_password': newPassword},
      );
    } on DioException catch (e) {
      throw _mapDioException(e);
    }
  }

  AuthException _mapDioException(DioException e) {
    final statusCode = e.response?.statusCode;
    final data = e.response?.data;

    String message = 'Terjadi kesalahan. Silakan coba lagi.';
    if (data is Map && data.containsKey('detail')) {
      message = data['detail'].toString();
    } else if (statusCode == null) {
      message = 'Tidak dapat terhubung ke server. Periksa koneksi Anda.';
    }

    return AuthException(message, statusCode: statusCode);
  }
}

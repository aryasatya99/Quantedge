import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/auth_repository.dart';
import '../../data/secure_storage_service.dart';
import '../../domain/auth_exception.dart';
import 'auth_state.dart';

class AuthNotifier extends StateNotifier<AuthState> {
  final AuthRepository _repository;
  final SecureStorageService _storageService;

  AuthNotifier(this._repository, this._storageService)
      : super(const AuthState.initial()) {
    _checkInitialAuthStatus();
  }

  Future<void> _checkInitialAuthStatus() async {
    final hasTokens = await _storageService.hasTokens();
    if (!hasTokens) {
      state = const AuthState.unauthenticated();
      return;
    }
    final user = await _storageService.getUser();
    if (user == null) {
      await _storageService.clearTokens();
      state = const AuthState.unauthenticated();
      return;
    }
    state = AuthState.authenticated(user);
  }

  Future<void> register({
    required String email,
    required String password,
    required String fullName,
  }) async {
    state = const AuthState.loading();
    try {
      final (user, tokens) = await _repository.register(
        email: email,
        password: password,
        fullName: fullName,
      );
      await _storageService.saveTokens(
        accessToken: tokens.accessToken,
        refreshToken: tokens.refreshToken,
      );
      await _storageService.saveUser(user);
      state = AuthState.authenticated(user);
    } on AuthException catch (e) {
      state = AuthState.error(e.message);
    }
  }

  Future<void> login({required String email, required String password}) async {
    state = const AuthState.loading();
    try {
      final (user, tokens) =
          await _repository.login(email: email, password: password);
      await _storageService.saveTokens(
        accessToken: tokens.accessToken,
        refreshToken: tokens.refreshToken,
      );
      await _storageService.saveUser(user);
      state = AuthState.authenticated(user);
    } on AuthException catch (e) {
      state = AuthState.error(e.message);
    }
  }

  Future<void> logout() async {
    final refreshToken = await _storageService.getRefreshToken();
    if (refreshToken != null) {
      try {
        await _repository.logout(refreshToken);
      } on AuthException {
        // Logout tetap dilanjutkan secara lokal meskipun API call gagal.
      }
    }
    await _storageService.clearTokens();
    state = const AuthState.unauthenticated();
  }

  /// Dipanggil ketika refresh token gagal (mis. sudah kedaluwarsa/dicabut)
  /// akibat request lain menerima 401. Token sudah dibersihkan oleh
  /// pemanggil; di sini hanya menyinkronkan state agar router mengarahkan
  /// user kembali ke halaman login.
  void forceLogout() {
    if (state is AuthAuthenticated) {
      state = const AuthState.unauthenticated();
    }
  }
}

final authRepositoryProvider = Provider<AuthRepository>(
  (ref) => AuthRepository(dio: ref.watch(dioProvider)),
);

final secureStorageServiceProvider = Provider<SecureStorageService>(
  (ref) => SecureStorageService(),
);

final authNotifierProvider =
    StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  return AuthNotifier(
    ref.watch(authRepositoryProvider),
    ref.watch(secureStorageServiceProvider),
  );
});

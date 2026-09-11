// P0-3: Regression test untuk ForgotPasswordPage setelah backend
// (P0-1) berhenti mengembalikan reset_token lewat response API.
//
// Memverifikasi:
// - submit sukses TIDAK menyebabkan runtime error meski tidak ada
//   reset_token di response (AuthRepository.requestPasswordReset sekarang
//   Future<void>, tidak lagi membaca field itu sama sekali).
// - halaman TIDAK auto-navigate ke /reset-password setelah sukses.
// - pesan sukses generik ditampilkan, identik untuk email mana pun --
//   UI tidak membedakan/menampilkan status registered vs unknown, dan
//   tidak pernah menampilkan token di layar.
// - alur error (mis. gagal koneksi) tetap menampilkan pesan error seperti
//   sebelumnya, tidak rusak oleh perubahan ini.

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:go_router/go_router.dart';
import 'package:quantedge_app/features/auth/data/auth_repository.dart';
import 'package:quantedge_app/features/auth/domain/auth_exception.dart';
import 'package:quantedge_app/features/auth/presentation/pages/forgot_password_page.dart';
import 'package:quantedge_app/features/auth/presentation/providers/auth_notifier.dart';

const _genericSuccessMessage =
    'Jika email terdaftar, instruksi reset password telah dikirim ke email tersebut.';

class _FakeAuthRepository extends AuthRepository {
  _FakeAuthRepository({this.shouldThrow = false});

  final bool shouldThrow;
  String? lastRequestedEmail;
  int callCount = 0;

  @override
  Future<void> requestPasswordReset(String email) async {
    callCount++;
    lastRequestedEmail = email;
    if (shouldThrow) {
      throw const AuthException(
          'Tidak dapat terhubung ke server. Periksa koneksi Anda.');
    }
  }
}

Future<void> _pumpForgotPasswordPage(
  WidgetTester tester, {
  required AuthRepository repository,
}) async {
  final router = GoRouter(
    initialLocation: '/forgot-password',
    routes: [
      GoRoute(
        path: '/login',
        builder: (context, state) => const Scaffold(body: Text('Login Page')),
      ),
      GoRoute(
        path: '/forgot-password',
        builder: (context, state) => const ForgotPasswordPage(),
      ),
      GoRoute(
        path: '/reset-password',
        builder: (context, state) =>
            const Scaffold(body: Text('Reset Password Page')),
      ),
    ],
  );

  await tester.pumpWidget(
    ProviderScope(
      overrides: [authRepositoryProvider.overrideWithValue(repository)],
      child: MaterialApp.router(routerConfig: router),
    ),
  );
}

Future<void> _submitEmail(WidgetTester tester, String email) async {
  await tester.enterText(find.byType(TextFormField), email);
  await tester.tap(find.text('Kirim Permintaan Reset'));
  await tester.pumpAndSettle();
}

void main() {
  group('ForgotPasswordPage', () {
    testWidgets('sukses tanpa reset_token tidak menyebabkan runtime error',
        (tester) async {
      final repository = _FakeAuthRepository();

      await _pumpForgotPasswordPage(tester, repository: repository);
      await _submitEmail(tester, 'registered@example.com');

      expect(tester.takeException(), isNull);
      expect(repository.callCount, 1);
    });

    testWidgets('tidak auto-navigate ke /reset-password setelah sukses',
        (tester) async {
      final repository = _FakeAuthRepository();

      await _pumpForgotPasswordPage(tester, repository: repository);
      await _submitEmail(tester, 'registered@example.com');

      expect(find.text('Reset Password Page'), findsNothing);
    });

    testWidgets('menampilkan pesan sukses generik setelah submit berhasil',
        (tester) async {
      final repository = _FakeAuthRepository();

      await _pumpForgotPasswordPage(tester, repository: repository);
      await _submitEmail(tester, 'registered@example.com');

      expect(find.text(_genericSuccessMessage), findsOneWidget);
    });

    testWidgets(
        'pesan sukses identik untuk email terdaftar maupun tidak (anti user-enumeration)',
        (tester) async {
      // AuthRepository yang sebenarnya tidak pernah tahu/membedakan status
      // registered vs unknown -- backend sudah menyamakan responsnya.
      // Test ini memastikan UI juga tidak menambahkan logika pembeda apa pun.
      final repository = _FakeAuthRepository();

      await _pumpForgotPasswordPage(tester, repository: repository);
      await _submitEmail(tester, 'unknown@example.com');

      expect(find.text(_genericSuccessMessage), findsOneWidget);
      expect(find.text('Reset Password Page'), findsNothing);
    });

    testWidgets('tidak pernah menampilkan token apa pun di UI', (tester) async {
      final repository = _FakeAuthRepository();

      await _pumpForgotPasswordPage(tester, repository: repository);
      await _submitEmail(tester, 'registered@example.com');

      expect(find.textContaining('token', findRichText: true), findsNothing);
    });

    testWidgets(
        'menampilkan pesan error saat request gagal, form tetap terlihat',
        (tester) async {
      final repository = _FakeAuthRepository(shouldThrow: true);

      await _pumpForgotPasswordPage(tester, repository: repository);
      await _submitEmail(tester, 'registered@example.com');

      expect(
        find.textContaining('Gagal memproses permintaan'),
        findsOneWidget,
      );
      expect(find.text(_genericSuccessMessage), findsNothing);
      expect(find.byType(TextFormField), findsOneWidget);
    });

    testWidgets('validasi email kosong mencegah submit memanggil repository',
        (tester) async {
      final repository = _FakeAuthRepository();

      await _pumpForgotPasswordPage(tester, repository: repository);
      await tester.tap(find.text('Kirim Permintaan Reset'));
      await tester.pumpAndSettle();

      expect(repository.callCount, 0);
      expect(find.text('Email wajib diisi'), findsOneWidget);
    });

    testWidgets('tombol "Kembali ke Login" tetap berfungsi', (tester) async {
      final repository = _FakeAuthRepository();

      await _pumpForgotPasswordPage(tester, repository: repository);
      await tester.tap(find.text('Kembali ke Login'));
      await tester.pumpAndSettle();

      expect(find.text('Login Page'), findsOneWidget);
    });
  });
}

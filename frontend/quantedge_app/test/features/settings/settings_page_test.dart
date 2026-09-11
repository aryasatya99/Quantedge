// Widget tests: SettingsPage
//
// Memverifikasi profile info dari real AuthUser, change-password form
// (validasi, sukses, error) tanpa mengubah business logic, dan logout
// action -- menggunakan fake providers (tanpa jaringan sungguhan).

import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/auth/data/auth_repository.dart';
import 'package:quantedge_app/features/auth/data/secure_storage_service.dart';
import 'package:quantedge_app/features/auth/domain/auth_user.dart';
import 'package:quantedge_app/features/auth/presentation/providers/auth_notifier.dart';
import 'package:quantedge_app/features/auth/presentation/providers/auth_state.dart';
import 'package:quantedge_app/features/settings/presentation/pages/settings_page.dart';
import 'package:quantedge_app/features/settings/presentation/providers/change_password_provider.dart';

const _user = AuthUser(
    id: 'user-1', email: 'trader@quantedge.app', fullName: 'Ada Trader');

class _FakeSecureStorageService extends SecureStorageService {
  @override
  Future<bool> hasTokens() async => true;

  @override
  Future<AuthUser?> getUser() async => _user;
}

class _FakeAuthNotifier extends AuthNotifier {
  _FakeAuthNotifier()
      : super(AuthRepository(dio: Dio()), _FakeSecureStorageService());

  int logoutCallCount = 0;

  @override
  Future<void> logout() async {
    logoutCallCount++;
    state = const AuthState.unauthenticated();
  }
}

Future<void> _pumpPage(
  WidgetTester tester, {
  required Future<void> Function(String current, String next) changePassword,
}) async {
  final notifier = _FakeAuthNotifier();

  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        authNotifierProvider.overrideWith((ref) => notifier),
        changePasswordActionProvider.overrideWithValue(changePassword),
      ],
      child: const MaterialApp(home: Scaffold(body: SettingsPage())),
    ),
  );
  await tester.pump();
}

void main() {
  group('SettingsPage', () {
    testWidgets('shows the real authenticated user profile', (tester) async {
      await _pumpPage(tester, changePassword: (_, __) async {});

      expect(find.text('Ada Trader'), findsOneWidget);
      expect(find.text('trader@quantedge.app'), findsOneWidget);
    });

    testWidgets('does not render organization/role/timezone/2FA sections',
        (tester) async {
      await _pumpPage(tester, changePassword: (_, __) async {});

      expect(find.textContaining('Organization'), findsNothing);
      expect(find.textContaining('Role'), findsNothing);
      expect(find.textContaining('Timezone'), findsNothing);
      expect(find.textContaining('Two-Factor'), findsNothing);
      expect(find.textContaining('2FA'), findsNothing);
      expect(find.textContaining('Active Sessions'), findsNothing);
    });

    testWidgets('change password validates empty fields', (tester) async {
      await _pumpPage(tester, changePassword: (_, __) async {});

      await tester.tap(find.widgetWithText(FilledButton, 'Change Password'));
      await tester.pump();

      expect(find.text('Wajib diisi'), findsWidgets);
    });

    testWidgets('change password validates minimum length', (tester) async {
      await _pumpPage(tester, changePassword: (_, __) async {});

      await tester.enterText(
          find.byKey(const Key('currentPasswordField')), 'oldpass1');
      await tester.enterText(
          find.byKey(const Key('newPasswordField')), 'short');
      await tester.tap(find.widgetWithText(FilledButton, 'Change Password'));
      await tester.pump();

      expect(find.text('Minimal 8 karakter'), findsOneWidget);
    });

    testWidgets(
        'successful password change shows success message and clears fields', (
      tester,
    ) async {
      String? capturedCurrent;
      String? capturedNext;

      await _pumpPage(
        tester,
        changePassword: (current, next) async {
          capturedCurrent = current;
          capturedNext = next;
        },
      );

      await tester.enterText(
          find.byKey(const Key('currentPasswordField')), 'oldpassword');
      await tester.enterText(
          find.byKey(const Key('newPasswordField')), 'newpassword123');
      await tester.tap(find.widgetWithText(FilledButton, 'Change Password'));
      await tester.pump();
      await tester.pump();

      expect(capturedCurrent, 'oldpassword');
      expect(capturedNext, 'newpassword123');
      expect(find.text('Password berhasil diubah'), findsOneWidget);
    });

    testWidgets('failed password change shows an error message',
        (tester) async {
      await _pumpPage(
        tester,
        changePassword: (_, __) async {
          throw Exception('invalid current password');
        },
      );

      await tester.enterText(
          find.byKey(const Key('currentPasswordField')), 'wrongpassword');
      await tester.enterText(
          find.byKey(const Key('newPasswordField')), 'newpassword123');
      await tester.tap(find.widgetWithText(FilledButton, 'Change Password'));
      await tester.pump();
      await tester.pump();

      expect(find.textContaining('Gagal mengubah password'), findsOneWidget);
    });

    testWidgets('logout tile calls AuthNotifier.logout', (tester) async {
      final notifier = _FakeAuthNotifier();

      await tester.pumpWidget(
        ProviderScope(
          overrides: [
            authNotifierProvider.overrideWith((ref) => notifier),
            changePasswordActionProvider.overrideWithValue((_, __) async {}),
          ],
          child: const MaterialApp(home: Scaffold(body: SettingsPage())),
        ),
      );
      await tester.pump();

      await tester.tap(find.text('Logout'));
      await tester.pump();

      expect(notifier.logoutCallCount, 1);
    });

    testWidgets('shows app version from AppConstants, not a fabricated one',
        (tester) async {
      await _pumpPage(tester, changePassword: (_, __) async {});

      expect(find.textContaining('QuantEdge v'), findsOneWidget);
    });
  });
}

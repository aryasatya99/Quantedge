import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../auth/presentation/providers/auth_notifier.dart';

final changePasswordActionProvider =
    Provider<Future<void> Function(String currentPassword, String newPassword)>(
        (ref) {
  return (String currentPassword, String newPassword) async {
    final repository = ref.read(authRepositoryProvider);

    await repository.changePassword(
      currentPassword: currentPassword,
      newPassword: newPassword,
    );
  };
});

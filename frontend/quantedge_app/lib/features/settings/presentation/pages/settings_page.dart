import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/constants/app_constants.dart';
import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/metric_row.dart';
import '../../../../core/widgets/section_card.dart';
import '../../../auth/presentation/providers/auth_notifier.dart';
import '../../../auth/presentation/providers/auth_state.dart';
import '../providers/change_password_provider.dart';

/// Settings -- restyled to match the established dark "fintech" design
/// system (SWFTLT visual reference). Only real, backend-supported
/// functionality is shown: authenticated user profile (id/email/full
/// name from `AuthUser`), password change (`changePasswordActionProvider`,
/// UNCHANGED), and logout. SWFTLT's organization, role, timezone,
/// avatar, 2FA status, active sessions, currency/decimal preferences,
/// and theme preference sections are deliberately OMITTED -- QuantEdge's
/// backend has no such fields/endpoints, and building fake toggles for
/// them would look saved when nothing is persisted.
class SettingsPage extends ConsumerWidget {
  const SettingsPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final authState = ref.watch(authNotifierProvider);
    final user = authState is AuthAuthenticated ? authState.user : null;

    return ColoredBox(
      color: AppColors.background,
      child: ListView(
        padding: const EdgeInsets.all(AppSpacing.lg),
        children: [
          ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 520),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                SectionCard(
                  title: 'Profile',
                  child: Column(
                    children: [
                      MetricRow(
                          label: 'Full Name', value: user?.fullName ?? 'N/A'),
                      const Divider(color: AppColors.border, height: 20),
                      MetricRow(label: 'Email', value: user?.email ?? 'N/A'),
                    ],
                  ),
                ),
                const SizedBox(height: AppSpacing.lg),
                const _ChangePasswordCard(),
                const SizedBox(height: AppSpacing.lg),
                SectionCard(
                  title: 'Account',
                  child: InkWell(
                    onTap: () =>
                        ref.read(authNotifierProvider.notifier).logout(),
                    borderRadius: BorderRadius.circular(6),
                    child: const Padding(
                      padding: EdgeInsets.symmetric(vertical: AppSpacing.xs),
                      child: Row(
                        children: [
                          Icon(Icons.logout,
                              color: AppColors.negative, size: 18),
                          SizedBox(width: AppSpacing.sm),
                          Text(
                            'Logout',
                            style: TextStyle(
                              color: AppColors.negative,
                              fontWeight: FontWeight.w600,
                              fontSize: 13,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
                const SizedBox(height: AppSpacing.lg),
                const SectionCard(
                  title: 'About',
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '${AppConstants.appName} v${AppConstants.appVersion}',
                        style: AppTypography.metricValue,
                      ),
                      SizedBox(height: AppSpacing.xs),
                      Text(
                        'Professional Quantitative Trading Platform',
                        style: AppTypography.metricSubLabel,
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _ChangePasswordCard extends ConsumerStatefulWidget {
  const _ChangePasswordCard();

  @override
  ConsumerState<_ChangePasswordCard> createState() =>
      _ChangePasswordCardState();
}

class _ChangePasswordCardState extends ConsumerState<_ChangePasswordCard> {
  final _formKey = GlobalKey<FormState>();
  final _currentPasswordController = TextEditingController();
  final _newPasswordController = TextEditingController();
  bool _isLoading = false;
  String? _error;
  String? _successMessage;

  @override
  void dispose() {
    _currentPasswordController.dispose();
    _newPasswordController.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _isLoading = true;
      _error = null;
      _successMessage = null;
    });

    try {
      final changePassword = ref.read(changePasswordActionProvider);
      await changePassword(
          _currentPasswordController.text, _newPasswordController.text);
      setState(() => _successMessage = 'Password berhasil diubah');
      _currentPasswordController.clear();
      _newPasswordController.clear();
    } catch (e) {
      setState(() => _error = 'Gagal mengubah password: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  InputDecoration _fieldDecoration(String label) {
    return InputDecoration(
      labelText: label,
      labelStyle: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
      isDense: true,
      filled: true,
      fillColor: AppColors.surfaceElevated,
      border: OutlineInputBorder(
        borderRadius: BorderRadius.circular(8),
        borderSide: const BorderSide(color: AppColors.border),
      ),
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(8),
        borderSide: const BorderSide(color: AppColors.border),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(8),
        borderSide: const BorderSide(color: AppColors.accentBlue),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      title: 'Change Password',
      child: Form(
        key: _formKey,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            TextFormField(
              key: const Key('currentPasswordField'),
              controller: _currentPasswordController,
              obscureText: true,
              style:
                  const TextStyle(color: AppColors.textPrimary, fontSize: 13),
              decoration: _fieldDecoration('Current Password'),
              validator: (value) =>
                  (value == null || value.isEmpty) ? 'Wajib diisi' : null,
            ),
            const SizedBox(height: AppSpacing.md),
            TextFormField(
              key: const Key('newPasswordField'),
              controller: _newPasswordController,
              obscureText: true,
              style:
                  const TextStyle(color: AppColors.textPrimary, fontSize: 13),
              decoration: _fieldDecoration('New Password'),
              validator: (value) {
                if (value == null || value.isEmpty) return 'Wajib diisi';
                if (value.length < 8) return 'Minimal 8 karakter';
                return null;
              },
            ),
            const SizedBox(height: AppSpacing.md),
            if (_error != null)
              Text(_error!,
                  style:
                      const TextStyle(color: AppColors.negative, fontSize: 12)),
            if (_successMessage != null)
              Text(_successMessage!,
                  style:
                      const TextStyle(color: AppColors.positive, fontSize: 12)),
            const SizedBox(height: AppSpacing.sm),
            FilledButton(
              onPressed: _isLoading ? null : _submit,
              child: _isLoading
                  ? const SizedBox(
                      height: 18,
                      width: 18,
                      child: CircularProgressIndicator(
                          strokeWidth: 2, color: AppColors.textPrimary),
                    )
                  : const Text('Change Password'),
            ),
          ],
        ),
      ),
    );
  }
}

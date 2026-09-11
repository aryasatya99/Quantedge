import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/auth/presentation/providers/auth_notifier.dart';
import '../../features/auth/presentation/providers/auth_state.dart';
import '../theme/app_colors.dart';
import '../theme/app_spacing.dart';
import '../theme/app_typography.dart';

/// Topbar dark (judul halaman, search bar, Demo/Live visual control,
/// badge, notifikasi, avatar) -- lihat AppShell.
///
/// PENTING (per keputusan arsitektur eksplisit): toggle Demo/Live di
/// sini MURNI VISUAL, state LOKAL widget ini sendiri (`_isDemo`
/// setState) -- TIDAK ADA provider/state global baru, TIDAK
/// mempengaruhi fitur lain sama sekali. Setiap fitur (Backtesting,
/// Portfolio Theory, ML) TETAP punya toggle Demo/Real lokalnya
/// sendiri-sendiri seperti sebelumnya, tidak disentuh/tidak
/// terhubung ke toggle ini. Search bar juga murni placeholder visual
/// (belum ada endpoint search di backend) -- TIDAK melakukan query
/// apa pun, disabled secara fungsional supaya tidak menyesatkan user
/// mengira ada pencarian yang benar-benar berjalan.
class AppTopBar extends ConsumerStatefulWidget {
  final String title;

  const AppTopBar({super.key, required this.title});

  @override
  ConsumerState<AppTopBar> createState() => _AppTopBarState();
}

class _AppTopBarState extends ConsumerState<AppTopBar> {
  bool _isDemo = true;

  @override
  Widget build(BuildContext context) {
    final authState = ref.watch(authNotifierProvider);
    final user = authState is AuthAuthenticated ? authState.user : null;

    return Column(
      children: [
        Container(
          height: 64,
          padding: const EdgeInsets.symmetric(horizontal: AppSpacing.lg),
          decoration: const BoxDecoration(
            color: AppColors.background,
            border: Border(bottom: BorderSide(color: AppColors.border)),
          ),
          child: Row(
            children: [
              Text(
                widget.title,
                style: const TextStyle(
                  fontSize: 18,
                  fontWeight: FontWeight.w600,
                  color: AppColors.textPrimary,
                ),
              ),
              const SizedBox(width: AppSpacing.xl),
              Expanded(child: _SearchField()),
              const SizedBox(width: AppSpacing.lg),
              _DemoLiveToggle(
                isDemo: _isDemo,
                onChanged: (value) => setState(() => _isDemo = value),
              ),
              if (_isDemo) ...[
                const SizedBox(width: AppSpacing.sm),
                const _SimulatedDataBadge(),
              ],
              const SizedBox(width: AppSpacing.lg),
              _NotificationBell(),
              const SizedBox(width: AppSpacing.md),
              _AvatarMenu(userName: user?.fullName, email: user?.email),
            ],
          ),
        ),
        if (_isDemo) const _DemoModeBanner(),
      ],
    );
  }
}

class _SearchField extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return ConstrainedBox(
      constraints: const BoxConstraints(maxWidth: 420),
      child: TextField(
        enabled: false,
        style: const TextStyle(color: AppColors.textSecondary, fontSize: 13),
        decoration: InputDecoration(
          isDense: true,
          prefixIcon:
              const Icon(Icons.search, size: 18, color: AppColors.textMuted),
          hintText: 'Search symbols, strategies... (coming soon)',
          hintStyle: const TextStyle(color: AppColors.textMuted, fontSize: 13),
          filled: true,
          fillColor: AppColors.surface,
          contentPadding: const EdgeInsets.symmetric(vertical: 10),
          border: OutlineInputBorder(
            borderRadius: BorderRadius.circular(8),
            borderSide: const BorderSide(color: AppColors.border),
          ),
          enabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(8),
            borderSide: const BorderSide(color: AppColors.border),
          ),
          disabledBorder: OutlineInputBorder(
            borderRadius: BorderRadius.circular(8),
            borderSide: const BorderSide(color: AppColors.border),
          ),
        ),
      ),
    );
  }
}

class _DemoLiveToggle extends StatelessWidget {
  final bool isDemo;
  final ValueChanged<bool> onChanged;

  const _DemoLiveToggle({required this.isDemo, required this.onChanged});

  @override
  Widget build(BuildContext context) {
    return Container(
      key: const Key('topBarDemoLiveToggle'),
      padding: const EdgeInsets.all(2),
      decoration: BoxDecoration(
        color: AppColors.surface,
        border: Border.all(color: AppColors.border),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          _ToggleSegment(
              label: 'Demo', isActive: isDemo, onTap: () => onChanged(true)),
          _ToggleSegment(
              label: 'Live', isActive: !isDemo, onTap: () => onChanged(false)),
        ],
      ),
    );
  }
}

class _ToggleSegment extends StatelessWidget {
  final String label;
  final bool isActive;
  final VoidCallback onTap;

  const _ToggleSegment(
      {required this.label, required this.isActive, required this.onTap});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      borderRadius: BorderRadius.circular(18),
      onTap: onTap,
      child: Container(
        padding:
            const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: 6),
        decoration: BoxDecoration(
          color: isActive
              ? AppColors.accentPurple.withValues(alpha: 0.18)
              : Colors.transparent,
          borderRadius: BorderRadius.circular(18),
        ),
        child: Row(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(
              isActive ? Icons.circle : Icons.circle_outlined,
              size: 8,
              color: isActive ? AppColors.accentPurple : AppColors.textMuted,
            ),
            const SizedBox(width: 6),
            Text(
              label,
              style: TextStyle(
                fontSize: 12,
                fontWeight: FontWeight.w600,
                color: isActive ? AppColors.textPrimary : AppColors.textMuted,
              ),
            ),
          ],
        ),
      ),
    );
  }
}

class _SimulatedDataBadge extends StatelessWidget {
  const _SimulatedDataBadge();

  @override
  Widget build(BuildContext context) {
    return Container(
      padding:
          const EdgeInsets.symmetric(horizontal: AppSpacing.sm, vertical: 4),
      decoration: BoxDecoration(
        color: AppColors.accentPurple.withValues(alpha: 0.15),
        border:
            Border.all(color: AppColors.accentPurple.withValues(alpha: 0.4)),
        borderRadius: BorderRadius.circular(4),
      ),
      child: const Text(
        'SIMULATED DATA',
        style: TextStyle(
          fontSize: 10,
          fontWeight: FontWeight.w700,
          letterSpacing: 0.6,
          color: AppColors.accentPurple,
        ),
      ),
    );
  }
}

class _DemoModeBanner extends StatelessWidget {
  const _DemoModeBanner();

  @override
  Widget build(BuildContext context) {
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg, vertical: AppSpacing.sm),
      decoration: const BoxDecoration(
        color: Color(0x1A8B5CF6),
        border: Border(
          left: BorderSide(color: AppColors.accentPurple, width: 3),
          bottom: BorderSide(color: AppColors.border),
        ),
      ),
      child: Row(
        children: [
          const Icon(Icons.circle, size: 8, color: AppColors.accentPurple),
          const SizedBox(width: AppSpacing.sm),
          const Text('DEMO',
              style: TextStyle(
                  fontWeight: FontWeight.w700,
                  fontSize: 12,
                  color: AppColors.accentPurple)),
          const SizedBox(width: AppSpacing.sm),
          Expanded(
            child: Text(
              'This is a display preference only -- it does not change the data shown on this '
              'page. Individual features (Backtesting, Portfolio Theory, ML) each have their '
              'own Demo/Real data source toggle.',
              style: AppTypography.metricSubLabel
                  .copyWith(color: AppColors.textSecondary),
              overflow: TextOverflow.ellipsis,
            ),
          ),
        ],
      ),
    );
  }
}

class _NotificationBell extends StatelessWidget {
  @override
  Widget build(BuildContext context) {
    return Stack(
      clipBehavior: Clip.none,
      children: [
        Container(
          width: 36,
          height: 36,
          decoration: BoxDecoration(
            color: AppColors.surface,
            border: Border.all(color: AppColors.border),
            borderRadius: BorderRadius.circular(8),
          ),
          child: const Icon(Icons.notifications_none,
              size: 18, color: AppColors.textSecondary),
        ),
      ],
    );
  }
}

class _AvatarMenu extends ConsumerWidget {
  final String? userName;
  final String? email;

  const _AvatarMenu({required this.userName, required this.email});

  String _initials(String? name) {
    if (name == null || name.trim().isEmpty) return '?';
    final parts = name.trim().split(RegExp(r'\s+'));
    final letters =
        parts.take(2).map((p) => p.isNotEmpty ? p[0].toUpperCase() : '').join();
    return letters.isEmpty ? '?' : letters;
  }

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return PopupMenuButton<String>(
      key: const Key('topBarAvatarMenu'),
      tooltip: userName ?? 'Account',
      onSelected: (value) {
        if (value == 'logout') {
          ref.read(authNotifierProvider.notifier).logout();
        }
      },
      itemBuilder: (context) => [
        if (email != null)
          PopupMenuItem<String>(
              enabled: false,
              child: Text(email!, style: const TextStyle(fontSize: 12))),
        const PopupMenuItem<String>(value: 'logout', child: Text('Logout')),
      ],
      child: CircleAvatar(
        radius: 16,
        backgroundColor: AppColors.accentBlue,
        child: Text(
          _initials(userName),
          style: const TextStyle(
              fontSize: 12, fontWeight: FontWeight.w700, color: Colors.white),
        ),
      ),
    );
  }
}

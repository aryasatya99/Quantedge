import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../domain/strategy_definition.dart';
import '../providers/strategy_list_state.dart';
import '../providers/strategy_provider.dart';
import 'strategy_builder_page.dart';

/// Strategy Builder (list) -- restyled to match the Dashboard/Portfolio/
/// Watchlist/Risk Analytics/Backtesting/Portfolio Theory/Factor Model/
/// Quant redesign's dark "fintech" design system, while
/// `strategyListNotifierProvider` (CRUD) is UNCHANGED. The FAB was
/// replaced with a header button (same pattern as Portfolio's "Add
/// Holding"/Watchlist's "Add Symbol") since this page no longer
/// provides its own Scaffold (AppShell's topbar already shows the
/// title) -- a FAB requires a Scaffold ancestor.
class StrategyListPage extends ConsumerStatefulWidget {
  const StrategyListPage({super.key});

  @override
  ConsumerState<StrategyListPage> createState() => _StrategyListPageState();
}

class _StrategyListPageState extends ConsumerState<StrategyListPage> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _fetch());
  }

  void _fetch() {
    ref.read(strategyListNotifierProvider.notifier).loadStrategies();
  }

  Future<void> _openBuilder({StrategyDefinition? existing}) async {
    await Navigator.of(context).push(
      MaterialPageRoute(
          builder: (_) => StrategyBuilderPage(existingStrategy: existing)),
    );
    _fetch();
  }

  /// Duplikasi: buka builder dalam mode "create baru" dengan data
  /// pre-filled dari strategy asal (existingStrategy=null supaya Save
  /// membuat strategy BARU, bukan menimpa yang asli).
  Future<void> _duplicateStrategy(StrategyDefinition strategy) async {
    await Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => StrategyBuilderPage(
          existingStrategy: null,
          duplicateFrom: strategy,
        ),
      ),
    );
    _fetch();
  }

  Future<void> _deleteStrategy(String id) async {
    await ref.read(strategyListNotifierProvider.notifier).deleteStrategy(id);
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(strategyListNotifierProvider);

    return ColoredBox(
      color: AppColors.background,
      child: _buildBody(context, state),
    );
  }

  Widget _buildBody(BuildContext context, StrategyListState state) {
    return switch (state) {
      StrategyListInitial() ||
      StrategyListLoading() =>
        const Center(child: CircularProgressIndicator()),
      StrategyListSuccess(:final strategies) => _buildList(context, strategies),
      StrategyListEmpty() => Center(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.xxl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.rule_outlined,
                    size: 48, color: AppColors.textMuted),
                const SizedBox(height: AppSpacing.md),
                const Text(
                  'No strategies yet',
                  style: TextStyle(
                      color: AppColors.textPrimary,
                      fontSize: 16,
                      fontWeight: FontWeight.w600),
                ),
                const SizedBox(height: AppSpacing.sm),
                const Text(
                  'Create your first strategy to get started.',
                  style: AppTypography.metricSubLabel,
                ),
                const SizedBox(height: AppSpacing.lg),
                FilledButton.icon(
                  key: const Key('newStrategyButton'),
                  onPressed: () => _openBuilder(),
                  icon: const Icon(Icons.add, size: 18),
                  label: const Text('Create Strategy'),
                ),
              ],
            ),
          ),
        ),
      StrategyListError(:final message) => Center(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.xxl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.error_outline,
                    size: 40, color: AppColors.negative),
                const SizedBox(height: AppSpacing.md),
                const Text(
                  'Unable to load strategies.',
                  style: TextStyle(
                      color: AppColors.textPrimary,
                      fontWeight: FontWeight.w600),
                  textAlign: TextAlign.center,
                ),
                const SizedBox(height: AppSpacing.xs),
                Text(message,
                    style: AppTypography.metricSubLabel,
                    textAlign: TextAlign.center),
                const SizedBox(height: AppSpacing.lg),
                FilledButton(onPressed: _fetch, child: const Text('Retry')),
              ],
            ),
          ),
        ),
    };
  }

  Widget _buildList(BuildContext context, List<StrategyDefinition> strategies) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Row(
            crossAxisAlignment: CrossAxisAlignment.center,
            children: [
              const Expanded(
                child: Text(
                  'Build, backtest, and manage rule-based trading strategies.',
                  style: AppTypography.metricSubLabel,
                ),
              ),
              const SizedBox(width: AppSpacing.lg),
              IconButton(
                key: const Key('strategyRefreshButton'),
                tooltip: 'Refresh',
                onPressed: _fetch,
                icon: const Icon(Icons.refresh, color: AppColors.textSecondary),
              ),
              const SizedBox(width: AppSpacing.sm),
              FilledButton.icon(
                key: const Key('newStrategyButton'),
                onPressed: () => _openBuilder(),
                icon: const Icon(Icons.add, size: 18),
                label: const Text('New Strategy'),
              ),
            ],
          ),
          const SizedBox(height: AppSpacing.lg),
          Container(
            decoration: BoxDecoration(
              color: AppColors.surface,
              border: Border.all(color: AppColors.border),
              borderRadius: BorderRadius.circular(10),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                for (var i = 0; i < strategies.length; i++) ...[
                  if (i > 0) const Divider(color: AppColors.border, height: 1),
                  _StrategyRow(
                    strategy: strategies[i],
                    onOpen: () => _openBuilder(existing: strategies[i]),
                    onDuplicate: () => _duplicateStrategy(strategies[i]),
                    onDelete: () => _deleteStrategy(strategies[i].id),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _StrategyRow extends StatelessWidget {
  final StrategyDefinition strategy;
  final VoidCallback onOpen;
  final VoidCallback onDuplicate;
  final VoidCallback onDelete;

  const _StrategyRow({
    required this.strategy,
    required this.onOpen,
    required this.onDuplicate,
    required this.onDelete,
  });

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onOpen,
      child: Padding(
        padding: const EdgeInsets.symmetric(
            horizontal: AppSpacing.lg, vertical: AppSpacing.md),
        child: Row(
          children: [
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(strategy.name,
                      style: AppTypography.metricValue.copyWith(fontSize: 14)),
                  const SizedBox(height: 2),
                  Text(
                    strategy.description.isEmpty
                        ? 'No description'
                        : strategy.description,
                    style: AppTypography.metricSubLabel,
                    maxLines: 1,
                    overflow: TextOverflow.ellipsis,
                  ),
                  const SizedBox(height: 2),
                  Text(
                    '${strategy.conditionCount} condition(s) · Created ${strategy.createdAt.split('T').first}',
                    style: AppTypography.metricSubLabel,
                  ),
                ],
              ),
            ),
            PopupMenuButton<String>(
              key: Key('strategyMenuButton_${strategy.id}'),
              icon: const Icon(Icons.more_vert, color: AppColors.textMuted),
              onSelected: (action) {
                if (action == 'duplicate') onDuplicate();
                if (action == 'delete') _confirmDelete(context);
              },
              itemBuilder: (context) => const [
                PopupMenuItem(value: 'duplicate', child: Text('Duplicate')),
                PopupMenuItem(value: 'delete', child: Text('Delete')),
              ],
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _confirmDelete(BuildContext context) async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Delete Strategy'),
        content: Text('Delete "${strategy.name}"? This cannot be undone.'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(context, false),
              child: const Text('Cancel')),
          TextButton(
              onPressed: () => Navigator.pop(context, true),
              child: const Text('Delete')),
        ],
      ),
    );
    if (confirmed == true) {
      onDelete();
    }
  }
}

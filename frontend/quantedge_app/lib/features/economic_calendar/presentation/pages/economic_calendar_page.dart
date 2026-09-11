import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/period_filter_pills.dart';
import '../../domain/economic_event.dart';
import '../../domain/event_impact.dart';
import '../providers/economic_calendar_provider.dart';
import '../providers/economic_calendar_state.dart';
import '../widgets/economic_event_card.dart';
import '../widgets/economic_event_detail_sheet.dart';

enum _QuickRange { today, thisWeek, nextWeek }

const Map<_QuickRange, String> _quickRangeLabels = {
  _QuickRange.today: 'Today',
  _QuickRange.thisWeek: 'This Week',
  _QuickRange.nextWeek: 'Next Week',
};

/// Country/currency yang didukung dataset demo backend saat ini (lihat
/// StaticEconomicCalendarProvider) -- opsi filter dibatasi ke yang
/// benar-benar bisa menghasilkan hasil, bukan daftar sembarangan.
const List<String> _availableCountries = ['US', 'EU', 'GB', 'JP', 'AU', 'CA'];
const List<String> _availableCurrencies = [
  'USD',
  'EUR',
  'GBP',
  'JPY',
  'AUD',
  'CAD'
];

/// Restyled ke design system dark "fintech" (SWFTLT visual reference),
/// sementara `economicCalendarNotifierProvider` (GET /economic-calendar)
/// TIDAK BERUBAH. Flag emoji dihitung murni client-side dari kode
/// negara ISO-3166 alpha-2 (`event.country`, misalnya "US" -> "🇺🇸"),
/// bukan field dari backend. KPI ringkasan High/Medium/Low dihitung
/// dari event yang BENAR-BENAR sudah diambil pada rentang & filter
/// saat ini -- bukan agregat backend terpisah.
class EconomicCalendarPage extends ConsumerStatefulWidget {
  const EconomicCalendarPage({super.key});

  @override
  ConsumerState<EconomicCalendarPage> createState() =>
      _EconomicCalendarPageState();
}

class _EconomicCalendarPageState extends ConsumerState<EconomicCalendarPage> {
  _QuickRange _selectedRange = _QuickRange.today;
  String? _country;
  String? _currency;
  EventImpact? _impact;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _fetch());
  }

  (DateTime, DateTime) _rangeFor(_QuickRange range) {
    final now = DateTime.now();
    final today = DateTime(now.year, now.month, now.day);

    switch (range) {
      case _QuickRange.today:
        return (today, today);
      case _QuickRange.thisWeek:
        final monday = today.subtract(Duration(days: today.weekday - 1));
        final sunday = monday.add(const Duration(days: 6));
        return (monday, sunday);
      case _QuickRange.nextWeek:
        final thisMonday = today.subtract(Duration(days: today.weekday - 1));
        final nextMonday = thisMonday.add(const Duration(days: 7));
        final nextSunday = nextMonday.add(const Duration(days: 6));
        return (nextMonday, nextSunday);
    }
  }

  void _fetch() {
    final (from, to) = _rangeFor(_selectedRange);
    ref.read(economicCalendarNotifierProvider.notifier).loadEvents(
          from: from,
          to: to,
          country: _country,
          currency: _currency,
          impact: _impact,
        );
  }

  void _selectRange(String label) {
    final range =
        _quickRangeLabels.entries.firstWhere((e) => e.value == label).key;
    setState(() => _selectedRange = range);
    _fetch();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(economicCalendarNotifierProvider);

    return ColoredBox(
      color: AppColors.background,
      child: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(
              AppSpacing.lg,
              AppSpacing.lg,
              AppSpacing.lg,
              AppSpacing.sm,
            ),
            child: Row(
              children: [
                const Expanded(
                  child: Text(
                    'Real economic events from the calendar feed, filtered by range.',
                    style: AppTypography.metricSubLabel,
                  ),
                ),
                PeriodFilterPills(
                  options: _quickRangeLabels.values.toList(),
                  selected: _quickRangeLabels[_selectedRange]!,
                  onSelected: _selectRange,
                ),
              ],
            ),
          ),
          _FilterBar(
            country: _country,
            currency: _currency,
            impact: _impact,
            onCountryChanged: (value) {
              setState(() => _country = value);
              _fetch();
            },
            onCurrencyChanged: (value) {
              setState(() => _currency = value);
              _fetch();
            },
            onImpactChanged: (value) {
              setState(() => _impact = value);
              _fetch();
            },
          ),
          const SizedBox(height: AppSpacing.sm),
          const Divider(color: AppColors.border, height: 1),
          Expanded(child: _buildBody(context, state)),
        ],
      ),
    );
  }

  Widget _buildBody(BuildContext context, EconomicCalendarState state) {
    return switch (state) {
      EconomicCalendarInitial() ||
      EconomicCalendarLoading() =>
        const Center(child: CircularProgressIndicator()),
      EconomicCalendarSuccess(:final events) => ListView(
          key: const Key('economicCalendarListView'),
          padding: const EdgeInsets.all(AppSpacing.lg),
          children: [
            _ImpactSummary(events: events),
            const SizedBox(height: AppSpacing.lg),
            for (var i = 0; i < events.length; i++) ...[
              if (i > 0) const SizedBox(height: AppSpacing.sm),
              EconomicEventCard(
                event: events[i],
                onTap: () => EconomicEventDetailSheet.show(context, events[i]),
              ),
            ],
          ],
        ),
      EconomicCalendarEmpty() => const Center(
          child: Padding(
            padding: EdgeInsets.all(AppSpacing.xxl),
            child: Text(
              'Tidak ada event ekonomi pada rentang & filter yang dipilih.',
              style: AppTypography.metricSubLabel,
              textAlign: TextAlign.center,
            ),
          ),
        ),
      EconomicCalendarError(:final message) => Center(
          child: Padding(
            padding: const EdgeInsets.all(AppSpacing.xxl),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                const Icon(Icons.error_outline,
                    size: 40, color: AppColors.negative),
                const SizedBox(height: AppSpacing.md),
                const Text(
                  'Unable to load economic calendar.',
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
}

/// Ringkasan jumlah event per level impact -- dihitung murni dari
/// `events` yang sudah diambil untuk rentang & filter saat ini.
class _ImpactSummary extends StatelessWidget {
  final List<EconomicEvent> events;

  const _ImpactSummary({required this.events});

  @override
  Widget build(BuildContext context) {
    final high = events.where((e) => e.impact == EventImpact.high).length;
    final medium = events.where((e) => e.impact == EventImpact.medium).length;
    final low = events.where((e) => e.impact == EventImpact.low).length;

    return KpiGrid(
      maxColumns: 3,
      cards: [
        KpiCard(
            label: 'High Impact',
            value: '$high',
            accentColor: AppColors.negative),
        KpiCard(
            label: 'Medium Impact',
            value: '$medium',
            accentColor: AppColors.warning),
        KpiCard(
            label: 'Low Impact',
            value: '$low',
            accentColor: AppColors.textSecondary),
      ],
    );
  }
}

class _FilterBar extends StatelessWidget {
  final String? country;
  final String? currency;
  final EventImpact? impact;
  final ValueChanged<String?> onCountryChanged;
  final ValueChanged<String?> onCurrencyChanged;
  final ValueChanged<EventImpact?> onImpactChanged;

  const _FilterBar({
    required this.country,
    required this.currency,
    required this.impact,
    required this.onCountryChanged,
    required this.onCurrencyChanged,
    required this.onImpactChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(
          horizontal: AppSpacing.lg, vertical: AppSpacing.xs),
      child: SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        child: Row(
          children: [
            _FilterDropdown<String>(
              key: const Key('countryFilterDropdown'),
              hint: 'Country',
              value: country,
              items: _availableCountries,
              labelBuilder: (v) => v,
              onChanged: onCountryChanged,
            ),
            const SizedBox(width: AppSpacing.sm),
            _FilterDropdown<String>(
              key: const Key('currencyFilterDropdown'),
              hint: 'Currency',
              value: currency,
              items: _availableCurrencies,
              labelBuilder: (v) => v,
              onChanged: onCurrencyChanged,
            ),
            const SizedBox(width: AppSpacing.sm),
            _FilterDropdown<EventImpact>(
              key: const Key('impactFilterDropdown'),
              hint: 'Impact',
              value: impact,
              items: EventImpact.values,
              labelBuilder: (v) => v.label,
              onChanged: onImpactChanged,
            ),
          ],
        ),
      ),
    );
  }
}

class _FilterDropdown<T> extends StatelessWidget {
  final String hint;
  final T? value;
  final List<T> items;
  final String Function(T) labelBuilder;
  final ValueChanged<T?> onChanged;

  const _FilterDropdown({
    super.key,
    required this.hint,
    required this.value,
    required this.items,
    required this.labelBuilder,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return DropdownMenu<T?>(
      width: 140,
      hintText: hint,
      initialSelection: value,
      textStyle: const TextStyle(color: AppColors.textPrimary, fontSize: 13),
      menuStyle: MenuStyle(
        backgroundColor: WidgetStateProperty.all(AppColors.surfaceElevated),
      ),
      inputDecorationTheme: InputDecorationTheme(
        isDense: true,
        filled: true,
        fillColor: AppColors.surface,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(8),
          borderSide: const BorderSide(color: AppColors.border),
        ),
      ),
      dropdownMenuEntries: [
        DropdownMenuEntry(value: null, label: 'All'),
        ...items.map((item) =>
            DropdownMenuEntry(value: item, label: labelBuilder(item))),
      ],
      onSelected: onChanged,
    );
  }
}

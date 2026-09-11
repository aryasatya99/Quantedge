import 'package:flutter/material.dart';

/// Symbol + date-range input, reusable ACROSS screens that consume the
/// existing Historical Market Data infra (backend `/market-data/historical`,
/// `GetHistoricalMarketDataUseCase`) -- NOT a new data source, purely a
/// shared UI control. Callers own the actual fetch/analysis call; this
/// widget only collects/validates `symbol`/`startDate`/`endDate`.
class HistoricalDataSelector extends StatelessWidget {
  final TextEditingController symbolController;
  final DateTime? startDate;
  final DateTime? endDate;
  final ValueChanged<DateTime> onStartDateChanged;
  final ValueChanged<DateTime> onEndDateChanged;
  final bool enabled;

  const HistoricalDataSelector({
    super.key,
    required this.symbolController,
    required this.startDate,
    required this.endDate,
    required this.onStartDateChanged,
    required this.onEndDateChanged,
    this.enabled = true,
  });

  Future<void> _pickDate(
    BuildContext context,
    DateTime? initial,
    DateTime fallback,
    ValueChanged<DateTime> onChanged,
  ) async {
    final now = DateTime.now();
    final picked = await showDatePicker(
      context: context,
      initialDate: initial ?? fallback,
      firstDate: DateTime(2000),
      lastDate: now,
    );
    if (picked != null) {
      onChanged(picked);
    }
  }

  String _formatDate(DateTime? date) {
    if (date == null) return 'Select date';
    return '${date.year.toString().padLeft(4, '0')}-'
        '${date.month.toString().padLeft(2, '0')}-'
        '${date.day.toString().padLeft(2, '0')}';
  }

  @override
  Widget build(BuildContext context) {
    final now = DateTime.now();
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        TextField(
          key: const Key('historicalDataSelectorSymbolField'),
          controller: symbolController,
          enabled: enabled,
          textCapitalization: TextCapitalization.characters,
          decoration:
              const InputDecoration(labelText: 'Symbol', hintText: 'e.g. AAPL'),
        ),
        const SizedBox(height: 12),
        Row(
          children: [
            Expanded(
              child: OutlinedButton(
                key: const Key('historicalDataSelectorStartDateButton'),
                onPressed: enabled
                    ? () => _pickDate(
                          context,
                          startDate,
                          now.subtract(const Duration(days: 365)),
                          onStartDateChanged,
                        )
                    : null,
                child: Text('Start: ${_formatDate(startDate)}'),
              ),
            ),
            const SizedBox(width: 12),
            Expanded(
              child: OutlinedButton(
                key: const Key('historicalDataSelectorEndDateButton'),
                onPressed: enabled
                    ? () => _pickDate(context, endDate, now, onEndDateChanged)
                    : null,
                child: Text('End: ${_formatDate(endDate)}'),
              ),
            ),
          ],
        ),
      ],
    );
  }
}

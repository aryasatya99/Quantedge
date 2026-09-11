import 'package:flutter/material.dart';

/// N-symbol + date-range input, reusable ACROSS screens that consume
/// multi-asset historical portfolio endpoints (Optimizer/Efficient
/// Frontier/Portfolio Metrics historical) -- composes the SAME
/// symbol-field + date-picker building blocks as
/// [HistoricalDataSelector] (single-symbol), generalized to a
/// variable-length list of symbols sharing ONE date range. NOT a new
/// selector architecture -- purely a shared UI control, callers own
/// the actual fetch/analysis call.
class MultiSymbolHistoricalDataSelector extends StatelessWidget {
  final List<TextEditingController> symbolControllers;
  final DateTime? startDate;
  final DateTime? endDate;
  final ValueChanged<DateTime> onStartDateChanged;
  final ValueChanged<DateTime> onEndDateChanged;
  final VoidCallback onAddSymbol;
  final ValueChanged<int> onRemoveSymbol;
  final bool enabled;
  final int minSymbols;
  final int maxSymbols;

  const MultiSymbolHistoricalDataSelector({
    super.key,
    required this.symbolControllers,
    required this.startDate,
    required this.endDate,
    required this.onStartDateChanged,
    required this.onEndDateChanged,
    required this.onAddSymbol,
    required this.onRemoveSymbol,
    this.enabled = true,
    this.minSymbols = 2,
    this.maxSymbols = 10,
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
        for (int i = 0; i < symbolControllers.length; i++)
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Row(
              children: [
                Expanded(
                  child: TextField(
                    key: Key('multiSymbolField_$i'),
                    controller: symbolControllers[i],
                    enabled: enabled,
                    textCapitalization: TextCapitalization.characters,
                    decoration: InputDecoration(
                      labelText: 'Symbol ${i + 1}',
                      hintText: 'e.g. AAPL',
                    ),
                  ),
                ),
                if (symbolControllers.length > minSymbols)
                  IconButton(
                    key: Key('multiSymbolRemoveButton_$i'),
                    icon: const Icon(Icons.remove_circle_outline),
                    onPressed: enabled ? () => onRemoveSymbol(i) : null,
                  ),
              ],
            ),
          ),
        if (symbolControllers.length < maxSymbols)
          Align(
            alignment: Alignment.centerLeft,
            child: TextButton.icon(
              key: const Key('multiSymbolAddButton'),
              onPressed: enabled ? onAddSymbol : null,
              icon: const Icon(Icons.add),
              label: const Text('Add Symbol'),
            ),
          ),
        const SizedBox(height: 8),
        Row(
          children: [
            Expanded(
              child: OutlinedButton(
                key: const Key('multiSymbolStartDateButton'),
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
                key: const Key('multiSymbolEndDateButton'),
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

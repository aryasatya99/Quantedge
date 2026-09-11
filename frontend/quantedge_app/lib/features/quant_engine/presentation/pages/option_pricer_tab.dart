import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/theme/app_colors.dart';
import '../../../../core/theme/app_spacing.dart';
import '../../../../core/theme/app_typography.dart';
import '../../../../core/widgets/kpi_card.dart';
import '../../../../core/widgets/kpi_grid.dart';
import '../../../../core/widgets/section_card.dart';
import '../../domain/option_price_result.dart';
import '../providers/quant_engine_provider.dart';

/// Black-Scholes option pricing + Greeks -- the ONLY quant pricing
/// capability this backend provides (POST /quant/options/price, single
/// contract at a time). SWFTLT's "Implied Volatility" and "Vol
/// Surface" tabs require a real options-chain / multi-strike IV
/// dataset that does not exist in this architecture -- rather than
/// fabricate one, an explicit "not available" section is shown instead
/// of those tabs.
class OptionPricerTab extends ConsumerStatefulWidget {
  const OptionPricerTab({super.key});

  @override
  ConsumerState<OptionPricerTab> createState() => _OptionPricerTabState();
}

class _OptionPricerTabState extends ConsumerState<OptionPricerTab> {
  final _formKey = GlobalKey<FormState>();
  final _spotController = TextEditingController(text: '100');
  final _strikeController = TextEditingController(text: '100');
  final _expiryController = TextEditingController(text: '1');
  final _rateController = TextEditingController(text: '0.05');
  final _volatilityController = TextEditingController(text: '0.2');
  String _optionType = 'call';

  bool _isLoading = false;
  OptionPriceResult? _result;
  String? _errorMessage;

  @override
  void dispose() {
    _spotController.dispose();
    _strikeController.dispose();
    _expiryController.dispose();
    _rateController.dispose();
    _volatilityController.dispose();
    super.dispose();
  }

  Future<void> _calculate() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final repository = ref.read(quantEngineRepositoryProvider);
      final result = await repository.priceOption(
        spotPrice: double.parse(_spotController.text),
        strikePrice: double.parse(_strikeController.text),
        timeToExpiry: double.parse(_expiryController.text),
        riskFreeRate: double.parse(_rateController.text),
        volatility: double.parse(_volatilityController.text),
        optionType: _optionType,
      );
      setState(() => _result = result);
    } catch (e) {
      setState(() => _errorMessage = 'Failed to calculate: $e');
    } finally {
      setState(() => _isLoading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return SingleChildScrollView(
      padding: const EdgeInsets.all(AppSpacing.lg),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final isWide = constraints.maxWidth >= 900;
          final inputs = _InputsCard(
            formKey: _formKey,
            spotController: _spotController,
            strikeController: _strikeController,
            expiryController: _expiryController,
            rateController: _rateController,
            volatilityController: _volatilityController,
            optionType: _optionType,
            onOptionTypeChanged: (v) => setState(() => _optionType = v),
            isLoading: _isLoading,
            onCalculate: _calculate,
          );
          final results = _ResultsColumn(
            result: _result,
            errorMessage: _errorMessage,
          );

          if (isWide) {
            return Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                SizedBox(width: 300, child: inputs),
                const SizedBox(width: AppSpacing.lg),
                Expanded(child: results),
              ],
            );
          }
          return Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [inputs, const SizedBox(height: AppSpacing.lg), results],
          );
        },
      ),
    );
  }
}

class _InputsCard extends StatelessWidget {
  final GlobalKey<FormState> formKey;
  final TextEditingController spotController;
  final TextEditingController strikeController;
  final TextEditingController expiryController;
  final TextEditingController rateController;
  final TextEditingController volatilityController;
  final String optionType;
  final ValueChanged<String> onOptionTypeChanged;
  final bool isLoading;
  final VoidCallback onCalculate;

  const _InputsCard({
    required this.formKey,
    required this.spotController,
    required this.strikeController,
    required this.expiryController,
    required this.rateController,
    required this.volatilityController,
    required this.optionType,
    required this.onOptionTypeChanged,
    required this.isLoading,
    required this.onCalculate,
  });

  @override
  Widget build(BuildContext context) {
    return SectionCard(
      title: 'BLACK-SCHOLES INPUTS',
      child: Form(
        key: formKey,
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            SegmentedButton<String>(
              segments: const [
                ButtonSegment(value: 'call', label: Text('Call')),
                ButtonSegment(value: 'put', label: Text('Put')),
              ],
              selected: {optionType},
              onSelectionChanged: (selection) =>
                  onOptionTypeChanged(selection.first),
            ),
            const SizedBox(height: AppSpacing.md),
            _numberField(
                spotController, 'Spot Price (S)', 'Current asset price'),
            const SizedBox(height: AppSpacing.md),
            _numberField(
                strikeController, 'Strike Price (K)', 'Option strike price'),
            const SizedBox(height: AppSpacing.md),
            _numberField(expiryController, 'Time to Expiry (T, years)',
                'e.g. 0.5 = 6 months'),
            const SizedBox(height: AppSpacing.md),
            _numberField(
                rateController, 'Risk-Free Rate (r)', 'e.g. 0.05 = 5%'),
            const SizedBox(height: AppSpacing.md),
            _numberField(
                volatilityController, 'Volatility (σ)', 'e.g. 0.2 = 20%'),
            const SizedBox(height: AppSpacing.lg),
            FilledButton(
              key: const Key('optionPricerCalculateButton'),
              onPressed: isLoading ? null : onCalculate,
              child: isLoading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Calculate'),
            ),
          ],
        ),
      ),
    );
  }

  Widget _numberField(
      TextEditingController controller, String label, String hint) {
    return TextFormField(
      controller: controller,
      decoration: InputDecoration(labelText: label, hintText: hint),
      keyboardType:
          const TextInputType.numberWithOptions(decimal: true, signed: true),
      validator: (value) {
        if (value == null || value.isEmpty) return 'Required';
        if (double.tryParse(value) == null) return 'Must be a number';
        return null;
      },
    );
  }
}

class _ResultsColumn extends StatelessWidget {
  final OptionPriceResult? result;
  final String? errorMessage;

  const _ResultsColumn({required this.result, required this.errorMessage});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (errorMessage != null)
          Container(
            key: const Key('optionPricerErrorMessage'),
            padding: const EdgeInsets.symmetric(
                horizontal: AppSpacing.md, vertical: AppSpacing.sm),
            decoration: BoxDecoration(
              color: AppColors.negative.withValues(alpha: 0.08),
              border: const Border(
                  left: BorderSide(color: AppColors.negative, width: 3)),
              borderRadius: BorderRadius.circular(4),
            ),
            child: Text(errorMessage!,
                style:
                    const TextStyle(color: AppColors.negative, fontSize: 12)),
          )
        else if (result == null)
          const SectionCard(
            title: 'RESULT',
            child: Padding(
              padding: EdgeInsets.symmetric(vertical: AppSpacing.xl),
              child: Column(
                children: [
                  Icon(Icons.calculate_outlined,
                      size: 32, color: AppColors.textMuted),
                  SizedBox(height: AppSpacing.sm),
                  Text(
                    'Enter option parameters and calculate',
                    style: TextStyle(
                        color: AppColors.textSecondary,
                        fontSize: 13,
                        fontWeight: FontWeight.w600),
                  ),
                ],
              ),
            ),
          )
        else ...[
          Container(
            key: const Key('optionPricerResultCard'),
            child: SectionCard(
              title: 'THEORETICAL PRICE',
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    '\$${result!.price.toStringAsFixed(4)}',
                    style: AppTypography.kpiValue.copyWith(fontSize: 32),
                  ),
                  const SizedBox(height: AppSpacing.lg),
                  const Text('GREEKS', style: AppTypography.sectionLabel),
                  const SizedBox(height: AppSpacing.md),
                  KpiGrid(
                    maxColumns: 5,
                    cards: [
                      KpiCard(
                          label: 'Delta (Δ)',
                          value: result!.delta.toStringAsFixed(4),
                          accentColor: AppColors.accentBlue),
                      KpiCard(
                          label: 'Gamma (Γ)',
                          value: result!.gamma.toStringAsFixed(6),
                          accentColor: AppColors.accentPurple),
                      KpiCard(
                          label: 'Theta (Θ)',
                          value: result!.theta.toStringAsFixed(4),
                          accentColor: AppColors.negative),
                      KpiCard(
                          label: 'Vega (ν)',
                          value: result!.vega.toStringAsFixed(4),
                          accentColor: AppColors.warning),
                      KpiCard(
                          label: 'Rho (ρ)',
                          value: result!.rho.toStringAsFixed(4),
                          accentColor: AppColors.positive),
                    ],
                  ),
                ],
              ),
            ),
          ),
        ],
        const SizedBox(height: AppSpacing.lg),
        const SectionCard(
          title: 'IMPLIED VOLATILITY',
          child: Text(
            'Not available -- this requires a real options-chain / multi-strike implied '
            'volatility dataset, which the backend does not currently provide. This section '
            'intentionally shows no data rather than a fabricated volatility smile or surface.',
            style: AppTypography.metricSubLabel,
          ),
        ),
      ],
    );
  }
}

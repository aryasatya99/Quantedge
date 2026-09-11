/// Domain Model: StrategyDefinition (Visual Strategy Builder)
///
/// Cerminan langsung dari struktur backend
/// (app/domain/entities/strategy_definition.py) -- HANYA enum & angka,
/// TIDAK PERNAH kode/ekspresi bebas. Lihat backend untuk dokumentasi
/// lengkap keterbatasan tiap enum (indicator/price field yang didukung).
library;

enum IndicatorType {
  sma('SMA'),
  ema('EMA'),
  rsi('RSI');

  final String value;
  const IndicatorType(this.value);

  static IndicatorType fromValue(String value) =>
      IndicatorType.values.firstWhere((e) => e.value == value);
}

enum PriceField {
  close('CLOSE');

  final String value;
  const PriceField(this.value);

  static PriceField fromValue(String value) =>
      PriceField.values.firstWhere((e) => e.value == value);
}

/// Sinyal ML Signal Engine yang sudah ada -- cerminan langsung dari
/// backend `MLSignalType` (lihat app/domain/entities/ml_signal.py).
enum MLSignalType {
  buy('BUY'),
  hold('HOLD'),
  sell('SELL');

  final String value;
  const MLSignalType(this.value);

  static MLSignalType fromValue(String value) =>
      MLSignalType.values.firstWhere((e) => e.value == value);
}

enum OperandType {
  indicator('INDICATOR'),
  priceField('PRICE_FIELD'),
  constant('CONSTANT'),
  mlSignal('ML_SIGNAL'),
  mlProbability('ML_PROBABILITY'),
  mlSignalLiteral('ML_SIGNAL_LITERAL');

  final String value;
  const OperandType(this.value);

  static OperandType fromValue(String value) =>
      OperandType.values.firstWhere((e) => e.value == value);
}

enum ComparisonOperator {
  greaterThan('GREATER_THAN', '>'),
  lessThan('LESS_THAN', '<'),
  greaterThanOrEqual('GREATER_THAN_OR_EQUAL', '>='),
  lessThanOrEqual('LESS_THAN_OR_EQUAL', '<='),
  equal('EQUAL', '=='),
  notEqual('NOT_EQUAL', '!='),
  crossesAbove('CROSSES_ABOVE', 'crosses above'),
  crossesBelow('CROSSES_BELOW', 'crosses below');

  final String value;
  final String label;
  const ComparisonOperator(this.value, this.label);

  static ComparisonOperator fromValue(String value) =>
      ComparisonOperator.values.firstWhere((e) => e.value == value);
}

enum LogicalOperator {
  and('AND'),
  or('OR');

  final String value;
  const LogicalOperator(this.value);

  static LogicalOperator fromValue(String value) =>
      LogicalOperator.values.firstWhere((e) => e.value == value);
}

enum PositionSizingType {
  percentOfCapital('PERCENT_OF_CAPITAL', '% of Capital'),
  fixedQuantity('FIXED_QUANTITY', 'Fixed Quantity');

  final String value;
  final String label;
  const PositionSizingType(this.value, this.label);

  static PositionSizingType fromValue(String value) =>
      PositionSizingType.values.firstWhere((e) => e.value == value);
}

class Operand {
  final OperandType type;
  final IndicatorType? indicator;
  final int? period;
  final PriceField? priceField;
  final double? constantValue;
  final MLSignalType? mlSignalLiteral;
  final String? modelName;

  const Operand({
    required this.type,
    this.indicator,
    this.period,
    this.priceField,
    this.constantValue,
    this.mlSignalLiteral,
    this.modelName,
  });

  factory Operand.indicatorOperand(IndicatorType indicator, int period) =>
      Operand(
        type: OperandType.indicator,
        indicator: indicator,
        period: period,
      );

  factory Operand.price() =>
      const Operand(type: OperandType.priceField, priceField: PriceField.close);

  factory Operand.constant(double value) =>
      Operand(type: OperandType.constant, constantValue: value);

  /// `modelName` opsional -- null berarti pakai model default ML Signal
  /// Engine (lihat backend StrategyDefinition.ml_model_name()).
  factory Operand.mlSignal({String? modelName}) =>
      Operand(type: OperandType.mlSignal, modelName: modelName);

  factory Operand.mlProbability({String? modelName}) =>
      Operand(type: OperandType.mlProbability, modelName: modelName);

  factory Operand.mlSignalLiteralValue(MLSignalType signal) =>
      Operand(type: OperandType.mlSignalLiteral, mlSignalLiteral: signal);

  factory Operand.fromJson(Map<String, dynamic> json) {
    return Operand(
      type: OperandType.fromValue(json['type'] as String),
      indicator: json['indicator'] != null
          ? IndicatorType.fromValue(json['indicator'] as String)
          : null,
      period: json['period'] as int?,
      priceField: json['price_field'] != null
          ? PriceField.fromValue(json['price_field'] as String)
          : null,
      constantValue: (json['constant_value'] as num?)?.toDouble(),
      mlSignalLiteral: json['ml_signal_literal'] != null
          ? MLSignalType.fromValue(json['ml_signal_literal'] as String)
          : null,
      modelName: json['model_name'] as String?,
    );
  }

  Map<String, dynamic> toJson() => {
        'type': type.value,
        'indicator': indicator?.value,
        'period': period,
        'price_field': priceField?.value,
        'constant_value': constantValue,
        'ml_signal_literal': mlSignalLiteral?.value,
        'model_name': modelName,
      };

  String describe() {
    switch (type) {
      case OperandType.indicator:
        return '${indicator!.value}(${period ?? '?'})';
      case OperandType.priceField:
        return priceField!.value;
      case OperandType.constant:
        return (constantValue ?? 0).toString();
      case OperandType.mlSignal:
        return modelName != null ? 'ML Signal ($modelName)' : 'ML Signal';
      case OperandType.mlProbability:
        return modelName != null
            ? 'ML Probability ($modelName)'
            : 'ML Probability';
      case OperandType.mlSignalLiteral:
        return mlSignalLiteral?.value ?? '?';
    }
  }
}

class Condition {
  final Operand left;
  final ComparisonOperator operator;
  final Operand right;

  const Condition(
      {required this.left, required this.operator, required this.right});

  factory Condition.fromJson(Map<String, dynamic> json) {
    return Condition(
      left: Operand.fromJson(json['left'] as Map<String, dynamic>),
      operator: ComparisonOperator.fromValue(json['operator'] as String),
      right: Operand.fromJson(json['right'] as Map<String, dynamic>),
    );
  }

  Map<String, dynamic> toJson() => {
        'left': left.toJson(),
        'operator': operator.value,
        'right': right.toJson(),
      };

  String describe() =>
      '${left.describe()} ${operator.label} ${right.describe()}';
}

class ConditionGroup {
  final LogicalOperator operator;
  final List<Condition> conditions;
  final List<ConditionGroup> groups;

  const ConditionGroup({
    required this.operator,
    this.conditions = const [],
    this.groups = const [],
  });

  factory ConditionGroup.fromJson(Map<String, dynamic> json) {
    return ConditionGroup(
      operator: LogicalOperator.fromValue(json['operator'] as String),
      conditions: (json['conditions'] as List<dynamic>? ?? [])
          .map((c) => Condition.fromJson(c as Map<String, dynamic>))
          .toList(),
      groups: (json['groups'] as List<dynamic>? ?? [])
          .map((g) => ConditionGroup.fromJson(g as Map<String, dynamic>))
          .toList(),
    );
  }

  Map<String, dynamic> toJson() => {
        'operator': operator.value,
        'conditions': conditions.map((c) => c.toJson()).toList(),
        'groups': groups.map((g) => g.toJson()).toList(),
      };

  String describe() {
    if (conditions.isEmpty && groups.isEmpty) return '(no conditions)';
    final parts = [
      ...conditions.map((c) => c.describe()),
      ...groups.map((g) => '(${g.describe()})'),
    ];
    return parts.join(' ${operator.value} ');
  }
}

class PositionSizing {
  final PositionSizingType type;
  final double value;

  const PositionSizing({required this.type, required this.value});

  factory PositionSizing.fromJson(Map<String, dynamic> json) {
    return PositionSizing(
      type: PositionSizingType.fromValue(json['type'] as String),
      value: (json['value'] as num).toDouble(),
    );
  }

  Map<String, dynamic> toJson() => {'type': type.value, 'value': value};
}

class StrategyDefinition {
  final String id;
  final String name;
  final String description;
  final String? symbol;
  final String? timeframe;
  final ConditionGroup entryRule;
  final ConditionGroup exitRule;
  final PositionSizing positionSizing;
  final int conditionCount;
  final String createdAt;
  final String updatedAt;

  const StrategyDefinition({
    required this.id,
    required this.name,
    required this.description,
    required this.symbol,
    required this.timeframe,
    required this.entryRule,
    required this.exitRule,
    required this.positionSizing,
    required this.conditionCount,
    required this.createdAt,
    required this.updatedAt,
  });

  factory StrategyDefinition.fromJson(Map<String, dynamic> json) {
    return StrategyDefinition(
      id: json['id'] as String,
      name: json['name'] as String,
      description: json['description'] as String,
      symbol: json['symbol'] as String?,
      timeframe: json['timeframe'] as String?,
      entryRule:
          ConditionGroup.fromJson(json['entry_rule'] as Map<String, dynamic>),
      exitRule:
          ConditionGroup.fromJson(json['exit_rule'] as Map<String, dynamic>),
      positionSizing: PositionSizing.fromJson(
          json['position_sizing'] as Map<String, dynamic>),
      conditionCount: json['condition_count'] as int,
      createdAt: json['created_at'] as String,
      updatedAt: json['updated_at'] as String,
    );
  }
}

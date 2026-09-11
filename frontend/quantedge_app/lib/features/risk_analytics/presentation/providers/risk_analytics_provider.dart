import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/risk_analytics_repository.dart';

final riskAnalyticsRepositoryProvider =
    Provider<RiskAnalyticsRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return RiskAnalyticsRepository(dio);
});

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/backtesting_repository.dart';

final backtestingRepositoryProvider = Provider<BacktestingRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return BacktestingRepository(dio);
});

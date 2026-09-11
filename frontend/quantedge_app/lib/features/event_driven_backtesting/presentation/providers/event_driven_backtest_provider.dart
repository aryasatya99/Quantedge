import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/event_driven_backtest_repository.dart';

final eventDrivenBacktestRepositoryProvider =
    Provider<EventDrivenBacktestRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return EventDrivenBacktestRepository(dio);
});

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/quant_engine_repository.dart';

final quantEngineRepositoryProvider = Provider<QuantEngineRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return QuantEngineRepository(dio);
});

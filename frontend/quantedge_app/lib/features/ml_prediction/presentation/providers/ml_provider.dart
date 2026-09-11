import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/ml_repository.dart';

final mlRepositoryProvider = Provider<MlRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return MlRepository(dio);
});

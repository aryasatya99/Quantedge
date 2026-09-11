import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/kelly_repository.dart';

final kellyRepositoryProvider = Provider<KellyRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return KellyRepository(dio);
});

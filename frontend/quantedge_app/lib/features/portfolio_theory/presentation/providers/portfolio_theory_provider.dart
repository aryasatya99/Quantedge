import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/portfolio_theory_repository.dart';

final portfolioTheoryRepositoryProvider =
    Provider<PortfolioTheoryRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return PortfolioTheoryRepository(dio);
});

import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../../../core/network/dio_provider.dart';
import '../../data/portfolio_repository.dart';
import '../../domain/holding.dart';

final portfolioRepositoryProvider = Provider<PortfolioRepository>((ref) {
  final dio = ref.watch(dioProvider);
  return PortfolioRepository(dio);
});

final portfolioProvider =
    AsyncNotifierProvider<PortfolioNotifier, List<Holding>>(
        PortfolioNotifier.new);

class PortfolioNotifier extends AsyncNotifier<List<Holding>> {
  @override
  Future<List<Holding>> build() async {
    final repository = ref.watch(portfolioRepositoryProvider);
    return repository.getHoldings();
  }

  Future<void> addHolding({
    required String symbol,
    required double quantity,
    required double averageBuyPrice,
  }) async {
    final repository = ref.read(portfolioRepositoryProvider);
    await repository.addHolding(
      symbol: symbol,
      quantity: quantity,
      averageBuyPrice: averageBuyPrice,
    );
    ref.invalidateSelf();
    await future;
  }

  Future<void> deleteHolding(String holdingId) async {
    final repository = ref.read(portfolioRepositoryProvider);
    await repository.deleteHolding(holdingId);
    ref.invalidateSelf();
    await future;
  }
}

import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'market_data_provider.dart';

final combinedPriceProvider = Provider.family<double?, String>((ref, symbol) {
  final liveTrade = ref.watch(liveTradeStreamProvider(symbol));
  final restQuote = ref.watch(quoteProvider(symbol));

  return liveTrade.maybeWhen(
    data: (trade) => trade.price,
    orElse: () => restQuote.maybeWhen(
      data: (quote) => quote.currentPrice,
      orElse: () => null,
    ),
  );
});

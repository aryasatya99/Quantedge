import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/holding.dart';

class PortfolioRepository {
  final Dio _dio;

  PortfolioRepository(this._dio);

  Future<List<Holding>> getHoldings() async {
    final response =
        await _dio.get('${AppConstants.baseUrl}/portfolio/holdings');
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map((json) => Holding.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  Future<Holding> addHolding({
    required String symbol,
    required double quantity,
    required double averageBuyPrice,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/portfolio/holdings',
      data: {
        'symbol': symbol,
        'quantity': quantity,
        'average_buy_price': averageBuyPrice,
      },
    );
    return Holding.fromJson(response.data as Map<String, dynamic>);
  }

  Future<void> deleteHolding(String holdingId) async {
    await _dio.delete('${AppConstants.baseUrl}/portfolio/holdings/$holdingId');
  }
}

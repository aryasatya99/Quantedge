import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/option_price_result.dart';

class QuantEngineRepository {
  final Dio _dio;

  QuantEngineRepository(this._dio);

  Future<OptionPriceResult> priceOption({
    required double spotPrice,
    required double strikePrice,
    required double timeToExpiry,
    required double riskFreeRate,
    required double volatility,
    required String optionType,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/quant/options/price',
      data: {
        'spot_price': spotPrice,
        'strike_price': strikePrice,
        'time_to_expiry': timeToExpiry,
        'risk_free_rate': riskFreeRate,
        'volatility': volatility,
        'option_type': optionType,
      },
    );
    return OptionPriceResult.fromJson(response.data as Map<String, dynamic>);
  }
}

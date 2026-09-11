import 'package:dio/dio.dart';

import '../../../core/constants/app_constants.dart';
import '../domain/factor_model.dart';

class FactorModelRepository {
  final Dio _dio;

  FactorModelRepository(this._dio);

  Future<List<FactorDefinition>> getAvailableFactors() async {
    final response =
        await _dio.get('${AppConstants.baseUrl}/factors/available');
    final List<dynamic> data = response.data as List<dynamic>;
    return data
        .map((json) => FactorDefinition.fromJson(json as Map<String, dynamic>))
        .toList();
  }

  /// `assetReturns`/`factorReturns` opsional -- aplikasi ini tidak
  /// menyimpan deret return historis apa pun, jadi tanpa parameter ini
  /// seluruh factor akan kembali dengan status unavailable (jujur,
  /// bukan dikarang). Parameter ini disediakan untuk pemanggil yang
  /// memang punya data historis sendiri.
  Future<FactorModelResult> analyzeFactorModel({
    List<String>? factorIds,
    List<double>? assetReturns,
    Map<String, List<double>>? factorReturns,
  }) async {
    final response = await _dio.post(
      '${AppConstants.baseUrl}/factors/analyze',
      data: {
        'factor_ids': factorIds ??
            [
              'MARKET',
              'SIZE',
              'VALUE',
              'MOMENTUM',
              'QUALITY',
              'LOW_VOLATILITY'
            ],
        if (assetReturns != null) 'asset_returns': assetReturns,
        if (factorReturns != null) 'factor_returns': factorReturns,
      },
    );
    return FactorModelResult.fromJson(response.data as Map<String, dynamic>);
  }
}

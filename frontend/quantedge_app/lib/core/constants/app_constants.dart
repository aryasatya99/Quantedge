class AppConstants {
  AppConstants._();

  /// Override saat build/run dengan:
  ///   flutter run --dart-define=API_BASE_URL=https://api.staging.quantedge.app/api/v1 \
  ///               --dart-define=WS_BASE_URL=wss://api.staging.quantedge.app/api/v1
  /// Default localhost dipakai kalau tidak di-override, cocok untuk dev harian.
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://127.0.0.1:8000/api/v1',
  );
  static const String wsBaseUrl = String.fromEnvironment(
    'WS_BASE_URL',
    defaultValue: 'ws://127.0.0.1:8000/api/v1',
  );
  static const String appName = 'QuantEdge';

  /// SAMA PERSIS dengan `version` di pubspec.yaml -- dipakai footer
  /// sidebar. Flutter tidak expose versi pubspec ke kode tanpa
  /// dependency tambahan (mis. package_info_plus), jadi nilai ini
  /// HARUS disinkronkan manual tiap kali versi pubspec berubah --
  /// BUKAN angka yang dikarang.
  static const String appVersion = '0.1.0';
}

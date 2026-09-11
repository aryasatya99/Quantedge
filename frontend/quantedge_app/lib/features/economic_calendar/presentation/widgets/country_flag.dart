/// Konversi kode negara ISO-3166 alpha-2 (field `country` dari
/// GET /economic-calendar) menjadi flag emoji, murni computed
/// client-side dari dua karakter kode -- BUKAN field dari backend.
/// Kode yang tidak dikenali (bukan 2 huruf) mengembalikan string
/// kosong, bukan flag yang salah.
String countryFlag(String countryCode) {
  if (countryCode.length != 2) return '';
  final upper = countryCode.toUpperCase();
  const regionalIndicatorBase = 0x1F1E6;
  final codeUnits = upper.codeUnits;
  if (codeUnits[0] < 65 ||
      codeUnits[0] > 90 ||
      codeUnits[1] < 65 ||
      codeUnits[1] > 90) {
    return '';
  }
  final first = regionalIndicatorBase + (codeUnits[0] - 65);
  final second = regionalIndicatorBase + (codeUnits[1] - 65);
  return String.fromCharCode(first) + String.fromCharCode(second);
}

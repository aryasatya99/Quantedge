// P0-3: Unit test untuk AuthRepository.requestPasswordReset setelah
// backend (P0-1) berhenti mengembalikan reset_token di response.
//
// Menggunakan HttpClientAdapter palsu (bagian dari package:dio sendiri,
// tanpa dependency tambahan) supaya test berjalan tanpa jaringan
// sungguhan, sekaligus memverifikasi AuthRepository benar-benar tidak
// lagi membaca field 'reset_token' dari response body manapun.

import 'dart:async';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:quantedge_app/features/auth/data/auth_repository.dart';
import 'package:quantedge_app/features/auth/domain/auth_exception.dart';

class _FakeHttpClientAdapter implements HttpClientAdapter {
  _FakeHttpClientAdapter({required this.statusCode, required this.body});

  final int statusCode;
  final Map<String, dynamic> body;

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    return ResponseBody.fromString(
      '{${body.entries.map((e) => '"${e.key}":"${e.value}"').join(',')}}',
      statusCode,
      headers: {
        Headers.contentTypeHeader: [Headers.jsonContentType],
      },
    );
  }

  @override
  void close({bool force = false}) {}
}

void main() {
  group('AuthRepository.requestPasswordReset', () {
    test('tidak melempar error meski response tidak mengandung reset_token',
        () async {
      final dio = Dio()
        ..httpClientAdapter = _FakeHttpClientAdapter(
          statusCode: 200,
          body: {
            'message':
                'Jika email terdaftar, instruksi reset password telah dikirim ke email tersebut.'
          },
        );
      final repository = AuthRepository(dio: dio);

      await expectLater(
          repository.requestPasswordReset('user@example.com'), completes);
    });

    test('tetap melempar AuthException saat server mengembalikan error',
        () async {
      final dio = Dio()
        ..httpClientAdapter = _FakeHttpClientAdapter(
          statusCode: 422,
          body: {'detail': 'Format email tidak valid'},
        );
      final repository = AuthRepository(dio: dio);

      await expectLater(
        repository.requestPasswordReset('not-an-email'),
        throwsA(isA<AuthException>()),
      );
    });
  });
}

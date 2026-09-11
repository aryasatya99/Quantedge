import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../features/auth/presentation/providers/auth_notifier.dart';
import 'auth_interceptor.dart';

final dioProvider = Provider<Dio>((ref) {
  final dio = Dio();
  final storageService = ref.watch(secureStorageServiceProvider);
  final refreshDio = Dio();
  dio.interceptors.add(AuthInterceptor(storageService, refreshDio, ref));
  return dio;
});

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../providers/health_provider.dart';

/// Halaman placeholder untuk Milestone 1.
///
/// Tujuan halaman ini murni untuk memverifikasi bahwa:
/// 1. Flutter app bisa render dengan Material 3 theme
/// 2. Riverpod provider berfungsi
/// 3. Koneksi HTTP ke backend FastAPI berhasil end-to-end
///
/// Halaman ini akan digantikan oleh Dashboard sungguhan di Milestone
/// berikutnya.
class HealthCheckPage extends ConsumerWidget {
  const HealthCheckPage({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final healthAsync = ref.watch(healthStatusProvider);

    return Scaffold(
      appBar: AppBar(
        title: const Text('QuantEdge — System Check'),
        centerTitle: false,
      ),
      body: Center(
        child: Padding(
          padding: const EdgeInsets.all(24.0),
          child: healthAsync.when(
            data: (status) =>
                _buildHealthyState(context, status.serviceName, status.version),
            loading: () => const CircularProgressIndicator(),
            error: (error, stackTrace) => _buildErrorState(context, error),
          ),
        ),
      ),
      floatingActionButton: FloatingActionButton(
        onPressed: () => ref.refresh(healthStatusProvider),
        tooltip: 'Refresh',
        child: const Icon(Icons.refresh),
      ),
    );
  }

  Widget _buildHealthyState(
      BuildContext context, String serviceName, String version) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(
          Icons.check_circle,
          color: Colors.green.shade600,
          size: 64,
        ),
        const SizedBox(height: 16),
        Text(
          'Backend Terhubung',
          style: Theme.of(context).textTheme.headlineSmall,
        ),
        const SizedBox(height: 8),
        Text('$serviceName v$version'),
      ],
    );
  }

  Widget _buildErrorState(BuildContext context, Object error) {
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Icon(
          Icons.error_outline,
          color: Theme.of(context).colorScheme.error,
          size: 64,
        ),
        const SizedBox(height: 16),
        Text(
          'Gagal Terhubung ke Backend',
          style: Theme.of(context).textTheme.headlineSmall,
        ),
        const SizedBox(height: 8),
        Text(
          'Pastikan backend FastAPI berjalan di http://127.0.0.1:8000\n$error',
          textAlign: TextAlign.center,
          style: Theme.of(context).textTheme.bodySmall,
        ),
      ],
    );
  }
}

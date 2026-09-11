import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/router/app_router.dart';
import 'core/theme/app_theme.dart';

void main() {
  runApp(const ProviderScope(child: QuantEdgeApp()));
}

class QuantEdgeApp extends ConsumerWidget {
  const QuantEdgeApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(appRouterProvider);
    return MaterialApp.router(
      title: 'QuantEdge',
      debugShowCheckedModeBanner: false,
      // Dark fintech theme adalah default aplikasi sejak redesign Figma
      // Make (design-reference/) -- BUKAN mengikuti system theme lagi,
      // karena referensi visualnya dark-only. `theme`/`darkTheme` tetap
      // diisi keduanya (kontrak MaterialApp.router) tapi `themeMode`
      // dikunci ke dark supaya konsisten di semua platform.
      theme: AppTheme.darkTheme,
      darkTheme: AppTheme.darkTheme,
      themeMode: ThemeMode.dark,
      routerConfig: router,
    );
  }
}

import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../features/auth/presentation/pages/forgot_password_page.dart';
import '../../features/auth/presentation/pages/login_page.dart';
import '../../features/auth/presentation/pages/register_page.dart';
import '../../features/auth/presentation/pages/reset_password_page.dart';
import '../../features/auth/presentation/providers/auth_notifier.dart';
import '../../features/auth/presentation/providers/auth_state.dart';
import '../../features/backtesting/presentation/pages/backtesting_page.dart';
import '../../features/dashboard/presentation/pages/dashboard_page.dart';
import '../../features/economic_calendar/presentation/pages/economic_calendar_page.dart';
import '../../features/event_driven_backtesting/presentation/pages/event_driven_backtest_page.dart';
import '../../features/factor_model/presentation/pages/factor_model_page.dart';
import '../../features/market_data/presentation/pages/watchlist_page.dart';
import '../../features/markets/presentation/pages/markets_page.dart';
import '../../features/ml_prediction/presentation/pages/ml_prediction_page.dart';
import '../../features/news/presentation/pages/news_page.dart';
import '../../features/portfolio/presentation/pages/portfolio_page.dart';
import '../../features/portfolio_theory/presentation/pages/portfolio_theory_page.dart';
import '../../features/quant_engine/presentation/pages/option_pricer_page.dart';
import '../../features/reports/presentation/pages/reports_page.dart';
import '../../features/research/presentation/pages/research_page.dart';
import '../../features/risk_analytics/presentation/pages/risk_analytics_page.dart';
import '../../features/settings/presentation/pages/settings_page.dart';
import '../../features/strategy_builder/presentation/pages/strategy_list_page.dart';
import '../widgets/app_shell.dart';

final appRouterProvider = Provider<GoRouter>((ref) {
  return GoRouter(
    initialLocation: '/',
    refreshListenable: _AuthStateListenable(ref),
    redirect: (context, state) {
      final authState = ref.read(authNotifierProvider);
      final isAuthenticated = authState is AuthAuthenticated;
      final publicPaths = [
        '/login',
        '/register',
        '/forgot-password',
        '/reset-password'
      ];
      final isGoingToPublicPage = publicPaths.contains(state.matchedLocation);

      if (!isAuthenticated && !isGoingToPublicPage) {
        return '/login';
      }
      if (isAuthenticated && isGoingToPublicPage) {
        return '/';
      }
      return null;
    },
    routes: [
      GoRoute(
        path: '/login',
        name: 'login',
        builder: (context, state) => const LoginPage(),
      ),
      GoRoute(
        path: '/register',
        name: 'register',
        builder: (context, state) => const RegisterPage(),
      ),
      GoRoute(
        path: '/forgot-password',
        name: 'forgot-password',
        builder: (context, state) => const ForgotPasswordPage(),
      ),
      GoRoute(
        path: '/reset-password',
        name: 'reset-password',
        builder: (context, state) =>
            ResetPasswordPage(resetToken: state.extra as String? ?? ''),
      ),
      StatefulShellRoute.indexedStack(
        builder: (context, state, navigationShell) {
          return AppShell(
            selectedIndex: navigationShell.currentIndex,
            onDestinationSelected: navigationShell.goBranch,
            child: navigationShell,
          );
        },
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/',
                name: 'dashboard',
                builder: (context, state) => const DashboardPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/watchlist',
                name: 'watchlist',
                builder: (context, state) => const WatchlistPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/portfolio',
                name: 'portfolio',
                builder: (context, state) => const PortfolioPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/quant',
                name: 'quant',
                builder: (context, state) => const OptionPricerPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/risk',
                name: 'risk',
                builder: (context, state) => const RiskAnalyticsPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/backtest',
                name: 'backtest',
                builder: (context, state) => const BacktestingPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/theory',
                name: 'theory',
                builder: (context, state) => const PortfolioTheoryPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/ml',
                name: 'ml',
                builder: (context, state) => const MlPredictionPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/economic-calendar',
                name: 'economic-calendar',
                builder: (context, state) => const EconomicCalendarPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/news',
                name: 'news',
                builder: (context, state) => const NewsPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/reports',
                name: 'reports',
                builder: (context, state) => const ReportsPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/strategy-builder',
                name: 'strategy-builder',
                builder: (context, state) => const StrategyListPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/factor-model',
                name: 'factor-model',
                builder: (context, state) => const FactorModelPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/research',
                name: 'research',
                builder: (context, state) => const ResearchPage(),
              ),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/settings',
                name: 'settings',
                builder: (context, state) => const SettingsPage(),
              ),
            ],
          ),
          // Branch ke-16 (index 15) -- appended di akhir supaya 15 index
          // existing di atas TIDAK berubah urutan (lihat AppSidebar).
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/markets',
                name: 'markets',
                builder: (context, state) => const MarketsPage(),
              ),
            ],
          ),
          // Branch ke-17 (index 16) -- SAMA pola dengan Markets di atas:
          // appended di akhir supaya index 0-15 existing TIDAK berubah
          // urutan (lihat AppSidebar).
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/event-backtest',
                name: 'event-backtest',
                builder: (context, state) => const EventDrivenBacktestPage(),
              ),
            ],
          ),
        ],
      ),
    ],
  );
});

class _AuthStateListenable extends ChangeNotifier {
  _AuthStateListenable(Ref ref) {
    ref.listen(authNotifierProvider, (previous, next) {
      notifyListeners();
    });
  }
}

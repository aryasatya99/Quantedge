"""
Unit Tests: ReturnSeriesService.align
"""

from datetime import date

from app.domain.services.return_series_service import ReturnSeriesService


class TestAlignment:
    def test_perfectly_aligned_series_keeps_all_observations(self):
        dates = [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]
        returns_a = [0.01, 0.02, -0.01]
        returns_b = [0.005, 0.015, -0.005]

        aligned_a, aligned_b = ReturnSeriesService.align(dates, returns_a, dates, returns_b)

        assert aligned_a == returns_a
        assert aligned_b == returns_b

    def test_partially_overlapping_series_keeps_only_common_dates(self):
        dates_a = [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]
        returns_a = [0.01, 0.02, 0.03]
        dates_b = [date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 4)]
        returns_b = [0.10, 0.20, 0.30]

        aligned_a, aligned_b = ReturnSeriesService.align(dates_a, returns_a, dates_b, returns_b)

        # Hanya 1/2 dan 1/3 yang overlap.
        assert aligned_a == [0.02, 0.03]
        assert aligned_b == [0.10, 0.20]

    def test_completely_non_overlapping_series_returns_empty(self):
        dates_a = [date(2026, 1, 1), date(2026, 1, 2)]
        returns_a = [0.01, 0.02]
        dates_b = [date(2026, 2, 1), date(2026, 2, 2)]
        returns_b = [0.10, 0.20]

        aligned_a, aligned_b = ReturnSeriesService.align(dates_a, returns_a, dates_b, returns_b)

        assert aligned_a == []
        assert aligned_b == []

    def test_result_is_sorted_ascending_by_date_even_if_input_is_not(self):
        dates_a = [date(2026, 1, 3), date(2026, 1, 1), date(2026, 1, 2)]
        returns_a = [0.03, 0.01, 0.02]
        dates_b = [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]
        returns_b = [0.10, 0.20, 0.30]

        aligned_a, aligned_b = ReturnSeriesService.align(dates_a, returns_a, dates_b, returns_b)

        assert aligned_a == [0.01, 0.02, 0.03]
        assert aligned_b == [0.10, 0.20, 0.30]

    def test_missing_dates_are_not_fabricated_as_zero(self):
        """Tanggal yang tidak overlap harus DIBUANG, bukan diisi 0 di kedua sisi."""
        dates_a = [date(2026, 1, 1), date(2026, 1, 2)]
        returns_a = [0.5, 0.6]
        dates_b = [date(2026, 1, 1)]
        returns_b = [0.1]

        aligned_a, aligned_b = ReturnSeriesService.align(dates_a, returns_a, dates_b, returns_b)

        assert aligned_a == [0.5]
        assert aligned_b == [0.1]
        assert 0.0 not in aligned_b


class TestAlignMany:
    def test_empty_series_list_returns_empty_matrix(self):
        assert ReturnSeriesService.align_many([]) == []

    def test_single_series_returns_one_column_matrix(self):
        dates = [date(2026, 1, 1), date(2026, 1, 2)]
        returns = [0.01, 0.02]

        matrix = ReturnSeriesService.align_many([(dates, returns)])

        assert matrix == [[0.01], [0.02]]

    def test_perfectly_aligned_three_symbols(self):
        dates = [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]
        a = [0.01, 0.02, 0.03]
        b = [0.10, 0.20, 0.30]
        c = [-0.01, -0.02, -0.03]

        matrix = ReturnSeriesService.align_many([(dates, a), (dates, b), (dates, c)])

        assert matrix == [
            [0.01, 0.10, -0.01],
            [0.02, 0.20, -0.02],
            [0.03, 0.30, -0.03],
        ]

    def test_partial_overlap_across_three_symbols_keeps_only_common_dates(self):
        dates_a = [date(2026, 1, 1), date(2026, 1, 2), date(2026, 1, 3)]
        returns_a = [0.01, 0.02, 0.03]
        dates_b = [date(2026, 1, 2), date(2026, 1, 3), date(2026, 1, 4)]
        returns_b = [0.10, 0.20, 0.30]
        dates_c = [date(2026, 1, 2), date(2026, 1, 3)]
        returns_c = [0.5, 0.6]

        matrix = ReturnSeriesService.align_many(
            [(dates_a, returns_a), (dates_b, returns_b), (dates_c, returns_c)]
        )

        # Hanya 1/2 dan 1/3 overlap di KETIGA symbol.
        assert matrix == [[0.02, 0.10, 0.5], [0.03, 0.20, 0.6]]

    def test_no_common_dates_across_symbols_returns_empty(self):
        dates_a = [date(2026, 1, 1)]
        dates_b = [date(2026, 2, 1)]

        matrix = ReturnSeriesService.align_many([(dates_a, [0.1]), (dates_b, [0.2])])

        assert matrix == []

    def test_column_order_matches_input_series_order(self):
        """Kolom returns_matrix HARUS sejajar dengan urutan symbol yang diminta caller."""
        dates = [date(2026, 1, 1)]

        matrix = ReturnSeriesService.align_many(
            [(dates, [1.0]), (dates, [2.0]), (dates, [3.0])]
        )

        assert matrix == [[1.0, 2.0, 3.0]]

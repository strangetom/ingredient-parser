from unittest.mock import patch

import pytest

from ingredient_parser.en._utils import (
    UREG,
    combine_quantities_split_by_and,
    convert_to_pint_unit,
    is_numeric,
    is_unit_synonym,
    pluralise_units,
    replace_string_range,
)


class TestUtils_pluralise_units:
    def test_single(self):
        """
        Each singular unit gets pluralised
        """
        assert pluralise_units("teaspoon", {}) == "teaspoons"
        assert pluralise_units("cup", {}) == "cups"
        assert pluralise_units("loaf", {}) == "loaves"
        assert pluralise_units("leaf", {}) == "leaves"
        assert pluralise_units("chunk", {}) == "chunks"
        assert pluralise_units("Box", {}) == "Boxes"
        assert pluralise_units("Wedge", {}) == "Wedges"

    def test_embedded(self):
        """
        The unit embedded in each sentence gets pluralised
        """
        assert (
            pluralise_units("2 tablespoon olive oil", {}) == "2 tablespoons olive oil"
        )
        assert (
            pluralise_units("3 cup (750 milliliter) milk", {})
            == "3 cups (750 milliliters) milk"
        )

    def test_custom_units(self):
        """
        Test custom units are pluralised correctly.
        """
        assert pluralise_units("blarg", {"blarg": "blargs"}) == "blargs"
        assert pluralise_units("Blarg", {"Blarg": "Blargs"}) == "Blargs"


class Test_convert_to_pint_unit:
    @pytest.mark.parametrize("unit", ["/", "g/", "+", "*"])
    def test_missing_operand_returns_literal_unit(self, unit):
        """An invalid unit expression must not abort ingredient parsing."""
        assert convert_to_pint_unit(unit) == unit

    def test_invalid_expression_preserves_original_spelling(self):
        """Retain the original unit when its normalised expression is invalid."""
        assert convert_to_pint_unit("G/") == "G/"

    def test_valid_compound_unit_still_converts(self):
        assert convert_to_pint_unit("g/ml") == UREG("gram/milliliter").units

    def test_empty_string(self):
        """
        Test an empty string is returned if input
        """
        assert convert_to_pint_unit("") == ""

    def test_simple_cases(self):
        """
        Test simple cases of units and plural variations are correctly
        matched to pint.Unit objects.
        This doesn't need to be comprehensive because we don't need to test
        pint works.
        """
        assert convert_to_pint_unit("g") == UREG("g").units
        assert convert_to_pint_unit("gram") == UREG("g").units
        assert convert_to_pint_unit("grams") == UREG("g").units
        assert convert_to_pint_unit("oz") == UREG("oz").units
        assert convert_to_pint_unit("ounce") == UREG("oz").units
        assert convert_to_pint_unit("ounces") == UREG("oz").units

    def test_modified_cases(self):
        """
        Test cases where we need to swap to unit to a version pint recognises
        """
        assert convert_to_pint_unit("fl oz") == UREG("fluid_ounce").units
        assert convert_to_pint_unit("fluid oz") == UREG("fluid_ounce").units
        assert convert_to_pint_unit("fl ounce") == UREG("fluid_ounce").units
        assert convert_to_pint_unit("fluid ounce") == UREG("fluid_ounce").units
        assert convert_to_pint_unit("Cl") == UREG("centiliter").units
        assert convert_to_pint_unit("G") == UREG("gram").units
        assert convert_to_pint_unit("Ml") == UREG("milliliter").units
        assert convert_to_pint_unit("Pt") == UREG("pint").units
        assert convert_to_pint_unit("Tb") == UREG("tablespoon").units
        assert convert_to_pint_unit("tb") == UREG("tablespoon").units
        assert convert_to_pint_unit("C") == UREG("cup").units
        assert convert_to_pint_unit("c") == UREG("cup").units
        assert convert_to_pint_unit("T") == UREG("tablespoon").units
        assert convert_to_pint_unit("t") == UREG("teaspoon").units
        assert convert_to_pint_unit("ts") == UREG("teaspoon").units
        assert convert_to_pint_unit("Ts") == UREG("tablespoon").units

    def test_alternative_pints(self):
        """
        Test that imperial pints are returned when imperial is requested.
        Test that australian pints are return when australian is requested.
        There's no such thing as a metric pint, so test that the default pint
        (i.e. US customary is returned.)
        """
        assert (
            convert_to_pint_unit("pint", volumetric_units_system="imperial")
            == UREG("imperial_pint").units
        )
        assert (
            convert_to_pint_unit("pint", volumetric_units_system="australian")
            == UREG("aus_pint").units
        )
        assert (
            convert_to_pint_unit("pint", volumetric_units_system="metric")
            == UREG("pint").units
        )

    def test_imperial_units(self):
        """
        Test that imperial units are returned where appropriate
        """
        assert (
            convert_to_pint_unit("fl oz", volumetric_units_system="imperial")
            == UREG("imperial_fluid_ounce").units
        )
        assert (
            convert_to_pint_unit("cup", volumetric_units_system="imperial")
            == UREG("imperial_cup").units
        )
        assert (
            convert_to_pint_unit("quart", volumetric_units_system="imperial")
            == UREG("imperial_quart").units
        )
        assert (
            convert_to_pint_unit("pint", volumetric_units_system="imperial")
            == UREG("imperial_pint").units
        )
        assert (
            convert_to_pint_unit("gallon", volumetric_units_system="imperial")
            == UREG("imperial_gallon").units
        )

    def test_metric_volumetric_units(self):
        """
        Test that metric volumetric units are returned where appropriate
        """
        assert (
            convert_to_pint_unit("cup", volumetric_units_system="metric")
            == UREG("metric_cup").units
        )
        assert (
            convert_to_pint_unit("tbsp", volumetric_units_system="metric")
            == UREG("metric_tbsp").units
        )
        assert (
            convert_to_pint_unit("teaspoon", volumetric_units_system="metric")
            == UREG("metric_teaspoon").units
        )
        assert (
            convert_to_pint_unit("can", volumetric_units_system="metric")
            == UREG("metric_can").units
        )

    def test_australian_units(self):
        """
        Test that australian tbsp is returned, and metric cup and tsp.
        """
        assert (
            convert_to_pint_unit("cup", volumetric_units_system="australian")
            == UREG("metric_cup").units
        )
        assert (
            convert_to_pint_unit("tbsp", volumetric_units_system="australian")
            == UREG("aus_tbsp").units
        )
        assert (
            convert_to_pint_unit("teaspoon", volumetric_units_system="australian")
            == UREG("metric_teaspoon").units
        )

    def test_japanese_units(self):
        """
        Test that japanese cup is returned, and metric tbsp and tsp.
        """
        assert (
            convert_to_pint_unit("cup", volumetric_units_system="japanese")
            == UREG("jp_cup").units
        )
        assert (
            convert_to_pint_unit("tbsp", volumetric_units_system="japanese")
            == UREG("metric_tbsp").units
        )
        assert (
            convert_to_pint_unit("teaspoon", volumetric_units_system="japanese")
            == UREG("metric_teaspoon").units
        )

    def test_unit_with_hypen(self):
        """
        Test that units containing hyphens always return string.
        This example isn't actually a unit, but can be mislabelled as one, so
        we need to check this case.
        """
        assert convert_to_pint_unit("medium-size") == "medium-size"

    def test_unit_with_quote(self):
        """
        Test that units containing quotes and apostrophes always return string.
        This example isn't actually a unit, but can be mislabelled as one, so
        we need to check this case.
        """
        assert convert_to_pint_unit('2"') == '2"'
        assert convert_to_pint_unit("2'") == "2'"

    def test_misinterpreted_units(self):
        """
        Test cases that pint would misinterpret as a different, incorrect unit
        """
        assert convert_to_pint_unit("pinch") == "pinch"
        # Plural
        assert convert_to_pint_unit("bars") == "bars"
        # Title case
        assert convert_to_pint_unit("Tin") == "Tin"
        # Title case + plural
        assert convert_to_pint_unit("Links") == "Links"
        assert convert_to_pint_unit("shake") == "shake"

    def test_upper_case_units(self):
        """
        Test cases where the unit is provided in all caps.
        """
        assert convert_to_pint_unit("TSP") == UREG("teaspoon")
        assert convert_to_pint_unit("TB") == UREG("tablespoon")
        assert convert_to_pint_unit("CUP") == UREG("cup")
        # Misinterpreted unit
        assert convert_to_pint_unit("PINCH") == "PINCH"
        # Not a recognised pint unit
        assert convert_to_pint_unit("CASK") == "CASK"

    def test_mixed_case_units(self):
        """
        Test cases where the unit contains mixed case letters.
        """
        assert convert_to_pint_unit("Cup") == UREG("cup")
        assert convert_to_pint_unit("Cup", volumetric_units_system="metric") == UREG(
            "metric_cup"
        )

    def test_unrelated_registry_errors_are_not_suppressed(self):
        """
        Test that exceptions other than those explicitly caught are still raised.
        """
        # Clear cache so that we actually run the convert_to_pint_unit function code
        # and aren't just returning a previously cached value.
        convert_to_pint_unit.cache_clear()
        with patch("ingredient_parser.en._utils.UREG") as registry:
            registry.side_effect = RuntimeError("Registry failure")

            with pytest.raises(RuntimeError, match="Registry failure"):
                convert_to_pint_unit("g")


class Testcombine_quantities_split_by_and:
    def test_half(self):
        """
        "1 and 1/2" is replaced by 1#1$2
        """
        input_sentence = "1 and 1/2 tsp salt"
        assert combine_quantities_split_by_and(input_sentence) == "1#1$2 tsp salt"

    def test_quarter(self):
        """
        "1 and 1/4" is replaced by 1#1$4
        """
        input_sentence = "1 and 1/4 tsp salt"
        assert combine_quantities_split_by_and(input_sentence) == "1#1$4 tsp salt"

    def test_three_quarters(self):
        """
        "1 and 3/4" is replaced by 1#3$4
        """
        input_sentence = "1 and 3/4 tsp salt"
        assert combine_quantities_split_by_and(input_sentence) == "1#3$4 tsp salt"

    def test_third(self):
        """
        "1 and 1/3" is replaced by 1#1$3
        """
        input_sentence = "1 and 1/3 tsp salt"
        assert combine_quantities_split_by_and(input_sentence) == "1#1$3 tsp salt"


class Test_replace_string_range:
    def test_integers(self):
        """
        Test range with format <num> or <num> where <num> are integers
        """
        input_sentence = "4 9 or 10 inch flour tortillas"
        assert replace_string_range(input_sentence) == "4 9-10 inch flour tortillas"

    def test_decimals(self):
        """
        Test range with format <num> or <num> where <num> are decimals
        """
        input_sentence = "1 15.5 or 16 ounce can black beans"
        assert replace_string_range(input_sentence) == "1 15.5-16 ounce can black beans"

    def test_decimals_less_than_one(self):
        """
        Test range with format <num> or <num> where <num> are decimals
        """
        input_sentence = "0.5 to 0.75 teaspoon hot Hungarian paprika"
        assert (
            replace_string_range(input_sentence)
            == "0.5-0.75 teaspoon hot Hungarian paprika"
        )

    def test_hyphens(self):
        """
        Test range where the numbers are followed by hyphens
        """
        input_sentence = "1 6- or 7-ounce can of wild salmon"
        assert replace_string_range(input_sentence) == "1 6-7-ounce can of wild salmon"

    def test_hyphens_with_spaces(self):
        """
        Test range where the numbers are followed by hyphens, where the hyphens are
        surrounded by spaces.
        """
        input_sentence = "1 6 - or 7 - ounce can of wild salmon"
        assert (
            replace_string_range(input_sentence) == "1 6-7 - ounce can of wild salmon"
        )

    def test_first_starts_with_zero(self):
        """
        Test (false) range where the first of the numbers starts with 0
        """
        input_sentence = "Type 00 or 1 flour"
        assert replace_string_range(input_sentence) == "Type 00 or 1 flour"

    def test_second_starts_with_zero(self):
        """
        Test (false) range where the second of the numbers starts with 0
        """
        input_sentence = "Type 1 or 00 flour"
        assert replace_string_range(input_sentence) == "Type 1 or 00 flour"


class Test_is_unit_synonym:
    def test_singular(self):
        assert is_unit_synonym("oz", "ounce")

    def test_plural_singular(self):
        assert is_unit_synonym("cups", "c")

    def test_plural(self):
        assert is_unit_synonym("lbs", "pounds")

    def test_not_synonym(self):
        assert not is_unit_synonym("kg", "gram")


class TestPreProcessor_is_numeric:
    def test_integer(self):
        """
        "1" is numeric
        """
        assert is_numeric("1")

    def test_negative_integer(self):
        """
        "-5" is numeric
        """
        assert is_numeric("-5")

    def test_decimal(self):
        """
        "2.667" is numeric
        """
        assert is_numeric("2.667")

    def test_integer_range(self):
        """
        "1-2" is numeric
        """
        assert is_numeric("1-2")

    def test_decimal_range(self):
        """
        "3.5-5.5" is numeric
        """
        assert is_numeric("3.5-5.5")

    def test_mixed_range(self):
        """
        "1-1.5" is numeric
        """
        assert is_numeric("1-1.5")

    def test_fraction(self):
        """
        "#1$2" is numeric
        """
        assert is_numeric("#1$2")

    def test_fraction_range(self):
        """
        "#1$2-1#1$2" is not numeric
        """
        assert is_numeric("#1$2-1#1$2")

    def test_false(self):
        """
        "1/2" is not numeric
        """
        assert not is_numeric("1/2")

    def test_false_range(self):
        """
        "red-wine" is not numeric
        """
        assert not is_numeric("red-wine")

    def test_dozen(self):
        """
        "dozen" is numeric
        """
        assert is_numeric("dozen")

    def test_quart(self):
        """
        "one-quarter" is numeric
        """
        assert is_numeric("one-quarter")

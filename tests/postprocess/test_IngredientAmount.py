from fractions import Fraction

import pytest

from ingredient_parser.dataclasses import UnitSystem
from ingredient_parser.en._utils import UREG, ingredient_amount_factory


class TestPostProcessor_IngredientAmount:
    def test_float_quantity(self):
        """
        Test that the string quantity is correctly converted to a float
        and that quantity_max is set to the same value
        """
        amount = ingredient_amount_factory(
            quantity="25",
            unit="g",
            text="25 g",
            confidence=0,
            starting_index=0,
        )

        assert amount.quantity == 25
        assert amount.quantity_max == 25
        assert amount.unit_system == UnitSystem.METRIC

    def test_range_quantity(self):
        """
        Test that the string quantity is correctly identified as a range
        and that quantity and quantity_max are set correctly, and the RANGE
        flag is also set.
        """
        amount = ingredient_amount_factory(
            quantity="25-30",
            unit="g",
            text="25 g",
            confidence=0,
            starting_index=0,
        )

        assert amount.quantity == 25
        assert amount.quantity_max == 30
        assert amount.RANGE
        assert amount.unit_system == UnitSystem.METRIC

    def test_multiplier_quantity(self):
        """
        Test the string quantity is correctly identified as a multiplier and
        that the quantity and quantity_max field as set the same value, and the
        MULTIPLIER flag is also set.
        """
        amount = ingredient_amount_factory(
            quantity="1x", unit="can", text="1x can", confidence=0, starting_index=0
        )

        assert amount.quantity == 1
        assert amount.quantity_max == 1
        assert amount.MULTIPLIER
        assert amount.unit_system == UnitSystem.OTHER

    def test_pluralisation_string_unit(self):
        """
        Test that the unit in the string in the unit and text fields
        are pluralised correctly.
        """
        amount = ingredient_amount_factory(
            quantity="2", unit="wheel", text="2 wheel", confidence=0, starting_index=0
        )

        assert amount.unit == "wheels"
        assert amount.text == "2 wheels"
        assert amount.unit_system == UnitSystem.OTHER

    def test_pluralisation_pint_unit(self):
        """
        Test that the unit in the string in the text field is pluralised correctly.
        """
        amount = ingredient_amount_factory(
            quantity="200",
            unit="gram",
            text="200 gram",
            confidence=0,
            starting_index=0,
        )

        assert amount.unit == UREG("gram").units
        assert amount.text == "200 grams"
        assert amount.unit_system == UnitSystem.METRIC

    def test_fraction_range_quantity(self):
        """
        Test that the string quantity is correctly identified as a range
        and that quantity and quantity_max are set correctly, and the RANGE
        flag is also set.
        """
        amount = ingredient_amount_factory(
            quantity="#1$4-#1$2",
            unit="tsp",
            text="1/4-1/2 tsp",
            confidence=0,
            starting_index=0,
        )

        assert amount.quantity == 0.25
        assert amount.quantity_max == 0.5
        assert amount.text == "1/4-1/2 tsps"
        assert amount.RANGE
        assert amount.unit_system == UnitSystem.US_CUSTOMARY

    def test_no_unit(self):
        """
        Test that the unit_system when there is not unit is NONE.
        """
        amount = ingredient_amount_factory(
            quantity="2",
            unit="",
            text="2",
            confidence=0,
            starting_index=0,
        )

        assert amount.quantity == 2
        assert amount.quantity_max == 2
        assert amount.unit == ""
        assert amount.text == "2"
        assert amount.unit_system == UnitSystem.NONE


class Test_IngredientAmountVolumetricUnitSystem:
    def test_metric_volumentric_measurements(self):
        """
        Test that tbsp is interpreted as a metric tablespoon when volumetric_unit_system
        is set to "metric".
        """
        amount = ingredient_amount_factory(
            quantity="1",
            unit="tbsp",
            text="1 tbsp",
            confidence=0,
            starting_index=0,
            volumetric_units_system="metric",
        )

        assert amount.unit_system == UnitSystem.METRIC
        assert amount.unit == UREG("metric_tablespoon")

    def test_imperial_volumentric_measurements(self):
        """
        Test that pint is interpreted as a imperial pint when volumetric_unit_system
        is set to "imperial".
        """
        amount = ingredient_amount_factory(
            quantity="1",
            unit="pint",
            text="1 pint",
            confidence=0,
            starting_index=0,
            volumetric_units_system="imperial",
        )

        assert amount.unit_system == UnitSystem.IMPERIAL
        assert amount.unit == UREG("imperial_pint")

    def test_japanese_volumentric_measurements(self):
        """
        Test that cup is interpreted as japanese cup when volumetric_unit_system
        is set to "japanese".
        """
        amount = ingredient_amount_factory(
            quantity="1",
            unit="cup",
            text="1 cup",
            confidence=0,
            starting_index=0,
            volumetric_units_system="japanese",
        )

        assert amount.unit_system == UnitSystem.JAPANESE
        assert amount.unit == UREG("jp_cup")

    def test_australian_volumentric_measurements(self):
        """
        Test that pint is interpreted as a australian pint when volumetric_unit_system
        is set to "australian".
        """
        amount = ingredient_amount_factory(
            quantity="1",
            unit="pint",
            text="1 pint",
            confidence=0,
            starting_index=0,
            volumetric_units_system="australian",
        )

        assert amount.unit_system == UnitSystem.AUSTRALIAN
        assert amount.unit == UREG("aus_pint")


class Test_IngredientAmount_convert_to:
    def test_convert(self):
        """
        Test that 1.2 kg is convert to 1,200 g
        """
        amount = ingredient_amount_factory(
            quantity="1.2",
            unit="kg",
            text="1.2 kg",
            confidence=0,
            starting_index=0,
        )

        converted = amount.convert_to("g")

        assert converted.quantity == 1000 * amount.quantity
        assert converted.quantity_max == 1000 * amount.quantity_max
        assert converted.unit == UREG("gram").units
        assert converted.text == "1200 grams"
        assert converted.unit_system == UnitSystem.METRIC

    def test_convert_metric_to_us_customary(self):
        """
        Test that 500 ml is converted to ... cups
        """
        amount = ingredient_amount_factory(
            quantity="500",
            unit="ml",
            text="500 ml",
            confidence=0,
            starting_index=0,
        )

        converted = amount.convert_to("cup")

        assert converted.quantity == Fraction(4226752837730377, 2000000000000000)
        assert converted.quantity_max == Fraction(4226752837730377, 2000000000000000)
        assert converted.unit == UREG("cup").units
        assert converted.text == "2.11338 cups"
        assert converted.unit_system == UnitSystem.US_CUSTOMARY

    def test_convert_metric_to_imperial(self):
        """
        Test that 500 ml is converted to ... cups
        """
        amount = ingredient_amount_factory(
            quantity="500",
            unit="ml",
            text="500 ml",
            confidence=0,
            starting_index=0,
        )

        converted = amount.convert_to("imperial_cup")

        assert converted.quantity == Fraction(879876993196351, 500000000000000)
        assert converted.quantity_max == Fraction(879876993196351, 500000000000000)
        assert converted.unit == UREG("imperial_cup").units
        assert converted.text == "1.75975 cups"
        assert converted.unit_system == UnitSystem.IMPERIAL

    def test_string_unit(self):
        """
        Test that TypeError is raised when unit is a string
        """
        amount = ingredient_amount_factory(
            quantity="1",
            unit="wheel",
            text="1 wheel",
            confidence=0,
            starting_index=0,
        )

        with pytest.raises(TypeError):
            _ = amount.convert_to("ml")

    def test_string_quantity(self):
        """
        Test that TypeError is raised when quantity is a string
        """
        amount = ingredient_amount_factory(
            quantity="dozen",
            unit="ml",
            text="dozen ml",
            confidence=0,
            starting_index=0,
        )

        with pytest.raises(TypeError):
            _ = amount.convert_to("ml")

    def test_range(self):
        """
        Test that the a range in kg is correctly converted to a range in grams,
        including updating the text.
        """
        amount = ingredient_amount_factory(
            quantity="1-2", unit="kg", text="1-2 kg", confidence=0, starting_index=0
        )

        converted = amount.convert_to("g")

        assert converted.quantity == Fraction(1000, 1)
        assert converted.quantity_max == Fraction(2000, 1)
        assert converted.unit == UREG("gram").units
        assert converted.text == "1000-2000 grams"
        assert converted.unit_system == UnitSystem.METRIC

    def test_range_with_fraction(self):
        """
        Test that the a range in kg is correctly converted to a range in grams,
        including updating the text.
        """
        amount = ingredient_amount_factory(
            quantity="1-1#1$2",
            unit="kg",
            text="1-1½ kg",
            confidence=0,
            starting_index=0,
        )

        converted = amount.convert_to("g")

        assert converted.quantity == Fraction(1000, 1)
        assert converted.quantity_max == Fraction(1500, 1)
        assert converted.unit == UREG("gram").units
        assert converted.text == "1000-1500 grams"
        assert converted.unit_system == UnitSystem.METRIC

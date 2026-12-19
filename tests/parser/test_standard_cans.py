import pint

from ingredient_parser import UREG, parse_ingredient


class Test_standard_cans:
    def test_standard_cans_enabled(self):
        """
        Test that the unit "can" is returned as a pint.Unit when standard_cans=True.
        """
        sentence = "1 can baked beans"
        parsed = parse_ingredient(sentence, standard_cans=True)
        assert isinstance(parsed.amount[0].unit, pint.Unit)
        assert parsed.amount[0].text == "1 can"

    def test_standard_cans_disabled(self):
        """
        Test that the unit "can" is returned as a string when standard_cans=False.
        """
        sentence = "1 can baked beans"
        parsed = parse_ingredient(sentence, standard_cans=False)
        assert isinstance(parsed.amount[0].unit, str)
        assert parsed.amount[0].text == "1 can"

    def test_standard_cans_disabled_string_units(self):
        """
        Test that the unit "can" is returned as a string when standard_cans=False.
        """
        sentence = "1 can baked beans"
        parsed = parse_ingredient(sentence, string_units=True)
        assert isinstance(parsed.amount[0].unit, str)
        assert parsed.amount[0].text == "1 can"

    def test_metric_can(self):
        """
        Test that the unit "can" is returned as a metric_can when the volumetric units
        system is set to "metric".
        """
        sentence = "2 cans baked beans"
        parsed = parse_ingredient(sentence, volumetric_units_system="metric")
        assert parsed.amount[0].unit == UREG("metric_can")
        assert parsed.amount[0].text == "2 cans"

    def test_number_one_can(self):
        """
        Test that the text field of the IngredientAmount contains a sensible
        representation of the can size.
        """
        sentence = "2 #1 cans baked beans"
        parsed = parse_ingredient(sentence)
        assert parsed.amount[0].unit == UREG("number_one_can")
        assert parsed.amount[0].text == "2 No. 1 cans"

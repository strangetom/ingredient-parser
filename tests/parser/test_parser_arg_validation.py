import pytest

from ingredient_parser import (
    inspect_parser,
    parse_ingredient,
    parse_multiple_ingredients,
)


class TestParserArgumentValidation:
    def test_unsupported_language(self):
        """
        Test that a ValueError is raised when an unsupported language is specified
        """
        with pytest.raises(ValueError, match="Unsupported language"):
            _ = parse_ingredient("1 apple", lang="es")

    def test_imperial_units_warning(self):
        """
        Test that a DeprecationWarning is raised when imperial_units argument is
        specified.
        """
        with pytest.warns(
            DeprecationWarning, match="imperial_units=True argument is deprecated."
        ):
            _ = parse_ingredient("1 apple", imperial_units=True)

    def test_unsupported_volumetric_units_system(self):
        """
        Test that a ValueError is raised when an unsupported volumetric units system is
        specified.
        """
        with pytest.raises(ValueError, match="Unsupported volumetric_units_system"):
            _ = parse_ingredient("1 apple", volumetric_units_system="uk")

    @pytest.mark.parametrize("sentence", ["", " ", "\n", "\t", "\xa0", " \n\t "])
    def test_empty_or_whitespace_sentence(self, sentence):
        """
        Test that a ValueError is raised when the sentence is empty or only whitespace.
        """
        with pytest.raises(ValueError, match="Cannot parse an empty string"):
            _ = parse_ingredient(sentence)

        with pytest.raises(ValueError, match="Cannot parse an empty string"):
            _ = inspect_parser(sentence)

    def test_multiple_ingredients_blank_line(self):
        """
        Test that a ValueError is raised by parse_multiple_ingredients when one of the
        sentences is only whitespace.
        """
        with pytest.raises(ValueError, match="Cannot parse an empty string"):
            _ = parse_multiple_ingredients(["1 apple", "  ", "2 pears"])

    @pytest.mark.parametrize("sentence", ["($0.20)", "&nbsp;", "($0.20) ($1.00)"])
    def test_empty_after_normalisation(self, sentence):
        """
        Test that a ValueError is raised when the sentence has no tokens after
        normalisation.
        """
        with pytest.raises(ValueError, match="no tokens after normalisation"):
            _ = parse_ingredient(sentence)

        with pytest.raises(ValueError, match="no tokens after normalisation"):
            _ = inspect_parser(sentence)

    def test_ordinary_sentence_unaffected(self):
        """
        Test that ordinary sentences, including ones with a price annotation, parse.
        """
        assert parse_ingredient("1 apple ($0.20)").name[0].text == "apple"

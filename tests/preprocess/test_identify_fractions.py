import pytest

from ingredient_parser.en import PreProcessor


@pytest.fixture
def p():
    """Define an empty PreProcessor object to use for testing the PreProcessor
    class methods.
    """
    return PreProcessor(".", custom_units={})


class TestPreProcessor_identify_fractions:
    def test_less_than_one(self, p):
        """
        The fake fraction 1/2 is replaced with #1$2.
        """
        input_sentence = "1/2 cup sugar"
        assert p._identify_fractions(input_sentence) == "#1$2 cup sugar"

    def test_greater_than_one(self, p):
        """
        The fake fraction 3 1/3 is replaced with 3#1$3.
        """
        input_sentence = "1 pound melted butter, about 3 1/3 cups"
        assert (
            p._identify_fractions(input_sentence)
            == "1 pound melted butter, about 3#1$3 cups"
        )

    def test_no_fraction(self, p):
        """
        There is no fake fraction in the input.
        """
        input_sentence = "pinch of salt"
        assert p._identify_fractions(input_sentence) == input_sentence

    def test_leading_space(self, p):
        """
        The fake fraction 1/2 is replaced with #1$2.
        The input sentence starts with a space.
        """
        input_sentence = " 1/2 cup sugar"
        assert p._identify_fractions(input_sentence) == " #1$2 cup sugar"

    def test_vulgar_fraction(self, p):
        """
        The unicode vulgar fraction (using FRACTION SLASH (U+2044)) is replaced
        with #1$2.
        """
        input_sentence = "1⁄2 x 20g pack fresh thyme, leaves only"
        assert (
            p._identify_fractions(input_sentence)
            == "#1$2 x 20g pack fresh thyme, leaves only"
        )

    def test_multiple_fractions(self, p):
        """
        The integer and fraction in the prep instructions are not combined.
        """
        input_sentence = "1/2 baguette, cut diagonally into about 1/4-inch slices"
        assert (
            p._identify_fractions(input_sentence)
            == "#1$2 baguette, cut diagonally into about #1$4-inch slices"
        )

    def test_percentage_ratio_lean_grade_beef(self, p):
        """
        Lean-to-fat ratios like 80/20 sum to 100 and are not fractions; the
        slash should be left alone so downstream tokenization splits the ratio
        into its constituent tokens (e.g. ['80', '/', '20']).
        """
        input_sentence = "1 lb 80/20 ground beef"
        assert p._identify_fractions(input_sentence) == "1 lb 80/20 ground beef"

    def test_percentage_ratio_lean_grade_turkey(self, p):
        """
        93/7 (sum=100) is a turkey lean grade, not a fraction.
        """
        input_sentence = "1 lb 93/7 ground turkey"
        assert p._identify_fractions(input_sentence) == "1 lb 93/7 ground turkey"

    def test_percentage_ratio_50_50(self, p):
        """
        Boundary case: 50/50 sums to 100 and is a ratio (e.g. 50/50 blend), not
        the fraction 1.
        """
        input_sentence = "1 lb 50/50 ground beef"
        assert p._identify_fractions(input_sentence) == "1 lb 50/50 ground beef"

    def test_percentage_ratio_99_1(self, p):
        """
        99/1 (sum=100, white-meat-only ground turkey) is a ratio, not a fraction.
        """
        input_sentence = "1 lb 99/1 ground turkey"
        assert p._identify_fractions(input_sentence) == "1 lb 99/1 ground turkey"

    def test_compound_no_space_keeps_fraction_form(self, p):
        """
        Mixed fractions written without a space (e.g. '11/2 teaspoons' meaning
        '1 1/2 teaspoons') don't sum to 100 and are kept as `#X$Y` form to
        match existing corpus behaviour. This is the regression-guard against
        a simpler discriminator (n <= d) that would have broken these rows.
        """
        input_sentence = "11/2 teaspoons sea salt"
        assert p._identify_fractions(input_sentence) == "#11$2 teaspoons sea salt"

    def test_compound_no_space_thirteen_quarters(self, p):
        """
        '13/4 oz' (n+d=17) keeps its `#X$Y` form.
        """
        input_sentence = "50g/13/4oz unsalted butter, cubed"
        assert (
            p._identify_fractions(input_sentence)
            == "50g/#13$4oz unsalted butter, cubed"
        )

    def test_one_over_ninety_nine_documented_edge_case(self, p):
        """
        1/99 sums to 100 and is bypassed under the n+d==100 rule. This trades
        off the rare improper-true-fraction case in favour of catching all
        observed lean-grade ratios; no corpus row uses 1/99 as a true fraction.
        Asserting current behaviour so the trade-off is captured rather than
        implicit.
        """
        input_sentence = "1/99 cup of vinegar"
        assert p._identify_fractions(input_sentence) == "1/99 cup of vinegar"

    def test_ratio_adjacent_to_word_no_space(self, p):
        """
        '80/20ground' (no space between ratio and following word) is still
        matched by the regex and bypassed cleanly.
        """
        input_sentence = "80/20ground beef"
        assert p._identify_fractions(input_sentence) == "80/20ground beef"

    def test_two_digit_denominator_small_numerator(self, p):
        """
        '1/16 inch' has a two-digit denominator. Sums to 17, so it stays a
        fraction. Regression-guard against any future refactor that mistakenly
        rejects fractions with multi-digit denominators.
        """
        input_sentence = "1/16 inch slices"
        assert p._identify_fractions(input_sentence) == "#1$16 inch slices"

    def test_two_digit_denominator_close_to_one(self, p):
        """
        '15/16 inch' has a two-digit denominator and a numerator close to it
        (proper fraction, value just under 1). Sums to 31, so it stays a
        fraction. Regression-guard against any future refactor that narrowed
        the discriminator.
        """
        input_sentence = "15/16 inch thick"
        assert p._identify_fractions(input_sentence) == "#15$16 inch thick"

    def test_fraction_inch_thick_slice(self, p):
        """
        Test that the integer (1) and fraction (1/4) are not joined together.
        This is because the integer is 1, the joined word starts with a length and the
        next word (slice) is a singular unit.
        """
        input_sentence = "1 1/4-inch-thick slice white bread"
        assert (
            p._identify_fractions(input_sentence)
            == "1 #1$4-inch-thick slice white bread"
        )

    def test_fraction_inch_thick_slices(self, p):
        """
        Test that the integer (2) and fraction (1/4) are not joined together.
        This is because the integer > 1 and the next word (slices) is a plural unit.
        """
        input_sentence = "2 1/4-inch-thick slices white bread"
        assert (
            p._identify_fractions(input_sentence)
            == "2 #1$4-inch-thick slices white bread"
        )

    def test_inch_piece_symbol(self, p):
        """
        Test that the integer (1) and fraction (1/2) are not joined together.
        This is because the integer is 1, the joined word starts with a length (") and
        the next word (piece) is a singular unit.
        """
        input_sentence = '1 1/2" piece ginger, peeled'
        assert p._identify_fractions(input_sentence) == '1 #1$2" piece ginger, peeled'

    def test_inch_piece_word(self, p):
        """
        Test that the integer (1) and fraction (1/2) are not joined together.
        This is because the integer is 1, the joined word starts with a length and the
        next word (piece) is a singular unit.
        """
        input_sentence = "1 1/2-inch piece ginger, peeled"
        assert (
            p._identify_fractions(input_sentence) == "1 #1$2-inch piece ginger, peeled"
        )

    def test_fraction_cubes(self, p):
        """
        Test that the integer (10) and fraction (1/2) are not joined together.
        This is because the integer > 1 and the next word (cubes) is a plural unit.
        """
        input_sentence = "10 1/2-inch cubes nicely melting cheese"
        assert (
            p._identify_fractions(input_sentence)
            == "10 #1$2-inch cubes nicely melting cheese"
        )

    def test_fraction_joined_unit(self, p):
        """
        Test that the integer (1) and fraction (1/4) are not joined together.
        This is because the the integer is 1, the joined word (ounce) is a singular
        unit and the next word (packages) is a singular unit.
        """
        input_sentence = "1 1/4-ounce envelope gelatin"
        assert p._identify_fractions(input_sentence) == "1 #1$4-ounce envelope gelatin"

    def test_fraction_joined_unit_plural(self, p):
        """
        Test that the integer (2) and fraction (1/3) are not joined together.
        This is because the the integer > 1 and the next word (packages) is a plural
        unit.
        """
        input_sentence = "2 1/3-ounce packages active dry yeast"
        assert (
            p._identify_fractions(input_sentence)
            == "2 #1$3-ounce packages active dry yeast"
        )

    def test_multiple_leading_integers(self, p):
        """
        Test that the integer (13) and fraction (3/4) are joined together.
        This is because there is an additional leading integer (2) in front of 13.
        """
        input_sentence = "2 13 3/4-ounce cans artichoke hearts"
        assert (
            p._identify_fractions(input_sentence)
            == "2 13#3$4-ounce cans artichoke hearts"
        )

    def test_fluid_ounce(self, p):
        """
        Test that the integer (3) and fraction (1/2) are joined together.
        This is because the joined word (fl) and next word (oz) together make "fl oz".
        """
        input_sentence = "3 1/2fl oz champagne"
        assert p._identify_fractions(input_sentence) == "3#1$2fl oz champagne"

    def test_replaced_unicode_fraction_without_integer(self, p):
        """
        Test that the ASCII unit separator (\u001f) is not present in the output.
        """
        # Original sentence would have been "½ cup water"
        input_sentence = "\u001f1/2 cup water"
        assert p._identify_fractions(input_sentence) == " #1$2 cup water"

    def test_replaced_unicode_fraction_with_integer(self, p):
        """
        Test that the ASCII unit separator (\u001f) is not present in the output and
        the integer (5) and fraction (1/2) are joined.
        This is because the presence of the unit separator indicates that the fraction
        was originally a Unicode fraction joined to the integer.
        """
        # Original sentence would have been "5½ cups water"
        input_sentence = "5\u001f1/2 cups water"
        assert p._identify_fractions(input_sentence) == "5#1$2 cups water"

    def test_fraction_range(self, p):
        """
        Test that the two fractions (1/4, 1/2) are converted to #1$4 and #1$2
        respectively.
        """
        input_sentence = "5 stalks of celery, cut into 1⁄4-to 1⁄2-inch- thick slices"
        assert (
            p._identify_fractions(input_sentence)
            == "5 stalks of celery, cut into #1$4-to #1$2-inch- thick slices"
        )

    def test_alternate_quantities_without_separation(self, p):
        """
        Test that the fraction (1/4) is converted to the intermediate form and a space
        is inserted before it.
        """
        # Original sentence would have been "15g¼oz flour"
        input_sentence = "15g\u001f1/4oz flour"
        assert p._identify_fractions(input_sentence) == "15g #1$4oz flour"

    def test_alternate_quantities_without_separation_with_integer(self, p):
        """
        Test that the integer (1) and fraction (1/4) are joined together.
        This is because the presence of the unit separator indicates that the fraction
        was originally a Unicode fraction joined to the integer.
        """
        # Original sentence would have been "75g1¼oz flour"
        input_sentence = "75g1\u001f1/4oz flour"
        assert p._identify_fractions(input_sentence) == "75g1#1$4oz flour"

    def test(self, p):
        """
        Test that the integer (4) and fraction (1/2) are not joined together.
        This is because the integer > 1 and next word (slices) is a plural unit.
        """
        # Original sentence would have been '4 ½"-thick slices country-style bread'
        input_sentence = '4 \u001f1/2"-thick slices country-style bread'
        assert (
            p._identify_fractions(input_sentence)
            == '4 #1$2"-thick slices country-style bread'
        )

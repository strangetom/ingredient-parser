#!/usr/bin/env python3

import logging
import re
import string
import unicodedata
from html import unescape
from itertools import chain

from ..dataclasses import Token, TokenFeatures
from ._ambiguity import Disambiguator
from ._constants import (
    ASCII_SHAPE_TABLE,
    BREAKS,
    CLOSE_BRACKET,
    DIMENSIONS,
    FLATTENED_UNITS_LIST,
    LENGTH_UNITS,
    OPEN_BRACKET,
    OR_TOKENS,
    SIZES,
    STRING_NUMBERS,
    UNICODE_FRACTIONS_TO_TEXT,
    UNITS,
)
from ._regex import (
    CAN_NUMBER_PATTERN,
    CURRENCY_PATTERN,
    DUPE_UNIT_RANGES_PATTERN,
    EXPANDED_RANGE,
    FRACTION_PARTS_PATTERN,
    HYPHEN_SPLIT_NAME_PATTERN,
    INCH_SIZE_PATTERN,
    NUMBER_CAN_PATTERN,
    QUANTITY_UNITS_PATTERN,
    QUANTITY_X_PATTERN,
    STRING_QUANTITY_HYPHEN_PATTERN,
    UNICODE_FRACTION_PATTERN,
    UNITS_HYPHEN_QUANTITY_PATTERN,
    UNITS_QUANTITY_PATTERN,
    UNITS_WITH_TRAILING_PERIOD,
    WORD_SHAPE_RUN_PATTERN,
)
from ._structure_features import SentenceStructureFeatures
from ._tokenize import tokenize
from ._utils import (
    combine_quantities_split_by_and,
    is_numeric,
    is_unit_synonym,
    pos_tag,
    replace_string_range,
    stem,
)

logger = logging.getLogger("ingredient-parser.preprocess")

CONSECUTIVE_SPACES = re.compile(r"\s+")
PUNCTUATION = frozenset(string.punctuation) | {"--"}

# Type alias for dict of token features.
FeatureDict = dict[str, str | bool]


# Define features to include for current token from context tokens.
# These are only included if the token has the feature.
CONTEXT_FEATURES = frozenset(
    [
        "after_sentence_split",
        "dimensional_phrase",
        "ends_with_inch_symbol",
        "example_phrase",
        "is_after_plus",
        "is_dimension",
        "is_in_parens",
        "is_length_unit",
        "is_punc",
        "is_size",
        "is_unit",
        "mip_clause",
        "mip_end",
        "mip_start",
        "number_type",
        "pos",
        "stem",
        "within_mip",
        "word_shape",
    ]
)
# Define a subset of CONTEXT_FEATURES that will only apply to a limited context i.e.
# token immediately either side of the current token.
LIMITED_CONTEXT_FEATURES = frozenset(
    [
        "word_shape",
    ]
)
# Define the size of the context window and the prefixes to apply to the features from
# the context tokens.
_CONTEXT_TOKEN_PREFIXES = {
    -3: "prev3_",
    -2: "prev2_",
    -1: "prev_",
    1: "next_",
    2: "next2_",
    3: "next3_",
}

# Pre-compute tuple of (offset, prefix, feature name with prefix) for all context
# features and offsets.
# This is mainly to avoid having to calculate prefix+feature for every context feature
# for every sentence.
CONTEXT_FEATURE_OFFSETS = tuple(
    (offset, prefix, {feature: prefix + feature for feature in CONTEXT_FEATURES})
    for offset, prefix in _CONTEXT_TOKEN_PREFIXES.items()
)


# Create a frozenset of singular units from the UNTIS constant for quicker lookups when
# calculating the _is_unit features.
_DEFAULT_SINGULAR_UNITS = frozenset(UNITS.values())


class PreProcessor:
    """Recipe ingredient sentence PreProcessor class.

    Performs the necessary preprocessing on a sentence to generate the features
    required for the ingredient parser model.

    Each input sentence goes through a cleaning process to tidy up the input into a
    standardised form.

    Notes
    -----
    The cleaning steps are as follows:
        1.  Unescape HTML
        2.  Remove price annotations
        3.  Replace en and em dashes with hyphens
        4.  Replace unicode fractions with ASCII versions
        5.  Combine quantities split by 'and' (e.g. 1 and 1/2)
        6.  Identify fractions and convert to intermediate format
        7.  Split joined quantity and units
        8.  Remove trailing period from units
        9.  Replace string ranges
        10. Replace ranges involved duplicated units
        11. Merge quantity with following 'x'
        12. Collapse ranges into single token
        13. Expand hyphen split names into full names

    Following the cleaning of the input sentence, it is tokenized into a list of tokens.

    Each token is one of the following

    * A word, including most punctuation marks
    * Opening or closing parentheses, braces, brackets; comma; speech marks

    The features for each token are computed on demand using the ``sentence_features``
    method, which returns a list of dictionaries.
    Each dictionary is the feature set for each token.

    The sentence features can then be passed to the CRF model which will generate the
    parsed output.

    Parameters
    ----------
    input_sentence : str
        Input ingredient sentence.
    custom_units : dict[str, str] | None, optional
        Dict of plural-singular pairs of custom units.

    Attributes
    ----------
    input : str
        Input ingredient sentence.
    sentence : str
        Input ingredient sentence, cleaned to standardised form.
    singularised_indices : list[int]
        Indices of tokens in tokenized sentence that have been converted from plural
        to singular
    tokenized_sentence : list[Token]
        Tokenised ingredient sentence.
    """

    def __init__(self, input_sentence: str, custom_units: dict[str, str] | None = None):
        """Initialise.

        Parameters
        ----------
        input_sentence : str
            Input ingredient sentence.
        custom_units : dict[str, str] | None, optional
            Dict of plural-singular pairs of custom units.
        """
        if input_sentence == "":
            raise ValueError("Cannot pre-process empty sentence.")

        self.input: str = input_sentence
        if custom_units is not None:
            self._units = UNITS | custom_units
            self._flattened_units = FLATTENED_UNITS_LIST | set(
                chain.from_iterable(custom_units.items())
            )
            self._singular_custom_units = frozenset(custom_units.values())
        else:
            self._units = UNITS
            self._flattened_units = FLATTENED_UNITS_LIST
            self._singular_custom_units = frozenset()

        self.sentence: str = self._normalise(input_sentence)
        logger.debug("Normalised sentence: '%s'.", self.sentence)

        self.singularised_indices = []
        self.tokenized_sentence = self._calculate_tokens(self.sentence)
        if not self.tokenized_sentence:
            raise ValueError(
                f"Cannot pre-process sentence with no tokens after normalisation: "
                f"'{input_sentence}'."
            )
        # Create a reusable Disambiguator object for resolving ambiguous features
        # for tokens.
        self.disambiguator = Disambiguator(
            self.tokenized_sentence, self.singularised_indices
        )

        # Pre-calculate is_unit for each token.
        self.token_is_unit = [self._is_unit(t.index) for t in self.tokenized_sentence]
        self.n_tokens = len(self.tokenized_sentence)
        self.sentence_structure = SentenceStructureFeatures(
            self.tokenized_sentence, self._flattened_units, self.token_is_unit
        )

    def __repr__(self) -> str:
        """__repr__ method.

        Returns
        -------
        str
            String representation of initialised object.
        """
        return f'PreProcessor("{self.input}")'

    def __str__(self) -> str:
        """__str__ method.

        Returns
        -------
        str
            Human readable string representation of object.
        """
        _str = [
            "Pre-processed recipe ingredient sentence",
            f"\t  Input: {self.input}",
            f"\tCleaned: {self.sentence}",
            f"\t Tokens: {[t.text for t in self.tokenized_sentence]}",
        ]
        return "\n".join(_str)

    def _normalise(self, sentence: str) -> str:
        """Normalise sentence prior to feature extraction.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Normalised ingredient sentence.
        """
        # List of functions to apply to sentence
        # Note that the order matters
        funcs = [
            self._unescape_html,
            self._remove_price_annotations,
            self._replace_en_em_dash,
            self._noramlize_quote_marks,
            self._replace_unicode_fractions,
            combine_quantities_split_by_and,
            self._identify_fractions,
            self._convert_unit_phrases,
            self._split_quantity_and_units,
            self._remove_unit_trailing_period,
            replace_string_range,
            self._replace_dupe_units_ranges,
            self._merge_quantity_x,
            self._collapse_ranges,
            self._expand_hyphen_split_names,
        ]

        for func in funcs:
            sentence = func(sentence)
            logger.debug("%s: %s", func.__name__, sentence)

        return sentence.strip()

    def _remove_price_annotations(self, sentence: str) -> str:
        """Remove price annotations like ($0.20), (£1.50), etc. from the sentence.

        Allows white space to occur after opening parenthesis, after currency symbol
        and before closing parenthesis.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with price annotations removed.
        """
        return CURRENCY_PATTERN.sub("", sentence)

    def _replace_en_em_dash(self, sentence: str) -> str:
        """Replace en-dashes and em-dashes with hyphens.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with en and em dashes replaced with hyphens.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._replace_en_em_dash("2 cups flour – white or self-raising")
        "2 cups flour - white or self-raising"

        >>> p = PreProcessor("")
        >>> p._replace_en_em_dash("3–4 sirloin steaks")
        "3-4 sirloin steaks"
        """
        return sentence.replace("–", "-").replace("—", " - ")

    def _noramlize_quote_marks(self, sentence: str) -> str:
        """Replace ” “ ″ with " and ’ ′ with '.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with quote marks normalised.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._noramlize_quote_marks("1 2” piece ginger")
        '1 2" piece ginger'

        >>> p = PreProcessor("")
        >>> p._noramlize_quote_marks("3’ length sausage casing")
        "3' length sausage casing"
        """
        for mark in {"”", "“", "″"}:
            if mark in sentence:
                sentence = sentence.replace(mark, '"')

        for mark in {"’", "′"}:
            if mark in sentence:
                sentence = sentence.replace(mark, "'")

        return sentence

    def _unescape_html(self, sentence: str) -> str:
        """Replace escaped HTML entities e.g. &frac12; with unicode equivalents.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with html entities replaced.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._replace_html_fractions("1&frac34; cups tomato ketchup")
        "1¾ cups tomato ketchup"

        >>> p = PreProcessor("")
        >>> p._replace_html_fractions("1 &ndash; 2 tbsp oil")
        "1 – 2 tbsp oil"
        """
        return unescape(sentence)

    def _identify_fractions(self, sentence: str) -> str:
        """Identify and modify fractions so that they do not get split by the tokenizer.

        This looks for fractions with the format of 1/2, 1/4, 1 1/2 etc. and replaces
        the forward slash with $ and inserts a # before the fractional part.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with fractions replaced with decimals.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._identify_fractions("1/2 cup icing sugar")
        "#1$2 cup icing sugar"

        >>> p = PreProcessor("")
        >>> p._identify_fractions("2 3/4 pound chickpeas")
        "2#3$4 pound chickpeas"

        >>> p = PreProcessor("")
        >>> p._identify_fractions("1 1⁄2 cups fresh corn")
        "1#1$2 cups fresh corn"
        """
        # Replace unicode FRACTION SLASH (U+2044) with forward slash
        sentence = sentence.replace("\u2044", "/")

        def substitute_fraction(match: re.Match) -> str:
            """Substitute fraction identified by FRACTION_PARTS_PATTERN regex.

            The fraction is converted to the 'intermediate' form e.g. #1$2 so that it
            can recovered during post-processing.

            If the sum of the numerator and denominator of the fraction is 100, no
            substitution is made because it assumes this represents a lean-to-fat ratio
            for ground meat.

            The re.Match object contains the following named groups:
            * integer - comprising any integer leading a fraction plus the white space
                        between the integer and fraction.
            * fraction - comprising the numerator and denominator separated by "/".
            * joined_word - comprising word joined to the fraction (e.g. by a hyphen)
            * next_word - comprising the next word following joined_word.
            * trailing - comprising the full capture group of joined_word and next_word.

            Parameters
            ----------
            match : re.Match
                Match objection containing the parts of the match.

            Returns
            -------
            str
                Replacement string.
            """
            # Create tuple of LENGTH_UNITS and "
            _length_units = tuple(['"', *LENGTH_UNITS])

            # Replace '/' with '$' in fraction.
            frac = match.group("fraction").replace("/", "$")

            if not match.group("integer"):
                # If there's no integer part, check if the fraction part is a
                # percentage ratio like 80/20 (lean-to-fat grades on ground meat).
                # These look like fractions to the regex but aren't, and treating them
                # as if they are fraction will collapse them into a single numeric
                # token when if should really belong in the names.
                # The discriminator fires on X/Y fraction where X+Y=100.
                try:
                    n_str, d_str = match.group("fraction").split("/")
                    if int(n_str) + int(d_str) == 100:
                        # Return unchanged
                        return match.group()
                except (ValueError, IndexError):
                    pass

                # Prepend the fraction with "#" and append the trailing group (if
                # present).
                replacement = "#" + frac
                if trailing := match.group("trailing"):
                    replacement += trailing
            else:
                # There is an integer part, so we need to decide if we're going to join
                # it with the fraction.
                #
                # The decision is based on the following cases.
                # * If there are multiple integers before the fraction, then the integer
                #   directly before the fraction should be joined to the fraction.
                # * If the fraction was a unicode fraction joined to an integer, then
                #   the integer should be joined to the fraction.
                # * If the integer > 1 and the word after the fraction is a plural unit
                #   then the integer should *not* be joined to the fraction.
                # * If the integer == 1 and the word after the fraction is a singular
                #   unit and the word joined to the fraction is a length or singular
                #   unit, then the integer should *not* be joined to the fraction.
                # Otherwise, the integer should be joined to the fraction.

                if match.group("integer").endswith("\u001f") and not match.group(
                    "integer"
                ).endswith(" \u001f"):
                    # If the integer group ends with \u001f (ASCII unit separator) after
                    # the integer, then the fraction was originally a unicode fraction
                    # joined to the preceding integer e.g. 1½.
                    # In these cases, we want to join the integer and fraction together.
                    joined_unicode_fraction = True
                    integer = int(match.group("integer").removesuffix("\u001f"))
                else:
                    joined_unicode_fraction = False
                    integer = int(match.group("integer").removesuffix("\u001f"))

                joined_word = match.group("joined_word")
                next_word = match.group("next_word")

                if match.group("leading_number") or joined_unicode_fraction:
                    # If there are multiple adjacent integers (i.e. leading_number is
                    # not None), then always join the integer group and fraction.
                    # For example "2 13 3/4-ounce cans ..."
                    # Join integer and fraction.
                    replacement = match.group("integer").rstrip() + "#" + frac
                elif joined_word == "fl" and next_word == "oz":
                    # If joined_word and next_word make "fl oz" then join because
                    # they act as a single unit.
                    replacement = match.group("integer").rstrip() + "#" + frac
                elif integer > 1 and next_word in UNITS.keys():
                    # The integer > 1 and next_word is a plural unit, so do *not* join
                    # integer and fraction.
                    replacement = match.group("integer").rstrip() + " #" + frac
                elif (
                    integer == 1
                    and next_word in UNITS.values()
                    and (
                        joined_word.startswith(_length_units)
                        or joined_word in UNITS.values()
                    )
                ):
                    # The integer == 1 and next_word is a singular unit, so do *not*
                    # join integer and fraction.
                    # We check that joined_word starts with a unit to handle sentences
                    # such as: "1 1/4-inch slice ..." or "1 1/2" piece ...".
                    # We check that joined word is a singular unit to handle sentences
                    # such as: "1 1/4-ounce envelop .." or "1 1/2-ounce package ..."
                    replacement = match.group("integer").rstrip() + " #" + frac
                else:
                    # Join integer and fraction.
                    replacement = match.group("integer").rstrip() + "#" + frac

                # Prepend leading integer group (if present)
                if leading := match.group("leading_number"):
                    replacement = leading + replacement

                # Append trailing group (if present).
                if trailing := match.group("trailing"):
                    replacement += trailing

            return replacement

        # We need to remove any remaining \u001f characters before returning.
        # These are left over from the conversion of Unicode fractions to string
        # fractions, specifically in the case where the fraction was not preceded by an
        # integer. In this case, the regex match does not include this character so it
        # will remain in the sentence unless removed explicitly.
        # We replace with a space to ensure we haven't accidentally merged the fraction
        # into the previous token.
        return FRACTION_PARTS_PATTERN.sub(substitute_fraction, sentence).replace(
            "\u001f", " "
        )

    def _convert_unit_phrases(self, sentence: str) -> str:
        """Identify units that are more than one word and
        convert them into single-word phrases


        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with unit phrases converted to single-word phrases

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._identify_fractions("1 no. 2 can of tomato puree")
        "1 number_two_can of tomato puree"

        >>> p = PreProcessor("")
        >>> p._identify_fractions("1 number 2#1$2 can of chickpeas")
        "1 number_two_half_can of chickpeas"

        >>> p = PreProcessor("")
        >>> p._identify_fractions("1 number 300 can of chickpeas")
        "1 number_three_hundred_can of chickpeas"
        """
        # All regex patterns require the word "can" in the sentence, so if not present,
        # we can skip this.
        if "can" not in sentence:
            return sentence

        # This will handle a lot of the most common cases that anyone would be likely to
        # run into, but is not 100% comprehensive.
        def can_number_replacer(m: re.Match):
            conversion = {
                1.0: "number_one_can",
                2.0: "number_two_can",
                10.0: "number_ten_can",
                3.0: "number_three_can",
                2.5: "number_two_half_can",
                300.0: "number_three_hundred_can",
            }

            # these groups are the possible positions for the numbers
            x = next(filter(None, m.group(4, 6)))

            if x == "2#1$2":
                return "number_two_half_can"

            # these are the \.\d groups, so their truthiness that x is \d.\d -
            if any(m.group(5, 8)):
                return conversion[f] if (f := float(x)) in conversion else m.string

            # integer numbers
            if x.isnumeric():
                return conversion[float(x)]

            return m.string

        subbed = NUMBER_CAN_PATTERN.sub(
            can_number_replacer,
            sentence,
        )
        return CAN_NUMBER_PATTERN.sub(can_number_replacer, subbed)

    def _replace_unicode_fractions(self, sentence: str) -> str:
        """Replace unicode fractions with a 'fake' ASCII equivalent.

        The ASCII equivalent is used because the replace_fake_fractions function can
        deal with spaces between an integer and the fraction.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with unicode fractions replaced.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._replace_unicode_fractions("½ cup icing sugar")
        "\x1f1/2 cup icing sugar"

        >>> p = PreProcessor("")
        >>> p._replace_unicode_fractions("3⅓ cups warm water")
        "3\x1f1/3 cups warm water"

        >>> p = PreProcessor("")
        >>> p._replace_unicode_fractions("¼-½ teaspoon")
        "\x1f1/4-1/2 teaspoon"
        """
        if sentence.isascii():
            # If the sentence is all ASCII then it can't contain any Unicode fractions
            # so skip checking.
            return sentence

        def substitute(match: re.Match) -> str:
            """Return ASCII equivalent of matching Unicode fraction.

            For example:
                -\u215b -> -1/8
                \xbd -> 1/2

            Parameters
            ----------
            match : re.Match
                Regular expression match capturing Unicode fraction.

            Returns
            -------
            str
                ASCII equivalent of Unicode fraction
            """
            return UNICODE_FRACTIONS_TO_TEXT[match.group()]

        return UNICODE_FRACTION_PATTERN.sub(substitute, sentence)

    def _split_quantity_and_units(self, sentence: str) -> str:
        """Insert space between quantity and unit.

        This currently finds any instances of a number followed directly by a letter
        with no space or a hyphen in between. It also finds any letters followed
        directly by a number with no space in between.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with spaces inserted between quantity and units.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._split_quantity_and_units("100g green beans")
        "100 g green beans"

        >>> p = PreProcessor("")
        >>> p._split_quantity_and_units("2-pound red peppers, sliced")
        "2 pound red peppers, sliced"

        >>> p = PreProcessor("")
        >>> p._split_quantity_and_units("2lb1oz cherry tomatoes")
        "2 lb 1 oz cherry tomatoes"

        >>> p = PreProcessor("")
        >>> p._split_quantity_and_units("2lb-1oz cherry tomatoes")
        "2 lb - 1 oz cherry tomatoes"
        """
        sentence = QUANTITY_UNITS_PATTERN.sub(r"\1 \2", sentence)
        sentence = UNITS_QUANTITY_PATTERN.sub(r"\1 \2", sentence)
        if "-" in sentence:
            # These regular expressions only need to run if the sentence contains a
            # hyphen.
            sentence = UNITS_HYPHEN_QUANTITY_PATTERN.sub(r"\1 - \2", sentence)
            sentence = STRING_QUANTITY_HYPHEN_PATTERN.sub(r"\1 \2", sentence)
        return sentence

    def _remove_unit_trailing_period(self, sentence: str) -> str:
        """Remove trailing periods from units e.g. tsp. -> tsp.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with trailing periods from units removed.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._remove_unit_trailing_period("1 tsp. garlic powder")
        "1 tsp garlic powder"

        >>> p = PreProcessor("")
        >>> p._remove_unit_trailing_period("5 oz. chopped tomatoes")
        "5 oz chopped tomatoes"
        """

        def strip_trailing_period(match: re.Match) -> str:
            """Strip trailing period from matching unit.

            Parameters
            ----------
            m : re.Match
                Regular expression match capturing unit followed by period.

            Returns
            -------
            str
                Captured unit with trailing period removed.
            """
            return match.group(0).removesuffix(".")

        return UNITS_WITH_TRAILING_PERIOD.sub(strip_trailing_period, sentence)

    def _replace_dupe_units_ranges(self, sentence: str) -> str:
        """Replace ranges where the unit appears twice with standard range then unit.

        This assumes that the _split_quantity_and_units has already been run on
        the sentence.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with ranges containing unit twice replaced with
            standardised range.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._replace_dupe_units_ranges("227 g - 283.5 g/8-10 oz duck breast")
        "227-283.5 g/8-10 oz duck breast"

        >>> p = PreProcessor("")
        >>> p._replace_dupe_units_ranges("400-500 g/14 oz - 17 oz rhubarb")
        "400-500 g/14-17 oz rhubarb"

        >>> p = PreProcessor("")
        >>> p._replace_dupe_units_ranges("0.5 c to 1 cup shelled raw pistachios")
        "0.5-1 c shelled raw pistachios"
        """
        matches = DUPE_UNIT_RANGES_PATTERN.findall(sentence)

        if not matches:
            return sentence

        for full_match, quantity1, unit1, quantity2, unit2 in matches:
            # We are only interested if the both captured units are the same
            if unit1 != unit2 and not is_unit_synonym(unit1, unit2):
                continue

            # If capture unit not in units list, abort
            if unit1 not in self._flattened_units and unit1 not in LENGTH_UNITS:
                continue

            sentence = sentence.replace(full_match, f"{quantity1}-{quantity2} {unit1}")

        return sentence

    def _merge_quantity_x(self, sentence: str) -> str:
        """Merge any quantity followed by "x" into a single token.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with single "x" merged into preceding number.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._merge_quantity_x("8 x 450 g/1 lb live lobsters")
        "8x 450g/1lb live lobsters"

        >>> p = PreProcessor("")
        >>> p._merge_quantity_x("4 x 100 g wild salmon fillet")
        "4x 100 g wild salmon fillet"
        """
        return QUANTITY_X_PATTERN.sub(r"\1x ", sentence)

    def _collapse_ranges(self, sentence: str) -> str:
        """Collapse any whites pace found in a range so the range has the standard form.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with white space removed from ranges.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._collapse_ranges("8 - 10 g ground pepper")
        "8-10 g ground pepper"

        >>> p = PreProcessor("")
        >>> p._collapse_ranges("0.25  -0.5 tsp salt")
        "0.25-0.5 tsp salt"
        """
        return EXPANDED_RANGE.sub(r"\1-\2", sentence)

    def _expand_hyphen_split_names(self, sentence: str) -> str:
        """Expand names split with a hyphen that have a common suffix, for example
        "medium- or -short-grain", "red- or yellow-fleshed".

        In these cases, this function will fully expand the first name so that it
        includes the common suffix.

        Parameters
        ----------
        sentence : str
            Ingredient sentence.

        Returns
        -------
        str
            Ingredient sentence with hyphen split names fully expanded.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._expand_hyphen_split_names("1 tablespoon red- or white-wine vinegar")
        "1 tablespoon red-wine or white-wine vinegar"

        >>> p = PreProcessor("")
        >>> p._expand_hyphen_split_names("2 cups unsalted stove- or air-popped popcorn")
        "2 cups unsalted stove-popped or air-popped popcorn"
        """
        for match in HYPHEN_SPLIT_NAME_PATTERN.finditer(sentence):
            split_word = match.group(1)
            common_suffix = match.group(2)
            replacement = split_word + common_suffix + " "
            sentence = re.sub(rf"\b{split_word}\s", replacement, sentence)

        return sentence

    def _calculate_tokens(self, sentence: str) -> list[Token]:
        """Tokenize sentence and calculate attributes for each token.

        The attributes calculated for each token are attributes that properties of the
        individual token, such as things like is_numeric, is_dimenision, word_shape.
        It does not include attributes that depend on the token context.

        Parameters
        ----------
        sentence : str
            Sentence to tokenize.

        Returns
        -------
        list[Token]
            List of Tokens for sentence.
        """
        tokens = []
        paren_depth = segment = 0
        for i, (text, pos) in enumerate(pos_tag(tokenize(sentence))):
            # Pre-compute these once because we need them in multiple places.
            token_is_numeric = is_numeric(text)

            # Convert tokens:
            # * Singularise units, keeping track of indices of singularised tokens
            # * Replace numeric token with "!num"
            if (singular := self._units.get(text)) and singular != text:
                self.singularised_indices.append(i)
                feat_text = singular
                text = singular
            elif token_is_numeric:
                feat_text = "!num"
            else:
                feat_text = text

            if token_is_numeric:
                # Force numeric tokens to have "CD" tag.
                pos = "CD"

            features = TokenFeatures(
                stem=stem(feat_text),
                shape=self._word_shape(text),
                is_punc=self._is_punc(feat_text),
                is_dimension=self._is_dimension(feat_text),
                ends_with_inch_symbol=self._ends_with_inch_symbol(feat_text),
            )

            if feat_text in OPEN_BRACKET:
                paren_depth += 1

            tokens.append(
                Token(
                    index=i,
                    text=text,
                    feat_text=feat_text,
                    pos_tag=pos,
                    segment=segment,
                    paren_depth=paren_depth,
                    features=features,
                )
            )

            if feat_text in CLOSE_BRACKET:
                paren_depth = max(paren_depth - 1, 0)
            elif feat_text in BREAKS and paren_depth == 0:
                # We don't increment the segment counter if the BREAK is within
                # parentheses or brackets.
                segment += 1

        logger.debug("Tokenized sentence: %s.", [t.text for t in tokens])
        logger.debug("Singularised tokens at indices: %s.", self.singularised_indices)

        return tokens

    def _is_unit(self, index: int) -> bool:
        """Return True if token is a unit.

        Parameters
        ----------
        index : int
            Index of token to check.

        Returns
        -------
        bool
            True if token  at index is a unit, else False.
        """
        if self.disambiguator.is_ambiguous(index, "is_unit"):
            return self.disambiguator.does_feature_apply(index, "is_unit")

        text = self.tokenized_sentence[index].feat_text
        return (
            text in _DEFAULT_SINGULAR_UNITS or text in self._singular_custom_units
        ) and text.lower() not in LENGTH_UNITS

    def _is_size(self, index: int) -> bool:
        """Return True if token is a size.

        Parameters
        ----------
        index : int
            Index of token to check.

        Returns
        -------
        bool
            True if token  at index is a size, else False.
        """
        if self.disambiguator.is_ambiguous(index, "is_size"):
            return self.disambiguator.does_feature_apply(index, "is_size")

        text = self.tokenized_sentence[index].feat_text
        return text.lower() in SIZES

    def _is_dimension(self, token: str) -> bool:
        """Return True if token is a dimension.

        Parameters
        ----------
        token : str
            Token to check.

        Returns
        -------
        bool
            True if token is a dimension, else False.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._is_dimension("thick")
        True

        >>> p = PreProcessor("")
        >>> p._is_dimension("long")
        True

        >>> p = PreProcessor("")
        >>> p._is_dimension("cm")
        False
        """
        if token.lower() in DIMENSIONS:
            return True

        # Try splitting token on hyphens and checking the last part
        if "-" in token:
            end_part = token.lower().split("-")[-1]
            if end_part in DIMENSIONS:
                return True

        return False

    def _ends_with_inch_symbol(self, token: str) -> bool:
        """Return True is token ends with an inch size e.g. 1", 2".

        Parameters
        ----------
        token : str
            Token to check.

        Returns
        -------
        bool
            True if token ends with inch size, else False.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._ends_with_inch_symbol('1"')
        True

        >>> p = PreProcessor("")
        >>> p._ends_with_inch_symbol('2-3"')
        True

        >>> p = PreProcessor("")
        >>> p._ends_with_inch_symbol("1 inch")
        False
        """
        return INCH_SIZE_PATTERN.search(token) is not None

    def _is_length_unit(self, index: int) -> bool:
        """Return True if token at index is a length unit.

        For the token "in", this function also checks previous token to ensure it return
        False when "in" does not mean "inch".

        Parameters
        ----------
        index : int
            Index of token to check.

        Returns
        -------
        bool
            True if token is a length unit, else False.
        """
        token = self.tokenized_sentence[index].feat_text
        if token == "in":
            if index > 0 and self.tokenized_sentence[index - 1].feat_text == "!num":
                return True

            return False

        return token.lower() in LENGTH_UNITS

    def _is_punc(self, token: str) -> bool:
        """Return True if token is a punctuation mark.

        Parameters
        ----------
        token : str
            Token to check.

        Returns
        -------
        bool
            True if token is a punctuation mark, else False.

        Examples
        --------
        >>> p = PreProcessor("")
        >>> p._is_punc("/")
        True

        >>> p = PreProcessor("")
        >>> p._is_punc("--")
        True

        >>> p = PreProcessor("")
        >>> p._is_punc("beef")
        False
        """
        return token in PUNCTUATION

    def _follows_plus(self, index: int) -> bool:
        """Return True if token at index follow "plus" by any amount in sentence.

        If the token at the index is "plus", it doesn't count as following.

        Parameters
        ----------
        index : int
            Index of token to check.

        Returns
        -------
        bool
            True if token follows "plus", else False.
        """
        return "plus" in [t.feat_text for t in self.tokenized_sentence[:index]]

    def _follows_colon(self, index: int) -> bool:
        """Return True if token at index follow ":" by any amount in sentence.

        If the token at the index is ":", it doesn't count as following.

        Parameters
        ----------
        index : int
            Index of token to check.

        Returns
        -------
        bool
            True if token follows ":", else False.
        """
        return ":" in [t.feat_text for t in self.tokenized_sentence[:index]]

    def _is_inside_parentheses(self, index: int) -> bool:
        """Return True if token is inside parentheses or is a parenthesis.

        Parameters
        ----------
        index : int
            Index of token to check.

        Returns
        -------
        bool
            True if index is inside parentheses or is parenthesis, else False.
        """
        return self.tokenized_sentence[index].paren_depth > 0

    def _sentence_length_bucket(self) -> int:
        """Return the length of sentence, rounding down to the nearest bucket.

        The buckets are 2, 4, 8, 12, 16, 20, 32, 64

        Returns
        -------
        int
            Length bucket of sentence.
        """
        bucket = 1
        for length_bucket in [2, 4, 8, 12, 16, 20, 32, 64]:
            if self.n_tokens >= length_bucket:
                bucket = length_bucket

        return bucket

    def _number_type(self, token: str) -> str:
        """Return string indicating the type of number for numeric tokens.

        To avoid duplicate calls to is_numeric(), this function assumes the token being
        passed would return True from is_numeric()

        The types of number are:
        * word
        * multiplier
        * range
        * decimal
        * fraction
        * integer

        Parameters
        ----------
        token : str
            Token to return number type of.

        Returns
        -------
        str
            Number type.
        """

        token = token.lower()
        if token in STRING_NUMBERS or token == "dozen":
            return "word"

        elif token.endswith("x"):
            return "multiplier"

        elif "-" in token[1:]:
            # We don't want this to match if the token starts with "-"
            return "range"

        elif "#" in token:
            return "fraction"

        elif "." in token:
            return "decimal"

        else:
            return "integer"

    def _word_shape(self, token: str) -> str:
        """Calculate the word shape for token.

        The word shape is a representation of the word where all letter characters are
        replaced with placeholders:
        - All lowercase characters are replaced with "x"
        - All uppercase characters are replaced with "X"
        - All digits are replaced with "d"
        - Punctuation is left unchanged

        Runs of consecutive identical characters are capped at a maximum length of 3
        e.g. Chicken -> Xxxxxxx -> Xxxx

        Parameters
        ----------
        token : str
            Token to calculate word shape of.

        Returns
        -------
        str
            Word shape of token.
        """
        normalised = self._remove_accents(token)
        shape = normalised.translate(ASCII_SHAPE_TABLE)
        # Cap runs of 3+ consecutive identical characters.
        return WORD_SHAPE_RUN_PATTERN.sub(lambda m: m.group(1) * 3, shape)

    def _remove_accents(self, token: str) -> str:
        """Remove accents from characters in token.

        Parameters
        ----------
        token : str
           Token to remove accents from.

        Returns
        -------
        str
           Token with accents removed.
        """
        if token.isascii():
            # If token is ASCII, then it contains no accents so we can avoid doing any
            # work.
            return token

        return "".join(
            c
            for c in unicodedata.normalize("NFD", token)
            if unicodedata.category(c) != "Mn"
        )

    def _common_features(self, token: Token) -> FeatureDict:
        """Return common features for token at given index.

        Parameters
        ----------
        token : Token
            Token to return features for.

        Returns
        -------
        FeatureDict
            Dict of features for token at given index.
        """
        token = self.tokenized_sentence[token.index]
        features = {
            "bias": "",
            "pos": token.pos_tag,
            "stem": token.features.stem,
            "is_punc": token.features.is_punc,
            "is_dimension": token.features.is_dimension,
            "word_shape": token.features.shape,
            "ends_with_inch_symbol": token.features.ends_with_inch_symbol,
            "is_unit": self.token_is_unit[token.index],
            "is_size": self._is_size(token.index),
            "is_in_parens": self._is_inside_parentheses(token.index),
            "is_after_plus": self._follows_plus(token.index),
            "is_after_colon": self._follows_colon(token.index),
            "is_length_unit": self._is_length_unit(token.index),
        }

        if token.feat_text != token.features.stem:
            features["token"] = token.feat_text

        if token.feat_text == "!num":
            features["number_type"] = self._number_type(token.text)

        features |= self._ngram_features(token.feat_text)
        features |= self.sentence_structure.token_features(token.index)
        features |= self._skip_features(token)

        return features

    def _ngram_features(self, token: str) -> dict[str, str]:
        """Return n-gram features for token in a dict.

        N = 3 is returned if possible, for prefixes and suffixes.
        An n-gram feature is only return if length of the token greater than N for that
        n-gram. The n-gram affixes are made lower case because repeating the feature
        with different cases will not provide any more useful information to the model.

        If the token is "!num", don't return any n-gram features.

        Note: N = 4, 5 were removed as features because doing so had no measurable
        effect on model accuracy performance, mostly likely because for many of these
        n-grams there is considerable overlap with the stem feature (for the prefixes).

        Parameters
        ----------
        token : str
            Token to calculate n-gram features for.

        Returns
        -------
        dict[str, str]
            Dict of n-gram features for token.
        """
        ngram_features = {}
        if token != "!num" and len(token) >= 4:
            ngram_features["prefix_3"] = token[:3].lower()
            ngram_features["suffix_3"] = token[-3:].lower()

        return ngram_features

    def _is_skip_token(self, token: Token) -> bool:
        """Return True if token should be skipped over for the purposes of generating
        skip features.

        A token should be skipped if any of the following conditions are True:
        * is numeric
        * is unit
        * is size
        * is dimension
        * is punctuation
        * is in parentheses

        Parameters
        ----------
        token : Token
            Token to check.

        Returns
        -------
        bool
            True if token should be skipped, else False.
        """
        return (
            token.feat_text == "!num"
            or self.token_is_unit[token.index]
            or self._is_size(token.index)
            or token.features.is_dimension
            or token.features.is_punc
            or self._is_inside_parentheses(token.index)
        )

    def _skip_features(self, token: Token) -> FeatureDict:
        """Generate skip features for token.

        Skip features are features based on the previous "contentful" token to
        the given token. A "contentful" token is defined as one that isn't a
        number, unit, size etc. (See _is_skip_token for full list).

        Parameters
        ----------
        token : Token
            Token to generate skip features for.

        Returns
        -------
        FeatureDict
            Skip features.
        """
        skip_features: FeatureDict = {}
        # Find the previous token
        prev_idx = token.index - 1
        while prev_idx >= 0 and self._is_skip_token(self.tokenized_sentence[prev_idx]):
            prev_idx -= 1

        if prev_idx >= 0:
            prev_token = self.tokenized_sentence[prev_idx]
            skip_features["prev_content_stem"] = prev_token.features.stem
            skip_features["prev_content_stem+stem"] = (
                prev_token.features.stem + "+" + token.features.stem
            )

        return skip_features

    def _pos_ngram(
        self, sentence_tags: list[str], index: int, offset: int
    ) -> list[str]:
        """Generate part of speech tag ngram for token at given index for given offset.

        The part of speech ngram is a list of contiguous part of speech tags between the
        token at the given index and the token at the offset from the given index.

        The tags are ordered so that the tag for the left most token in the sentence is
        first e.g.:
        For index=3, offset=2: [tag_3, tag_4, tag_5]
        For index=1, offset=-2: [<BOS> tag_0, tag_1]

        Parameters
        ----------
        sentence_tags : list[str]
            List of part of speech tags for full sentence, padding at start and end to
            cover maximum context window.
        index : int
            Index of token.
        offset : int
            Offset from index to generate ngram for.

        Returns
        -------
        list[str]
            List POS tags that make up ngram.
        """
        # Note the index in increased by +3 to account for the padding tags at the start
        # of the sentence.
        # We don't need to clamp these to 0 and the sentence length because
        # sentence_tags is already padded with the <BOS> and <EOS> tags.
        if offset < 0:
            return sentence_tags[index + offset + 3 : index + 3 + 1]
        else:
            return sentence_tags[index + 3 : index + offset + 3 + 1]

    def _whole_sentence_features(self) -> FeatureDict:
        """Generate features based on the complete sentence.

        These features are applied to every token and are the same for each token.

        Returns
        -------
        FeatureDict
            Dict of whole sentence features.
        """
        return {
            "sentence_length": str(self._sentence_length_bucket()),
            "starts_with_qty": self.tokenized_sentence[0].feat_text == "!num",
            "starts_with_unit": self.token_is_unit[0],
            "has_or": any(
                t.feat_text.lower() in OR_TOKENS for t in self.tokenized_sentence
            ),
        }

    def sentence_features(self) -> list[FeatureDict]:
        """Return dict of features for each token in sentence.

        This is done in two stages:
        1. Calculate the common features that every token has.
        2. Calculate the features for the context of each token by looking up the
           features from the common features for the context tokens.

        This two stage approach avoids calculating each feature for every token and
        every time each token is a context token, which improves performance.

        Returns
        -------
        list[FeatureDict]
            List of feature dicts for each token in sentence.
        """
        logger.debug("Generating features for tokens.")

        # Extract sentence pos tags and pad to cover the maximum context window size.
        sentence_pos_tags = (
            ["<BOS>"] * 3 + [t.pos_tag for t in self.tokenized_sentence] + ["<EOS>"] * 3
        )
        sentence_features = [
            self._common_features(token) for token in self.tokenized_sentence
        ]

        # Add conjunction and whole sentence features for the each token.
        whole_sentence_features = self._whole_sentence_features()
        for i, features in enumerate(sentence_features):
            prev = sentence_features[i - 1] if i > 0 else None
            next = sentence_features[i + 1] if i < self.n_tokens - 1 else None

            prev_stem = prev["stem"] if prev else "<BOS>"

            # We don't need a stem+next_stem feature because most of the time it will be
            # identical to prev_stem+stem, just offset by one token.
            features["prev_stem+stem"] = f"{prev_stem}+{features['stem']}"
            features["is_unit+prev_num"] = (
                f"{features['is_unit']}+{bool(prev) and prev['stem'] == '!num'}"
            )
            features["pos+segment"] = f"{features['pos']}+{features['segment']}"

            if next and features["stem"] == "!num":
                # number_type feature is only defined if the stem is "!num".
                features["number_type+next_is_unit"] = (
                    f"{features['number_type']}+{next['is_unit']}"
                )

            # Create trigram of POS tags centred on current token.
            # The +3 is to account for the padding tags added at the start of
            # sentence_pos_tags.
            features["pos_ngram_centered"] = "+".join(
                sentence_pos_tags[index] for index in range(i + 3 - 1, i + 3 + 2)
            )

            # Include whole sentence features for every token.
            features |= whole_sentence_features

        # Calculate the features used for each token when the token is in the context
        # window of another token.
        # This is a list of (feature name, feature value) tuples for each each element
        # in the sentence.
        # This approach means we only calculate the features for a context token once
        # and we can just look up the features of each context token to include in the
        # features for each token.
        context_features = [
            [(feat, val) for feat, val in features.items() if feat in CONTEXT_FEATURES]
            for features in sentence_features
        ]

        # Iterate over sentence features and add features for context tokens to features
        # for each token.
        for i, features in enumerate(sentence_features):
            # Iterate over all context window offsets for each element of
            # sentence_features.
            for offset, prefix, context_feature_names in CONTEXT_FEATURE_OFFSETS:
                # If the index for the given context feature is within the sentence
                # (i.e. not < 0 or > sentence length), then obtain the context features
                # for that token from the already calculated sentence_features.
                if 0 <= i + offset < self.n_tokens:
                    for feature, value in context_features[i + offset]:
                        if feature in LIMITED_CONTEXT_FEATURES and abs(offset) > 1:
                            # Don't use these features outside the ±1 context.
                            continue

                        features[context_feature_names[feature]] = value

                pos_ngram = self._pos_ngram(sentence_pos_tags, i, offset)
                # Exclude pos_ngrams that include 2 or more padding tokens.
                if pos_ngram.count("<BOS>") < 2 and pos_ngram.count("<EOS>") < 2:
                    features[prefix + "pos_ngram"] = "+".join(pos_ngram)

        return sentence_features

#!/usr/bin/env python3

import re

from ._constants import FLATTENED_UNITS_LIST, LENGTH_UNITS, STRING_NUMBERS

# Regex pattern for fraction parts.
#
# Matches 0+ numbers followed by 0+ white space characters followed by a number then
# a forward slash then another number.
# Trailing words are also captured to help discriminate in cases where the integer
# should not be joined to the fraction.
# Similarly, leading number (as a integer or written text) is also captured (if present)
# to help decide whether to join the integer to the fraction.
FRACTION_PARTS_PATTERN = re.compile(
    rf"""
    # Optional group for additional leading integer or number written as text.
    (?:
        (?P<leading_number>(\d+|\b{"|".join(sorted(STRING_NUMBERS.keys()))}\b)\s+)    
        # Positive lookahead for a following integer, so we only capture a leading
        # number if it is followed by another integer.
        (?=\d+\s+)
    )?
    (?P<integer>\d+\s+)?               # Integer capture group (optional)
    (?P<fraction>\d+/\d+)              # Fraction capture group (mandatory)
    (?P<trailing>                      # Optional trailing parts
        \-?                            # Optional hyphen
        (?P<joined_word>[a-zA-Z\-\"]+) # Word (exc. numbers, inc. " -)
        \s+                            # One or more spaces
        (?P<next_word>\b[a-zA-Z]+\b)   # One or more word characters
    )?
    """,
    re.I | re.VERBOSE,
)

# Regex pattern for finding quantity and units without space between them.
# Add additional strings to units set that aren't necessarily units, but we want to
# treat them like units for the purposes of splitting quantities from units.
units_list = FLATTENED_UNITS_LIST | {"x"} | LENGTH_UNITS
# The negative lookahead at the end of QUANTITY_UNITS_PATTERN is there specifically
# to handle units like 'c' where it could be the start of another word. We have to
# check that the next character after the unit is *not* another letter in order
# to match.
# "x" is excluded from the possible following characters to allow constructs
# like 2cmx2cm.
# Units are sorted by descending length to avoid shorter units matching when a longer
# unit should match.
sorted_units = sorted(units_list, key=len, reverse=True)
QUANTITY_UNITS_PATTERN = re.compile(
    rf"(\d)\-?({'|'.join(sorted_units)})(?![a-wyzA-WYZ])"
)
UNITS_QUANTITY_PATTERN = re.compile(rf"({'|'.join(sorted_units)})(\d)")
UNITS_HYPHEN_QUANTITY_PATTERN = re.compile(rf"({'|'.join(sorted_units)})\-(\d)")
STRING_QUANTITY_HYPHEN_PATTERN = re.compile(
    rf"""
    \b({"|".join(sorted(STRING_NUMBERS.keys()))})\b  # Capture string number
    \-                                               # Followed by hyphen
    \b({"|".join(sorted_units)})\b                   # Followed by unit
    """,
    re.VERBOSE | re.IGNORECASE,
)

# Regex pattern for matching a range in string format e.g. 1 to 2, 8.5 to 12, 4 or 5.
# Assumes fractions have been converted to the #1$2 form.
# Allows the range to include a hyphen, which are captured in separate groups.
# Captures the two number in the range in separate capture groups.
# If a number starts with a zero, it must be followed by decimal point to be matched
STRING_RANGE_PATTERN = re.compile(
    r"""
    (0\.[0-9]+|[1-9][\d\.]*?|\d*\#\d+\$\d+) # Capture number
    \s*                                     # Optional space
    (\-)?                                   # Optional hyphen
    \s*                                     # Optional space
    (to|or)                                 # Match to or or
    \s*                                     # Optional space
    (\-)*                                   # Optional hyphen
    \s*                                     # Optional space
    (                                       # Capture next two groups together
    (0\.[0-9]+|[1-9][\d\.]*?|\d*\#\d+\$\d+) # Capture number
    (\-)?                                   # Optional hyphen
    )
    """,
    re.VERBOSE,
)

# Regex pattern to match quantities split by "and" e.g. 1 and 1/2.
# Capture the whole match, and the quantities before and after the "and".
FRACTION_SPLIT_AND_PATTERN = re.compile(r"((\d+)\sand\s(\d/\d+))")

# Regex pattern to match ranges where the unit appears after both quantities e.g.
# 100 g - 200 g. This assumes the quantities and units have already been separated
# by a single space and that all number are decimals.
# This regex matches:
#   <quantity> <unit> - <quantity> <unit>
#   <quantity> <unit> to <quantity> <unit>
#   <quantity> <unit> or <quantity> <unit>
# returning the full match and each quantity and unit as capture groups.
DUPE_UNIT_RANGES_PATTERN = re.compile(
    r"""
    (
        ([\d\.]+|\d*\#\d+\$\d+)  # Capture decimal number or fraction
        \s                       # Space
        ([a-zA-Z]+)\b            # Capture text string (possible unit)
        \s*                      # Space
        (?:\-|to|or)             # Hyphen, 'to' or 'or'
        \s*                      # Space
        ([\d\.]+|\d*\#\d+\$\d+)  # Capture decimal number or fraction
        \s                       # Space
        ([a-zA-Z]+)              # Capture text string (possible unit)
    )
    """,
    re.I | re.VERBOSE,
)

# Regex pattern to match a decimal number followed by an "x" followed by a space
# e.g. 0.5 x, 1 x, 2 x. The number is captured in a capture group.
QUANTITY_X_PATTERN = re.compile(
    r"""
    ([\d\.]+|\d*\#\d+\$\d+)  # Capture decimal number or fraction
    \s                       # Space
    [xX]\b                   # Character 'x' or 'X'
    \s*                      # Optional space
    """,
    re.VERBOSE,
)

# Regex pattern to match a range that has spaces between the numbers and hyphen
# e.g. 0.5 - 1. The numbers are captured in capture groups.
# Allow the second number to start with # to catch fractions
# e.g. #1$4 - #1$2.
EXPANDED_RANGE = re.compile(r"(\d)\s*\-\s*([\d\#])")

# Regex pattern to match currency within parentheses e.g. ($1.99)
# Allows optional white space after opening parenthesis, before currency symbol, and
# before closing parenthesis.
# Also allows the current to be suffixed with any number of asterisk characters because
# that has been seen on budgetbytes.com.
currency_pattern = "|".join(re.escape(c) for c in ["$", "£", "€", "¥", "₹"])
CURRENCY_PATTERN = re.compile(rf"\(\s*(?:{currency_pattern})\s*[0-9.,]+\**\s*\)")

# Regex pattern to match a name that has been split with a hyphen.
# e.g. "red- or white-wine", "medium- or short-grain".
# There are two capture groups: the first captures the word ending with the hyphen, the
# second captures the part of the second word after the hyphen.
HYPHEN_SPLIT_NAME_PATTERN = re.compile(
    r"""
    \b([a-zA-Z\']+\-) # Capture word ending with a hyphen
    \s+ # Space(s)
    or # "or"
    \s+ # Space(s)
    \b[a-zA-Z\']+\-([a-zA-Z]+)\b # Word containing hyphen, capturing part after hyphen
    """,
    re.VERBOSE,
)

# Regex pattern to match a token ending with a number then ".
# e.g. 1", 2" etc.
INCH_SIZE_PATTERN = re.compile(r"\d\"$")

# Regex pattern to match specific units followed by a period.
# tsp, tbsp and lb may be followed by an optional 's' for the plural versions.
# The unit must be preceded by a digit or a white space character to avoid matching
# within a word (e.g. 'lbs' matching within 'bulbs')
UNITS_WITH_TRAILING_PERIOD = re.compile(
    r"(?<=[\s\d])(tsps?|tbsps?|tbs|tb|lbs?|oz)\.", re.IGNORECASE
)

# Regular expression used for pluralising units.
# We don't need a complex regex pattern to replace singular units with their plural
# because all the units are complete words. Therefore we only need the regular
# expression to group characters by word, then we can look up the word in the
# UNITS_RINDEX dict to get a plural version if it exists.
PLURAL_UNIT_PATTERN = re.compile(r"\w+")

# Regular expression to capture 3 or more consecutive identical characters.
# This is used when calculating the word_shape feature to collapse runs of consecutive
# identical characters down to a maximum run length of 3.
WORD_SHAPE_RUN_PATTERN = re.compile(r"(.)\1{3,}")

# Regular expressions to catch "no. <number> can" or "number <number> can", based on the
# 2025 USDA AMS Technical Procedures (page 65). Since this is a fairly niche corner
# case, the goal is just to catch the most likely can sizes to be seen in a recipe.
# e.g. "No. 1 can", "number 2 can", "No 2 1/2 cans" etc.
NUMBER_CAN_PATTERN = re.compile(
    r"((n(o\.?|umber) +(\d+(\.\d)?|\d*#\d\$\d))|#((\d+(\.\d)?)|\d*#\d\$\d)) +cans?",
    re.I,
)
# e.g. "1 can (No. 1)", "2 cans (#300)" etc.
CAN_NUMBER_PATTERN = re.compile(
    r"cans? \(((n(o\.?|umber) +(\d+(\.\d)?|\d*#\d\$\d))|#((\d+(\.\d)?)|\d*#\d\$\d))\)",
    re.I,
)

# Regular expression to match a unicode fraction, with an optional minus sign preceding
# the fraction.
UNICODE_FRACTION_PATTERN = re.compile(r"-?[\u00bc-\u00be\u2153-\u215e]")

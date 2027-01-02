#!/usr/bin/env python3

import csv
import gzip
import logging
import string
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import as_file, files
from typing import Callable

import numpy as np

from .._constants import MIXTURE_PHRASES
from .._loaders import load_embeddings_model, load_pos_tagger_model
from .._tokenize import tokenize
from .._utils import stem
from ._ff_constants import (
    AMBIGUOUS_ADJECTIVES,
    NEGATION_TOKENS,
    REDUCED_RELEVANCE_TOKENS,
)
from ._ff_dataclasses import FDCIngredient, IngredientToken

logger = logging.getLogger("ingredient-parser.foundation-foods")


@dataclass
class TokenizedFDCDescription:
    tokens: list[str]
    pos_tags: list[str]
    embedding_tokens: list[str]
    embedding_pos_tags: list[str]
    embedding_weights: list[float]


# Phrase and token substitutions to normalise spelling of ingredient name tokens to the
# spellings used in the FDC ingredient descriptions.
# All tokens in these dicts are stemmed and lower case.
FDC_PHRASE_SUBSTITUTIONS: dict[tuple[str, ...], list[str]] = {
    # Prevent "cilantro" replacing "coriander" in the context of "coriander seeds".
    ("coriand", "seed"): ["coriand", "seed"],
    ("doubl", "cream"): ["heavi", "cream"],
    ("garlic", "granul"): ["garlic", "powder"],
    ("onion", "granul"): ["onion", "powder"],
    ("glac", "cherri"): ["maraschino", "cherri"],
    ("ice", "sugar"): ["powder", "sugar"],
    ("mang", "tout"): ["snow", "pea"],
    ("plain", "flour"): ["all", "purpos", "flour"],
    ("singl", "cream"): ["light", "cream"],
    ("haa", "avocado"): ["hass", "avocado"],
    ("broad", "bean"): ["fava", "bean"],
    ("self", "rais"): ["self", "rise"],
    ("appl", "sauc"): ["applesauc"],
}
FDC_TOKEN_SUBSTITUTIONS: dict[str, str] = {
    "aubergin": "eggplant",
    "beetroot": "beet",
    "capsicum": "bell",
    "chile": "chili",
    "chilli": "chili",
    "coriand": "cilantro",
    "cornflour": "cornstarch",
    "courgett": "zucchini",
    "filo": "phyllo",
    "gherkin": "pickl",
    "mangetout": "snowpea",
    "mint": "spearmint",
    "prawn": "shrimp",
    "puré": "pure",
    "rocket": "arugula",
    "swede": "rutabaga",
    "yoghurt": "yogurt",
    "demerara": "turbinado",  # i.e. sugar
    "gruyèr": "gruyer",  # Gruyère cheese
}
FDC_TOKEN_TO_PHRASE_SUBSTITUTIONS: dict[str, list[str]] = {
    "lemongrass": ["lemon", "grass"],
    "low-sodium": ["low", "sodium"],
    "long-grain": ["long", "grain"],
    "medium-grain": ["medium", "grain"],
    "short-grain": ["short", "grain"],
    "bone-in": ["bone", "in"],
    "water": ["tap", "water"],
    "beansprout": ["bean", "sprout"],
    "breadcrumb": ["bread", "crumb"],
}

# Types of pasta that should be normalised to "pasta, dry". The names are stemmed.
# Note that spaghetti is excluded because it can also refer to a type of squash.
PASTA_TYPES = [
    "bucatini",
    "conchigli",  # conchiglie
    "ditalini",
    "farfall",  # farfalle
    "fettuccin",  # fettuccine
    "fusilli",
    "gemelli",
    "lasagn",  # lasagne
    "lasagna",
    "linguin",  # linguine
    "macaroni",
    "orecchiett",  # orecchiette
    "orzo",
    "paccheri",
    "pappardell",  # pappardelle
    "penn",  # penne
    "rigatoni",
    "rotini",
    "stellin",  # stelline
    "tagliatell",  # tagliatelle
]
for type_ in PASTA_TYPES:
    FDC_TOKEN_TO_PHRASE_SUBSTITUTIONS[type_] = ["pasta", "dri"]


# Every token that can trigger a substitution above. Most tokens are not in here, which
# lets `normalise_spelling` skip all of its substitution lookups for them.
_SUBSTITUTION_TRIGGERS: frozenset[str] = frozenset(
    {phrase[0] for phrase in FDC_PHRASE_SUBSTITUTIONS}
    | FDC_TOKEN_SUBSTITUTIONS.keys()
    | FDC_TOKEN_TO_PHRASE_SUBSTITUTIONS.keys()
)


def _strip_accents(token: str) -> str:
    """
    Strip accents (all combining unicode characters) from a unicode string.

    Parameters
    ----------
    token : str
        Token to strip accents from.

    Returns
    -------
    str
        Token stripped of accents.

    Examples
    --------
    >>> strip_accents("créme")
    creme

    >>> strip_accents("fraîche")
    fraiche
    """
    ndf_string = unicodedata.normalize("NFD", token)
    return "".join(char for char in ndf_string if unicodedata.category(char) != "Mn")


def _clean_token(token: str) -> str:
    """Clean token by stripping accents and symbols.

    Parameters
    ----------
    token : str
        Token to clean.

    Returns
    -------
    str
        Cleaned token.
    """
    if token.isascii():
        return token

    token = _strip_accents(token)
    for symbol in "®©™":
        token = token.replace(symbol, "")

    return token


def normalise_spelling(tokens: list[IngredientToken]) -> list[IngredientToken]:
    """Normalise spelling in `tokens` to standard spellings used in FDC ingredient
    descriptions.

    This includes substitution of certain ingredients to use the FDC version e.g.
    courgette -> zucchini; coriander -> cilantro.

    Additionally, diacritics are removed, as are letter like symbols e.g. ®

    Parameters
    ----------
    tokens : list[IngredientToken]
        List of stemmed tokens.

    Returns
    -------
    list[IngredientToken]
        List of tokens with spelling normalised.
    """
    normalised_tokens = []
    idx = 0
    n_tokens = len(tokens)

    while idx < n_tokens:
        ing_token = tokens[idx]
        token = _clean_token(ing_token.token.lower())

        if token not in _SUBSTITUTION_TRIGGERS:
            # If this token does not trigger a substitution, skip forwards
            if ing_token.token.isascii():
                # Avoid re-instantiating IngredientText object if we're not making any
                # changes and the token doesn't need cleaning.
                normalised_tokens.append(ing_token)
            else:
                # We want to retain the original capitalisation of the token, so we have
                # to call _clean_token on ing_token.token.
                normalised_tokens.append(
                    IngredientToken(_clean_token(ing_token.token), ing_token.pos_tag)
                )

            idx += 1
            # Skip the rest of this loop because there are no substitutions to make.
            continue

        next_token = (
            _clean_token(tokens[idx + 1].token.lower()) if idx < n_tokens - 1 else ""
        )
        if (token, next_token) in FDC_PHRASE_SUBSTITUTIONS:
            normalised_tokens.extend(
                [
                    IngredientToken(t, ing_token.pos_tag)
                    for t in FDC_PHRASE_SUBSTITUTIONS[(token, next_token)]
                ]
            )
            idx += 2
        elif token in FDC_TOKEN_TO_PHRASE_SUBSTITUTIONS:
            normalised_tokens.extend(
                [
                    IngredientToken(t, ing_token.pos_tag)
                    for t in FDC_TOKEN_TO_PHRASE_SUBSTITUTIONS[token]
                ]
            )
            idx += 1
        elif token in FDC_TOKEN_SUBSTITUTIONS:
            normalised_tokens.append(
                IngredientToken(FDC_TOKEN_SUBSTITUTIONS[token], ing_token.pos_tag)
            )
            idx += 1
        else:
            # If we got here then the first token matched the first part of a phrase
            # substitution matched, but the whole phrase was not matched.
            # We want to retain the original capitalisation of the token, so we have
            # to call _clean_token on ing_token.token.
            normalised_tokens.append(
                IngredientToken(_clean_token(ing_token.token), ing_token.pos_tag)
            )
            idx += 1

    if normalised_tokens != tokens:
        norm_tokens = [t.token for t in normalised_tokens]
        logger.debug("Normalised '%s' to '%s'.", [t.token for t in tokens], norm_tokens)

    return normalised_tokens


@lru_cache(maxsize=2000)
def _prepare_token(token: str, pos_tag: str) -> tuple[IngredientToken, ...]:
    """Prepare single token for use with embeddings model.

    This involves obtaining the stem for the token and discarding tokens which are
    numeric, which are punctuation, or which are in STOP_WORDS.

    This function is cached based on the (token, pos_tag) pair because this function
    is called for each entry in the FDC ingredients list, which contains many repeated
    tokens.

    Parameters
    ----------
    token : str
        Token text.
    pos_tag : str
        Part of speech tag for token.

    Returns
    -------
    list[IngredientToken]
        Prepared tokens.
    """
    # Split tokens on hyphens
    if "-" in token:
        token_parts = [t for t in token.split("-") if t]

        # Special case: if the last token part ends with %, then for each numeric
        # part of the token, also append % to them to.
        # This to handle ranges like 60-69%, which appear in the FDC database,
        # without discarding the lower end of the range below.
        if token_parts and token_parts[-1].endswith("%"):
            for i in range(len(token_parts) - 1):
                if token_parts[i].isnumeric():
                    token_parts[i] = token_parts[i] + "%"

    else:
        token_parts = [token]

    return tuple(
        IngredientToken(stem(part.lower()), pos_tag)
        for part in token_parts
        if not part.isnumeric()
        and not part.isspace()
        and part not in string.punctuation
        and len(part) > 1
    )


@lru_cache(maxsize=512)
def prepare_tokens(tokens: tuple[IngredientToken, ...]) -> tuple[IngredientToken, ...]:
    """Prepare tokens for use with embeddings model.

    This involves obtaining the stem for the token and discarding tokens which are
    numeric, which are punctuation, or which are in STOP_WORDS.

    A tuple is returned to avoid inadvertent modification of the return value, which
    would also modify the cache.

    Parameters
    ----------
    tokens : tuple[IngredientToken, ...]
        Tuple of tokens.

    Returns
    -------
    tuple[IngredientToken, ...]
        Prepared tokens.
    """
    # Split tokens on hyphens
    prepared_tokens = []
    for token, tag in tokens:
        prepared_tokens.extend(_prepare_token(token, tag))

    return tuple(normalise_spelling(prepared_tokens))


@lru_cache
def load_fdc_ingredients() -> list[FDCIngredient]:
    """Cached function for loading FDC ingredients from CSV.

    Returns
    -------
    list[FDCIngredient]
        List of FDC ingredients.
    """
    logger = logging.getLogger("ingredient-parser.fdc")
    tagger = load_pos_tagger_model()

    foundation_foods = []
    with as_file(files(__package__).joinpath("..", "data/fdc_ingredients.csv.gz")) as p:
        with gzip.open(p, "rt") as f, tagger.cache_context() as t:
            logger.debug("Loading FDC ingredients: 'fdc_ingredients.csv.gz'.")
            reader = csv.DictReader(f)
            for row in reader:
                tokenized_description = tokenize_fdc_description(
                    row["description"], t.tag_with_cache
                )
                if not tokenized_description.embedding_tokens:
                    logger.debug(
                        "'%s' has no tokens in embedding vocabulary.",
                        row["description"],
                    )
                    continue
                foundation_foods.append(
                    FDCIngredient(
                        fdc_id=int(row["fdc_id"]),
                        data_type=row["data_type"],
                        description=row["description"],
                        fdc_category=row["fdc_category"],
                        cluster=row["cluster"],
                        tokens=tokenized_description.tokens,
                        pos_tags=tokenized_description.pos_tags,
                        embedding_tokens=tokenized_description.embedding_tokens,
                        embedding_pos_tags=tokenized_description.embedding_pos_tags,
                        embedding_weights=tokenized_description.embedding_weights,
                    )
                )

    logger.debug("Loaded %d FDC ingredients.", len(foundation_foods))
    return foundation_foods


def tokenize_fdc_description(
    description: str, tagger: Callable[[list[str]], list[tuple[str, str]]]
) -> TokenizedFDCDescription:
    """Tokenize FDC ingredient description, returning tokens and weight for each token.

    Tokens that are not compatible with the embeddings are discarded.

    Weights are calculated using a 1e-3 subtraction based on the number of phrases in
    the description. Each phrase is determined by the position of commas and later
    phrases have lower weights. For example

    Oil,   olive,    extra   light
    1     1-(1e-3) 1-(2e-3) 1-(2e-3)

    Negated tokens are given a weight of 0. These are tokens that occur in a phrase
    after a token such as "no", "not", "without".

    Tokens with reduced relevant have their weight reduced by 0.5. These are tokens that
    occur in a phrase after a token such as "with", indicating that they are not the
    main ingredient the description is referring to.

    Parameters
    ----------
    description : str
        FDC description to tokenize.
    tagger : Callable[[list[str]], list[tuple[str, str]]]
        Function to tag tokens with parts of speech.

    Returns
    -------
    TokenizedFDCDescription
    """
    embeddings = load_embeddings_model()
    tagged_tokens = tagger(tokenize(description.lower()))

    # Split tokenized description into phrases, separated by commas.
    phrases: list[list[IngredientToken]] = []
    current_phrase: list[IngredientToken] = []
    for tok, tag in tagged_tokens:
        if tok == ",":
            if current_phrase:
                phrases.append(current_phrase)
                current_phrase = []
        else:
            current_phrase.append(IngredientToken(tok, tag))
    if current_phrase:
        phrases.append(current_phrase)

    prepared_tokens = []
    embedding_weights = []
    prepared_embedding_tokens = []
    prepared_embedding_pos_tags = []
    for phrase_count, phrase in enumerate(phrases):
        prepared_phrase = prepare_tokens(tuple(phrase))
        prepared_tokens.extend(prepared_phrase)

        phrase_toks = [t.token for t in prepared_phrase if t.token in embeddings]
        phrase_tags = [t.pos_tag for t in prepared_phrase if t.token in embeddings]
        phrase_weights = [1.0 - phrase_count * 1e-3] * len(phrase_toks)

        # Check for negated tokens and set weight to 0.
        for neg in NEGATION_TOKENS:
            if neg in phrase_toks:
                # Include negation token negated_tokens set since it won't hold any
                # further relevant semantic information.
                for neg_idx in range(phrase_toks.index(neg), len(phrase_toks)):
                    phrase_weights[neg_idx] = 0

        # Check for tokens that indicate reduced relevance and reduce their weight
        for rr in REDUCED_RELEVANCE_TOKENS:
            if rr in phrase_toks:
                for rr_idx in range(phrase_toks.index(rr), len(phrase_toks)):
                    phrase_weights[rr_idx] = max(phrase_weights[rr_idx] - 0.5, 0)

        prepared_embedding_tokens.extend(phrase_toks)
        prepared_embedding_pos_tags.extend(phrase_tags)
        embedding_weights.extend(phrase_weights)

    return TokenizedFDCDescription(
        tokens=[t.token for t in prepared_tokens],
        pos_tags=[t.pos_tag for t in prepared_tokens],
        embedding_tokens=prepared_embedding_tokens,
        embedding_pos_tags=prepared_embedding_pos_tags,
        embedding_weights=embedding_weights,
    )


def is_mixture_phrase(tokens: list[IngredientToken]) -> bool:
    """Return True if phrase starts with "a mixture", "a mix", "a combination" etc.

    Parameters
    ----------
    phrase_indices : tuple[int, ...]
        Indices of tokens within name_idx list.
    name_idx : list[int]
        List of token indices for tokens with NAME label.

    Returns
    -------
    bool
        True if phrase is mixture phrase, else False.
    """
    phrase = tuple(t.token for t in tokens[:2])
    if phrase in MIXTURE_PHRASES:
        return True

    return False


def strip_ambiguous_leading_adjectives(
    tokens: list[IngredientToken],
) -> list[IngredientToken]:
    """Strip ambiguous leading adjectives from list of tokens.

    Ambiguous adjectives are adjectives like "hot" which could refer to temperature or
    spiciness. In this example, when referring to temperature the matchers will confuse
    it with the spiciness meaning and return incorrect matches.

    If all tokens are ambiguous adjectives, return original list rather than return
    an empty list.

    Parameters
    ----------
    tokens : list[IngredientToken]
        List of tokens.

    Returns
    -------
    list[IngredientToken]
        List of tokens.

    Examples
    --------
    >>> strip_ambiguous_leading_adjectives(
        ["hot", "chicken", "stock"], ["JJ", "NN", "NN"]
    )
    ["chicken", "stock"]
    """
    original_tokens = tokens
    while tokens[0].pos_tag.startswith("J") and tokens[0].token in AMBIGUOUS_ADJECTIVES:
        tokens = tokens[1:]

        if not tokens:
            break

    if not tokens:
        return original_tokens

    return tokens


def top_k_indices(
    array: np.ndarray, top_k: int, *, bigger_is_better: bool
) -> np.ndarray:
    """Return the ordered indices of the top_k elements of array.

    If bigger_is_better = True, the returned elements are the indices of the top_k
    highest values, with the index of largest first.
    If bigger_is_better = True, the returned elements are the indices of the top_k
    lowest values, with the index of smallest first.

    Important: This function does guarantee the returned array has exactly top_k
    elements. If there are multiple elements of the input array that have the same value
    as the top_kth element, then they will all be included.

    Parameters
    ----------
    array : np.ndarray
        Array of values to return the indices of the top_k values of
    top_k : int
        Nominal number of elements to return.
    bigger_is_better : bool
        If True, order largest to smallest.
        If False, order smallest to largest.

    Returns
    -------
    np.ndarray
        Sorted indices of input array for top_k elements.
    """
    if array.size == 0:
        return np.array([], dtype=np.intp)

    top_k = min(top_k, array.size)

    if bigger_is_better:
        array = -array

    # Partition on the top_kth element, which gives the index of the top_kth score
    # at the top_kth position. Use this to get the cut-off score. We'll discard
    # everything that has a score above this value.
    partition = np.argpartition(array, top_k - 1)
    cutoff = array[partition[top_k - 1]]

    # Keep all scores less than or equal to the cut-off.
    # Note that this may mean there are more than top_k indices in this array, if
    # there are multiple FDC ingredients with the same score as the top_kth.
    # We assume that the number of tied results is small and therefore has a
    # negligible effect.
    top_indices = np.flatnonzero(array <= cutoff)

    # Now we sort the scores we kept.
    # Use -scores so they are sorted in descending order.
    order = top_indices[np.argsort(array[top_indices], kind="stable")]
    return order

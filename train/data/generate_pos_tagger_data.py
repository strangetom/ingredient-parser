#!/usr/bin/env python3

import csv
import json
import sqlite3
from collections import defaultdict
from pathlib import Path

import spacy
import tqdm
from spacy.tokens import Doc

from ingredient_parser._common import is_float
from ingredient_parser.en import PreProcessor
from ingredient_parser.en._tokenize import (
    FULL_STOP_TOKENISER,
    PUNCTUATION_TOKENISER,
    TRAILING_FULL_STOP,
    WHITESPACE_TOKENISER,
)
from ingredient_parser.en._utils import is_numeric

sqlite3.register_adapter(list, json.dumps)


CSVS = [
    "bbc/bbc-ingredients-snapshot-2017.csv",
    "cookstr/cookstr-ingredients-snapshot-2017.csv",
    "nytimes/nyt-ingredients-snapshot-2015.csv",
    "allrecipes/allrecipes-ingredients-snapshot-2017.csv",
    "tastecooking/tastecooking-ingredients-snapshot-2024.csv",
    "manual/manual-ingredients.csv",
    "bonappetit/ba-ingredients.csv",
]

Token = tuple[str, bool]


def combine_and_or(tokens: list[Token]) -> list[Token]:
    """Combine ["and", "/", "or"] into a single token.
 
    This function retains the case of the original tokens. The combined token takes
    the followed-by-space flag of the final "or" token.
 
    Parameters
    ----------
    tokens : list[tuple[str, bool]]
        List of (token, followed_by_space) pairs.
 
    Returns
    -------
    list[tuple[str, bool]]
        Input tokens with any instances of and/or combined into a single token.
 
    Examples
    --------
    >>> combine_and_or([("beef", True), ("and", False), ("/", False), ("or", True), \
("chicken", False)])
    [('beef', True), ('and/or', True), ('chicken', False)]
 
    >>> combine_and_or([("1-2", True), ("bananas", False), (":", True), ("as", False)])
    [('1-2', True), ('bananas', False), (':', True), ('as', False)]
    """
    combined = []
    n = len(tokens)
    i = 0
    while i < n:
        if (
            tokens[i][0].lower() == "and"
            and i + 2 < n
            and tokens[i + 1][0] == "/"
            and tokens[i + 2][0].lower() == "or"
        ):
            combined.append((tokens[i][0] + "/" + tokens[i + 2][0], tokens[i + 2][1]))
            i += 3
        else:
            combined.append(tokens[i])
            i += 1

    return combined


def combine_no_number(tokens: list[Token]) -> list[Token]:
    """Combine "No." followed by a number into a single token.
 
    This function retains the case of the original tokens. The combined token takes
    the followed-by-space flag of the number token.
 
    Parameters
    ----------
    tokens : list[Token]
        List of (token, followed_by_space) pairs.
 
    Returns
    -------
    list[Token]
        Input tokens with any instances of No. followed by number combined into a single
        token.
 
    Examples
    --------
    >>> combine_no_number([("teaspoon", True), ("No.", True), ("1", True), \
("curing", False)])
    [('teaspoon', True), ('No. 1', True), ('curing', False)]
    """
    combined = []
    n = len(tokens)
    i = 0
    while i < n:
        if tokens[i][0].lower() == "no." and i + 1 < n and is_float(tokens[i + 1][0]):
            combined.append((tokens[i][0] + " " + tokens[i + 1][0], tokens[i + 1][1]))
            i += 2
        else:
            combined.append(tokens[i])
            i += 1

    return combined


def split_full_stops(tokens: list[Token]) -> list[Token]:
    """Split full stop from the end of a token.

    The full stop is not split from the end of a token if it preceded by a full stop
    then a word character, for example "U.S." does not have the trailing full stop
    split.

    When a token is split, the pieces before the last one are flagged as not followed by
    space (they were directly adjacent in the original text), and the last piece keeps
    the original token's flag.

    Parameters
    ----------
    tokens : list[Token]
        List of (token, followed_by_space) pairs.

    Returns
    -------
    list[Token]
        Input token with trailing full stops split from tokens.

    Examples
    --------
    >>> split_full_stops([("garnish.", False)])
    [('garnish', False), ('.', False)]

    >>> split_full_stops([("garnish.", True), ("now", False)])
    [('garnish', False), ('.', True), ('now', False)]

    >>> split_full_stops([("U.S.", True), ("beef", False)])
    [('U.S.', True), ('beef', False)]
    """
    split: list[Token] = []
    for text, space in tokens:
        if text.endswith("."):
            parts = [t for t in FULL_STOP_TOKENISER.split(text) if t]
            split.extend((t, False) for t in parts[:-1])
            split.append((parts[-1], space))
        else:
            split.append((text, space))

    return split


def tokenize(sentence: str) -> list[Token]:
    """Tokenise an ingredient sentence.
 
    The sentence is split on white space characters into a list of tokens.
    If any of these tokens contains of the punctuation marks captured by
    PUNCTUATION_TOKENISER, these are then split and isolated as a separate token.
 
    Each token is returned together with a boolean flag that is True if the token is
    immediately followed by a white space character in the original sentence, and
    False otherwise. A token at the very end of the sentence is only flagged True if
    the sentence has trailing white space.
 
    Empty tokens are never returned.

    NOTE
    This is a customised version of the tokenizer in ingredient_parser that returns
    tokens as a tuple of (str, bool), where the bool indicates if the token is followed
    by white space.
    This is required to define a custom tokenizer for use in a spaCy pipeline.
 
    Parameters
    ----------
    sentence : str
        Ingredient sentence to tokenize.
 
    Returns
    -------
    list[Token]
        List of (token, followed_by_space) pairs from sentence.
 
    Examples
    --------
    >>> tokenize("2 cups (500 ml) milk")
    [('2', True), ('cups', True), ('(', False), ('500', True), ('ml', False), \
(')', True), ('milk', False)]
 
    >>> tokenize("1-2 mashed bananas: as ripe as possible")
    [('1-2', True), ('mashed', True), ('bananas', False), (':', True), ('as', True), \
('ripe', True), ('as', True), ('possible', False)]
 
    >>> tokenize("1.5 kg bananas, mashed")
    [('1.5', True), ('kg', True), ('bananas', False), (',', True), ('mashed', False)]
 
    >>> tokenize("Freshly grated Parmesan cheese, for garnish.")
    [('Freshly', True), ('grated', True), ('Parmesan', True), ('cheese', False), \
(',', True), ('for', True), ('garnish', False), ('.', False)]
 
    >>> tokenize("2 onions, finely chopped*")
    [('2', True), ('onions', False), (',', True), ('finely', True), \
('chopped', False), ('*', False)]
 
    >>> tokenize("2 cups beef and/or chicken stock")
    [('2', True), ('cups', True), ('beef', True), ('and/or', True), \
('chicken', True), ('stock', False)]
    """
    # Split on white space, using finditer so we know where each white space delimited
    # token ends in the original sentence. Punctuation is then split out of each of
    # these tokens. Pieces of a token that were split apart were directly adjacent in
    # the sentence, so are not followed by a space; only the last piece takes the
    # flag for the original token, which is followed by white space unless it is at
    # the very end of the sentence (\S+ is greedy, so anything after it is white space).
    n = len(sentence)
    tokens: list[Token] = []
    for match in WHITESPACE_TOKENISER.finditer(sentence):
        pieces = [p for p in PUNCTUATION_TOKENISER.split(match.group()) if p]
        tokens.extend((p, False) for p in pieces[:-1])
        tokens.append((pieces[-1], match.end() < n))

    if "/" in sentence:
        # Recombine "and/or" into a single token.
        tokens = combine_and_or(tokens)

    if "no." in sentence.lower():
        # Recombine "No. 1" and similar into a single token.
        tokens = combine_no_number(tokens)

    if TRAILING_FULL_STOP.search(" ".join(text for text, _ in tokens)):
        # Second pass to separate full stops from end of tokens, but only if we have
        # detected a full stop followed by a space or the end of the string.
        # Otherwise there's no need to do anything. The check is run on the tokens
        # joined by spaces, rather than on the sentence, so that a full stop followed
        # by punctuation, e.g. "(garnish.)", is detected as it was originally.
        tokens = split_full_stops(tokens)

    return tokens


class CustomTokenizer:
    def __init__(self, vocab):
        self.vocab = vocab

    def __call__(self, sentence: str) -> Doc:
        """Custom tokenizer that calls the modified version of ingredient_parser's
        tokenize function.

        Parameters
        ----------
        sentence : str
            Sentence to tokenize.

        Returns
        -------
        Doc
            Tokenized sentences as a spaCy.tokens.Doc object.
        """
        tokens, spaces = zip(*tokenize(sentence))
        return Doc(self.vocab, words=list(tokens), spaces=list(spaces))


NOUN_TAGS = frozenset({"NN", "NNS", "NNP", "NNPS", "FW"})
SKIP_TAGS = frozenset({"JJ", "JJR", "JJS", "VBN", "RB", "CC", "HYPH", "CD", ","})
FIXABLE = frozenset({"VBN", "VBD"})
AUX = frozenset(
    {"be", "is", "are", "was", "were", "been", "being", "has", "have", "had"}
)


def fix_past_participial_adjectives(
    tokens: list[str],
    tags: list[str],
    lexicon: set[str],
    original_sentence: str,
    log_unknown: defaultdict[str, list[str]] | None = None,
) -> list[str]:
    """Fix the tag for past participial verbs that modify nouns and should be tagged as
    adjectives.

    Past participial verbs (e.g. cooked, roasted, frozen) that are precede nouns should
    be tagged as adjectives (JJ) rather than VBN. For example:
    * 2 cooked red peppers -> "cooked" is an adjective
    * 1 bag frozen peas -> "frozen" is an adjective

    This function changes the tag of a token from VBN or VBD to JJ if
    1. The token is in the provided lexicon.
    2. There is a noun to the right of it in the sentence (skipping tags in SKIP_TAGS).
    3. The token is not immediately preceded by a form of "to have" or "to be".

    Parameters
    ----------
    tokens : list[str]
        Ingredient sentence tokens.
    tags : list[str]
        Ingredient sentence tags.
    lexicon : set[str]
        Set of known part participial verbs that should be retagged as JJ.
    original_sentence : str
        Original sentence, added to log_unknown.
    log_unknown : defaultdict[str, list[str]] | None, optional
        If a defaultdict is provided, log the sentences containing VBN/VDB that satisfy
        all the above conditions except the token being in the lexicon.

    Returns
    -------
    list[str]
        Corrected tags for sentence.
    """
    for i, (tok, tag) in enumerate(zip(tokens, tags)):
        # Skip over token/tag where there's nothing to do.
        if tag not in FIXABLE:
            continue
        if i > 0 and tokens[i - 1].lower() in AUX:
            continue

        # Scan right past modifiers to find the head noun
        j = i + 1
        while j < len(tokens) and tags[j] in SKIP_TAGS:
            j += 1

        prenominal = j < len(tokens) and tags[j] in NOUN_TAGS
        if not prenominal:
            # If there's not a noun following the tag we're trying to fix
            # (after skipping tags in SKIP_TAGS), the skip this too.
            continue

        tok_after_hyphen = None
        if "-" in tok:
            # To avoid having the specify all the possible instances of hyphenated verbs
            # that need fixing, the lexicon only includes the part after the hyphen e.g.
            # "-cured", "-flavoured".
            # If a token is hyphenated, we need to extract the sub-token after the
            # hyphen to check for membership in the lexicon.
            tok_after_hyphen = "-" + tok.lower().split("-")[-1]

        if tok.lower() in lexicon or tok_after_hyphen in lexicon:
            tags[i] = "JJ"
        elif log_unknown is not None:
            log_unknown[tok.lower()].append(original_sentence)

    return tags


def load_verb_lexicon(base_path: Path) -> set[str]:
    """Load lexicon of past participle verbs from file.

    Returns
    -------
    set[str]
        Set of past participle verbs.
    """
    with open(base_path / "past_participial_verb_lexicon.txt") as f:
        return set(f.read().splitlines())


def load_single_tag_lexicon(base_path: Path) -> dict[str, str]:
    """Load lexicon of tokens that always have a single tag from file.

    Each line of the lexicon is a comma separated token and tag.

    Returns
    -------
    dict[str, str]
        Dict of {token: tag} pairs.
    """
    with open(base_path / "single_tag_lexicon.txt") as f:
        pairs = [line.split(",") for line in f.read().splitlines()]
        return {token: tag for token, tag in pairs}


def fix_hyphen_style_tags(tokens: list[str], tags: list[str]) -> list[str]:
    """Force tag for hyphenated words ending in "-style" to JJ.

    Examples: Thai-style, home-style, Italian-style, Dijon-style, country-style.
    The spaCy tagger sometimes tags these as NN or NNP.

    Parameters
    ----------
    tokens : list[str]
        Ingredient sentence tokens.
    tags : list[str]
        Ingredient sentence tags

    Returns
    -------
    list[str]
        Corrected tags for sentence.
    """
    corrected_tags = []
    for token, tag in zip(tokens, tags):
        if token.lower().endswith("-style"):
            corrected_tags.append("JJ")
        else:
            corrected_tags.append(tag)

    return corrected_tags


def fix_token_pair_tags(tokens: list[str], tags: list[str]) -> list[str]:
    """Fix tags for incorrectly tagged token pairs.

    Parameters
    ----------
    tokens : list[str]
        Ingredient sentence tokens.
    tags : list[str]
        Ingredient sentence tags

    Returns
    -------
    list[str]
        Corrected tags for sentence.
    """
    fixable = {
        # e.g. "1 (24 fluid ounce) can evaporated milk", "fluid" is tagged as JJ not NN.
        ("fluid", "ounce"): ["NN", "NN"],
        ("fl", "oz"): ["NN", "NN"],
        # e.g. "1 (24 fluid ounce) can evaporated milk", "can" is tagged as MD not NN.
        (")", "can"): ["-RBR-", "NN"],
        # e.g. 2 (15 ounce) cans cut yams, drained (reserve liquid),
        # "reserve" is tagged as NN instead of VB.
        ("reserve", "liquid"): ["VB", "NN"],
        # e.g. "3 pounds beef round or sirloin"
        ("beef", "round"): ["NN", "NN"],
        # e.g. "1 1/2 pounds top round or sirloin"
        ("top", "round"): ["NN", "NN"],
    }

    corrected_tags = []
    idx = 0
    while idx < len(tokens):
        if idx == len(tokens) - 1:
            # Can't have a pair because this is the last token.
            corrected_tags.append(tags[idx])
            break

        pair = (tokens[idx], tokens[idx + 1])
        if pair in fixable:
            corrected_tags.extend(fixable[pair])
            idx += 2
        else:
            corrected_tags.append(tags[idx])
            idx += 1

    return corrected_tags


def fix_single_token_tags(
    tokens: list[str], tags: list[str], single_tag_lexicon: dict[str, str]
) -> list[str]:
    """Fix tags for incorrectly tagged tokens that always have a single tag, regardless
    of context.

    Parameters
    ----------
    tokens : list[str]
        Ingredient sentence tokens.
    tags : list[str]
        Ingredient sentence tags
    single_tag_lexicon : dict[str, str]
        Dict of {token: tag} pairs for single tokens that always have the same tag.

    Returns
    -------
    list[str]
        Corrected tags for sentence.
    """
    corrected_tags = []
    for token, tag in zip(tokens, tags):
        if token in single_tag_lexicon:
            corrected_tags.append(single_tag_lexicon[token])
        else:
            corrected_tags.append(tag)

    return corrected_tags


if __name__ == "__main__":
    base_path = Path("train/data")
    # Load recipe ingredient sentences from CSV files and normalise them.
    # Keep the original sentence and the normalized sentence:
    #     The original sentence is stored in the database.
    #     The normalised sentence is parsed.
    # We only keep unique sentences.
    unique_sentences = set()
    for file in CSVS:
        with open(base_path / file) as f:
            print(f"Reading data from '{file}'.")
            reader = csv.reader(f)
            for row in reader:
                if row[0]:
                    sentence = PreProcessor(row[0]).sentence
                    unique_sentences.add((row[0], sentence))

    # Split into lists of original and normalized sentences.
    original, normalized = zip(*unique_sentences)
    original = list(original)
    normalized = list(normalized)

    pp_verb_lexicon = load_verb_lexicon(base_path)
    single_tag_lexicon = load_single_tag_lexicon(base_path)
    unknown_pp_verb_log = defaultdict(list)

    spacy.require_gpu()
    # Use spaCy's transformer model for highest accuracy.
    nlp = spacy.load("en_core_web_trf")
    # Add doc_cleaner to pipeline to keep GPU memory usage under control.
    nlp.add_pipe("doc_cleaner")
    # Replace default tokenizer with customised one.
    nlp.tokenizer = CustomTokenizer(nlp.vocab)

    training_data = []
    # Process in batches for speed.
    # Batch size chosen to comfortably fit in 4GB GPU memory.
    text_stream = nlp.pipe(normalized, batch_size=128)
    print("Parsing sentences...")
    for original_sentence, doc in tqdm.tqdm(
        zip(original, text_stream), total=len(unique_sentences)
    ):
        tokens = [t.text for t in doc]
        deps = [t.dep_ for t in doc]

        tags = []
        # Override part of speech tag for specific cases.
        for t, token in enumerate(doc):
            lower_text = token.text.lower()
            tag = token.tag_

            if is_numeric(token.text):
                # Specifically for fractions
                tag = "CD"
            elif lower_text in ["c", "g"]:
                # Special cases for c (cup) and g (gram).
                tag = "NN"
            elif lower_text == "e.g.":
                # Force "e.g." tag to preposition/subordinating conjunction .
                tag = "IN"
            elif lower_text == "/":
                # Force "/" to have SYM tag.
                tag = "SYM"
            elif lower_text == "in" and t > 0 and is_numeric(doc[t - 1].text):
                # If the text is "in" and the previous token is a number then this is
                # mostly likely to be the abbreviation of inches rather than the
                # preposition.
                tag = "NN"

            tags.append(tag)

        if "VBN" in tags or "VBD" in tags:
            tags = fix_past_participial_adjectives(
                tokens, tags, pp_verb_lexicon, original_sentence, unknown_pp_verb_log
            )
        tags = fix_hyphen_style_tags(tokens, tags)
        tags = fix_token_pair_tags(tokens, tags)
        tags = fix_single_token_tags(tokens, tags, single_tag_lexicon)

        training_data.append((original_sentence, tokens, tags, deps))

    # Store in database.
    db_path = base_path / "pos_deps.sqlite3"
    if not db_path.exists():
        with sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES) as conn:
            c = conn.cursor()
            c.execute("""CREATE TABLE "en" (
                            "id"    INTEGER,
                            "sentence"  TEXT NOT NULL,
                            "tokens"    JSON NOT NULL,
                            "tags"  JSON NOT NULL,
                            "deps"  JSON NOT NULL,
                            PRIMARY KEY("id")
                        )
            """)

    print(f"Storing parsed sentences in '{db_path}'.")
    with sqlite3.connect(db_path, detect_types=sqlite3.PARSE_DECLTYPES) as conn:
        c = conn.cursor()
        c.execute("DELETE FROM en")
        c.executemany(
            "INSERT INTO en (sentence, tokens, tags, deps) VALUES (?, ?, ?, ?)",
            training_data,
        )
    conn.close()

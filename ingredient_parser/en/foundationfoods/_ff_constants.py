#!/usr/bin/env python3

from ...dataclasses import FoundationFood

# Dict of ingredient name tokens that bypass the usual foundation food matching process.
# We do this because the embedding distance approach sometime gives poor results when
# the name we're trying to match only has one token.
# The tokens in the dict keys are stemmed.
FOUNDATION_FOOD_OVERRIDES: dict[tuple[str, ...], FoundationFood] = {
    ("salt",): FoundationFood(
        "Salt, table, iodized", 1.0, 746775, "Spices and Herbs", "foundation_food", 0
    ),
    (
        "sea",
        "salt",
    ): FoundationFood(
        "Salt, table, iodized", 1.0, 746775, "Spices and Herbs", "foundation_food", 0
    ),
    ("pepper",): FoundationFood(
        "Spices, pepper, black", 1.0, 170931, "Spices and Herbs", "sr_legacy_food", 0
    ),
    ("white", "pepper"): FoundationFood(
        "Spices, pepper, white", 1.0, 170933, "Spices and Herbs", "sr_legacy_food", 0
    ),
    ("egg",): FoundationFood(
        "Eggs, Grade A, Large, egg whole",
        1.0,
        748967,
        "Dairy and Egg Products",
        "foundation_food",
        0,
    ),
    ("butter",): FoundationFood(
        "Butter, stick, unsalted",
        1.0,
        789828,
        "Dairy and Egg Products",
        "foundation_food",
        0,
    ),
    ("all-purpos", "flour"): FoundationFood(
        "Flour, wheat, all-purpose, unenriched, unbleached",
        1.0,
        790018,
        "Cereal Grains and Pasta",
        "foundation_food",
        0,
    ),
    ("all", "purpos", "flour"): FoundationFood(
        "Flour, wheat, all-purpose, unenriched, unbleached",
        1.0,
        790018,
        "Cereal Grains and Pasta",
        "foundation_food",
        0,
    ),
    ("sugar",): FoundationFood(
        "Sugar, NFS",
        1.0,
        2710257,
        "Sugars and honey",
        "survey_fndds_food",
        0,
    ),
    ("caster", "sugar"): FoundationFood(
        "Sugar, NFS",
        1.0,
        2710257,
        "Sugars and honey",
        "survey_fndds_food",
        0,
    ),
    ("rice",): FoundationFood(
        "Rice, cooked, NFS",
        1.0,
        2708402,
        "Rice",
        "survey_fndds_food",
        0,
    ),
    ("dill",): FoundationFood(
        "Dill weed, fresh",
        1.0,
        172233,
        "Spices and Herbs",
        "sr_legacy_food",
        0,
    ),
}

# Define list of FDC ingredient clusters where the ingredient contained within could be
# raw. For many clusters, the ingredient cannot be raw so this lets us be more selective
# when applying the raw bias.
RAW_FOOD_CONTAINING_CLUSTERS = {
    "Alliums",
    "Beef",
    "Berries",
    "Brassicas",
    # "Candied, pickled and coated fruits",
    "Chilli peppers",
    "Citrus fruits",
    "Corn and starchy vegetables",
    "Culinary herbs",
    "Dried fruits",
    "Eggs",
    "Finfish",
    "Fish roe",
    "Fruits juices",
    "Grapes",
    "Green beans",
    "Lamb, veal and game",
    "Leafy vegetables",
    "Marine mammals",
    "Melons",
    "Mixed vegetables",
    "Mushrooms",
    "Nuts and seeds",
    "Olives",
    "Organ meats",
    "Other aquatic invertebrates",
    "Other vegetables",
    "Other/mixed fruits",
    # "Pickled vegetables",
    "Plantains",
    "Pome fruits",
    "Pork",
    "Potatoes and tubers",
    "Poultry",
    "Reptiles and amphibians",
    "Rhubarb",
    "Root vegetables",
    "Seaweed and algae",
    "Shellfish",
    "Spices",
    "Sprouts",
    "Squashes and pumpkins",
    "Stone fruits",
    "Sweet peppers",
    "Tomatoes",
    "Tropical fruits",
    "Vegetable juices",
}

# Verb stems, the presence of which indicates the food is not raw and therefore should
# not be biased towards a raw food.
NON_RAW_FOOD_VERB_STEMS = {
    "age",
    "bake",
    "black",
    "blanch",
    "boil",
    "brais",
    "brew",
    "broil",
    "butter",
    "can",
    "cook",
    "crisp",
    "cultur",
    "cure",
    "decaffein",
    "dehydr",
    "devil",
    "distil",
    "dri",
    "ferment",
    "flavor",
    "fortifi",
    "fresh",
    "fri",
    "grill",
    "ground",
    "heat",
    "hull",
    "microwav",
    "parboil",
    "pasteur",
    "pickl",
    "poach",
    "precook",
    "prepar",
    "preserv",
    "powder",
    "reconstitut",
    "refin",
    "refri",
    "reheat",
    "rehydr",
    "render",
    "roast",
    "simmer",
    "smoke",
    "soak",
    "spice",
    "steam",
    "stew",
    "toast",
    "unbak",
    "unsalt",
}
# Also include "raw" so we don't add if again if already present
NON_RAW_FOOD_VERB_STEMS.add("raw")

# Tokens that indicate following words are negated.
# NS = not specified.
NEGATION_TOKENS = {"no", "not", "without", "NS"}

# Tokens that indicate following words have reduced relevance to the ingredient
REDUCED_RELEVANCE_TOKENS = {"with", "on"}

# Ambiguous ingredient name adjectives
AMBIGUOUS_ADJECTIVES = [
    "hot",  # temperature/spiciness
    "cool",  # temperature/taste (e.g. cool mint)
    "strong",  # concentration (e.g. coffee)/gluten content (e.g. strong bread flour)
    "hard",  # texture (e.g. cheese)/alocholic (e.g. hard cider)
]

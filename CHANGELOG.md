# Changelog

### develop

* Raise `ValueError` instead of `IndexError` when parsing a sentence that is empty or only whitespace, or that is empty after normalisation (e.g. `($0.20)`, `&nbsp;`).

### 2.11.0

> [!IMPORTANT]
>
> NLTK's part of speech tagger weights are no longer required. If your application downloads the weights separately (e.g. into a docker container) then that is no longer required.

* Replace NLTK's part of speech tagger with a custom tagger trained specifically on recipe ingredient sentences. This part of speech tagger is smaller in size and more accurate, and does not require downloading the model weights separately. See the docs [here](https://ingredient-parser.readthedocs.io/en/latest/explanation/appendix/pos-tags.html) for more details.

* Further optimizations to the `PostProcessor` to improve execution performance.

* Reduce parser model size on disk by removing redundant information and optimizing data structure.

* Bugfixes:

  * Convert `gm` (grams) to a `pint.Unit` object (@[MaeIsGroovy](https://github.com/MaeIsGroovy))

  * Define custom units for specific can sizes (e.g. No. 1, No. 2 etc) and generic cans (with metric (400 g) and US customary (14.6 fl oz) versions) (@[yashBhosale](https://github.com/yashBhosale))
    * This functionality is controlled with the new `standard_cans` keyword argument for `parse_ingredient`, which is True by default. See the docs [here](https://ingredient-parser.readthedocs.io/en/latest/tutorials/options.html#standard-cans) for more details.

  * Don't attempt to find a foundation foods match for ingredient names that are mixture phrases (e.g. "a mix", "a mixture", "a combination").

  * Improve the long-standing issue of fractions being incorrectly joined to a preceding integer in sentences such as "1 1/2-inch thick slice bread", "2 1/4-ounce packages dried yeast".

### 2.10.0

* Recognise `shredded` as preparation in whole-chicken sentences regardless of word order, keeping `whole` in the ingredient name. (@[anthonypaddison](https://github.com/anthonypaddison))

* Make custom units fully case-sensitive and ensure that custom units are considered during preprocessing steps.

* Fix capitalised units being returned as strings instead of the appropriate `pint.Unit` object.

* Improve type hints for `parse_ingredient` arguments.

* Ensure custom units are recognised during multi-ingredient phrase detection.

* Various execution performance optimisations:

  | Release | `foundation_foods=False` (default) | `foundation_foods=True` |
  | ------- | ---------------------------------- | ----------------------- |
  | 2.10.0  | 1230 (1.6x faster)                 | 638 (11x faster)        |
  | 2.9.2   | 745                                | 58                      |

  (Values in table are sentences parsed per second.)

### 2.9.2

* If a unit can't be converted to a `pint.Unit` return the original unit instead of raising an exception. (@[anthonypaddison](https://github.com/anthonypaddison))

### 2.9.1

* Fix use of NumPy behaviour only present in the latest release (2.5.0). (@[yashBhosale](https://github.com/yashBhosale))

### 2.9.0

* Optimise performance for ~27% faster parsing:
  * Simplify and pre-compile regular expressions used when pluralising units. (@[yashBhosale](https://github.com/yashBhosale))
  * Optimise sentence structure feature calculation to avoid attempting to match sentences to the sentence structure patterns when they can never return a match.
* Convert fractions into the `text` field of `IngredientText` objects to Unicode fractions instead of plain text fractions.
* Improve how features are calculated for words that are units or sizes that have homonyms that aren't units or sizes e.g. clove (garlic clove vs the spice), gram (metric unit vs type of flour), medium (size vs qualifier).
* Correctly return separate amounts in sentences that contain an equivalent amount in parentheses e.g. 2 (250 ml) cups stock. (@[paulb-instacart](https://github.com/paulb-instacart))
* Fix bug where custom units containing capital letters would never match with sentence tokens.
  * Update [custom units docs](https://ingredient-parser.readthedocs.io/en/latest/tutorials/options.html#custom-units) to discuss using to the `custom_units` keyword argument to improve support for non-English languages.

### 2.8.0

* Bugfixes: 
  * Recognise T (tablespoon), Ts (tablespoons), t (teaspoon) and ts (teaspoons) as units.
  * Improve labelling of units specified in uppercase (e.g. TSP, TBS).
  * Improve labelling of "dessert spoons" as units.
  * Don't consider "rack" to be a unit in contexts like "racks of lamb".
  * Improve foundation food matching be stripping diacritics and letter-like symbols (e.g. ®©™) from ingredient names.
  * When loading the FDC data, do not discard the lower ends of percentage ranges in descriptions.
  * Fix exceptions raised is a token labelled as UNIT contained `"` or `'`.
  
* Update FDC data to 2026-04-30 release.

* Fully expand ingredient names that are split with a hyphen to indicate a common suffix e.g. "1 cup long- or short-grain rice" is expanded to "1 cup long-grain or short-grain rice".

* Improve accuracy for sentences containing multiple ingredient names.

### 2.7.0

> [!WARNING]
>
> This version drops python-crfsuite as a run-time dependency.

* Bugfix: `PreProcessor` no longer treats lean-grade percentage ratios (e.g. `80/20`, `85/15`, `93/7`; all sum to 100) as fractions. They now pass through tokenization as separate tokens (`80`, `/`, `20`) rather than being collapsed into a single `#X$Y` form. (@[MaximusCub](https://github.com/MaximusCub))
* Label trailing "raw" tokens after a comma as preparation instructions instead of part of the ingredient name. Affects USDA-style descriptions like "93% lean ground beef, raw". (@[MaximusCub](https://github.com/MaximusCub))
* Label length/dimensions as SIZE instead of a mixture of QTY/UNIT and COMMENT e.g. 6-inch tortillas will return a size of "6 inch" instead of an amount.
* Handle "X ounce can" compound unit pattern without leading count (@[MaximusClub](https://github.com/MaximusCub))
* Where an unit in a sentence does not have an explicit quantity, assign a quantity of 1 where reasonable to do so (i.e. the unit is singular and the sentence does not contain any indefinite quantifiers, such as "few", "some"). This is also applied to the sentences that follow the sizeable unit pattern but don't have a leading quantity (e.g. "15 oz can beans" will have the quantity of can set to 1).
* Ensure that `UnitSystem` is set to IMPERIAL for units of pounds, ounces when `volumetric_unit_system='imperial'`.
* Drop python-crfsuite as a run-time dependency (still required for development, however) by implemented the model inference in NumPy. This comes with a minor decrease to execution performance (~6%) and a minor improvement to model accuracy (~0.05%).
  * See the docs [here](https://ingredient-parser.readthedocs.io/en/latest/explanation/appendix/numpy-inference.html) for more details on the justification and the improvements this can enable.


## 2.6.0

* Add `custom_units` keyword argument to ``parse_ingredient`` that allow a dict of custom units to be provided to aid in identifying units. See the [docs](https://ingredient-parser.readthedocs.io/en/develop/tutorials/options.html#custom-units) for more details.
* Mark amounts described as "generous" as `APPROXIMATE=True` e.g. 6 generous cups water.
* Add part of speech based weighting in the uSIF ranker for FDC ingredient matching to increase the weight for nouns and decrease for verbs.

## 2.5.0

> [!WARNING]
>
> The `imperial_units` keyword argument for `parse_ingredient` is deprecated and will be removed at the next major release.
>
> Use the new `volumetric_units_system="imperial"` keyword argument for the same functionality.

* Improve execution and accuracy performance of the foundation foods matching functionality.

  * See the docs [here](https://ingredient-parser.readthedocs.io/en/latest/explanation/foundation.html ) for details on how this now works.

  * The execution performance is ~2.5x faster than in version 2.4.0.

* Add `volumetric_unit_system` keyword argument for `parse_ingredient` which allows for specifying unit system that will be used to volumetric units like cup, tablespoon etc. where there can are multiple options with slight differences in the volumes.
  
  * This replaced the `imperial_units` argument which will removed in a future release.
  * Supported options are `us_customary` (default), `imperial`, `metric` (for metric tablespoon, teaspoon definitions) , `australian` (for Australian pints, tablespoons), `japanese` (for Japanese cups).
  * See the docs [here](https://ingredient-parser.readthedocs.io/en/latest/tutorials/options.html#volumetric-units-system) for specific details.
  * The customised Pint units registry (`UREG`) that contains additional units relevant to cooking (such as metric cups and tablespoons, Japanese cups etc.) is also more easily importable.
  
  ```py
  from ingredient_parser import UREG
  ```
* Add `unit_system` attribute to `IngredientAmount` and `CompositeIngredientAmount` to indicate which unit system the amount uses. 

  * This is an Enum with the following values: METRIC, US_CUSTOMARY, IMPERIAL, AUSTRALIAN, JAPANESE, OTHER, NONE.

* Fix a bug where an exception was raised if quantity range ended with `x`  (e.g. `3-4x`).

* If an amount has `MULTIPLIER=True`, set `SINGULAR=True` for any immediately subsequent amounts.

## 2.4.0

### General

> [!WARNING]
>
> This release drops support for Python 3.10.

* Drop support for Python 3.10.
* Add support for Python 3.14.
* Require pint >= 0.25.0

### Processing

* Improve the part of speech tagging accuracy by extending the built-in `tagdict` in NLTK's part of speech tagger with ingredient specific entries.
* Add `name_index` field to `FoundationFood` objects. This field refers to the index of the matching name in the `ParsedIngredient.name` list.
  * The list of names and foundation foods are also guaranteed to be in the same order (although be aware that a name may not have a matching foundation food).
* Improve processing of names, particularly related to handling of punctuation at the beginning or end of the name.


## 2.3.0

> [!NOTE]
>
> This release only contains changes related to the development tools for this library. There are no changes to the functionality of the library.

### Development Tools

* Replace the labeler and webapp tools with a new tool ("webtools") written in react. Many thanks to @[mcioffi](https://github.com/mcioffi) for this contribution. Key functionality:

  * Parser, to display to parsed output of an input ingredient sentence.

  * Labeler, to edit the labelled training data or add new training data.

  * Trainer, to initiate training of models.

  See the [docs](https://ingredient-parser.readthedocs.io/en/develop/tutorials/webtools.html) for more information.
  
* When generated detailed results when model training (using `--detailed`) also generate a file detailing classification results for features.

## 2.2.0

### Foundation Foods:

* Bias foundation food matching to prefer "raw" FDC ingredients, but only if the ingredient name does not include any verbs that indicate the ingredient is not raw (e.g. "cooked").
* Normalise spelling of tokens in ingredient names to align with spelling used in FDC ingredient descriptions.
* Fix a bug where foundation foods were never calculated if `separate_names=False`.

### General

* Add logging to library, under the `ingredient-parser` namespace.

### Model

* Improve parser model performance with new features related to sentence structure, such as whether a token is part of an example phrase, a multi-ingredient phrase, or after the split in a compound sentence. See the [Feature Generation](https://ingredient-parser.readthedocs.io/en/latest/explanation/features.html) of the docs for more details.

### Processing

* Improve post processing of names to avoid returning multiple names if the name is split by a non-name token. For example, in the sentence "*8 fresh large basil leaves*", the name should be returned as "*fresh basil leaves*" and not as two separate names: "*fresh*", "*basil leaves*".

## 2.1.1

* Pin Pint version to 0.24.4, as future versions intend to drop support for Python 3.10.

## 2.1.0

> [!WARNING]
>
> This version replaces the floret dependency with NumPy.
> 
> NumPy was already a dependency of floret, so if you are upgrading from v2.0.0 there should be little impact.

* This release overhauls the foundation foods functionality so that ingredient names are matched to entries in the [Food Data Central](https://fdc.nal.usda.gov/) (FDC) database.

  * This update does not change the API. It adds additional fields to `FoundationFood` objects for FDC ID, category, and data type. The `text` field now returns the description for the matching FDC entry.

  * Beware that enabling this functionality causes the `parse_ingredient` function to be much slower than when disabled (default).

    |                      | foundation_foods=False (default) | foundation_foods=True |
    | -------------------- | -------------------------------- | --------------------- |
    | Sentences per second | ~1500                            | ~20                   |

  * This functionality works entirely offline.
  
  * See the [foundation foods](https://ingredient-parser.readthedocs.io/en/latest/explanation/foundation.html) page of the docs for specifics.

## 2.0.0

> [!Caution]
>
> This release contains some breaking changes

1. `ParsedIngredient.name` is now a list of `IngredientText` objects, or an empty list no name is identified.

2. The `quantity_fractions` optional keyword argument has been removed. `IngredientAmount.quantity` and `IngredientAmount.quantity_max` return `fractions.Fraction` objects. Conversion to `float` can be achieved by e.g.:

    ```python
    # Round to 3 decimal places
    round(float(quantity), 3)
    ```

3. New dependency: [floret](https://github.com/explosion/floret).

### Processing

* Identify where multiple alternative ingredients are given for the stated amount. For example

    ```python
    # Simple example
    >>> parse_ingredient("2 tbsp butter or olive oil").name
    [
      IngredientText(text='butter', confidence=0.983045, starting_index=2),
      IngredientText(text='olive oil', confidence=0.930385, starting_index=4)
    ]
    # Complex example
    >>> parse_ingredient("2 cups chicken or beef stock").name
    [
      IngredientText(text='chicken stock', confidence=0.776891, starting_index=2),
      IngredientText(text='beef stock', confidence=0.94334, starting_index=4)
    ]
    ```

    This is enabled by default, but can be disabled by setting `separate_ingredients=False` in `parse_ingredient`. If disabled, the `ParsedIngredient.name` field will be listing containing a single `IngredientText` object.

* Set `PREPARED_INGREDIENT` flag on amounts in cases like 

  > ... to yield 2 cups ...
  
* Add `convert_to(...)` function to `IngredientAmount`  and `CompositeIngredientAmount` dataclasses to convert the amount to the given units. Conversion between mass and volume is also supported using a default density (density of water) that can be changed.

  ```python
  >>> p = parse_ingredient("1 8 ounce can chopped tomatoes")
  >>> # Convert "8 ounce" to grams
  >>> p.amount[1].convert_to("g")
  IngredientAmount(quantity=Fraction(5669904625000001, 25000000000000),
                   quantity_max=Fraction(5669904625000001, 25000000000000),
                   unit=<Unit('gram')>,
                   text='226.80 gram',
                   confidence=0.999051,
                   starting_index=1,
                   APPROXIMATE=False,
                   SINGULAR=True,
                   RANGE=False,
                   MULTIPLIER=False,
                   PREPARED_INGREDIENT=False)
  
  >>> # Cannot convert where the quantity or unit is a string
  >>> p.amount[0].convert_to("g")
  TypeError: Cannot convert with string quantities or units.
  ```

  

### Model

* Include custom word embeddings as features used by the model. This requires a new dependency of the [floret](https://github.com/explosion/floret) library.

## 1.3.2

### Processing

* Fix bug that allowed fractions in the intermediate form (i.e. #1$2) to appear in the name, prep, comment, size, purpose fields of the `ParsedIngredient` output.

## 1.3.1

> [!WARNING]
>
> This version requires pint >=0.24.4

### General

* Support Python 3.13. Requires pint >= 0.24.4.

## 1.3

### Processing

* Various minor improvements to feature generation.

* Add PREPARED_INGREDIENT flag to IngredientAmount objects. This is used to indicate if the amount refers to the prepared ingredient (`PREPARED_INGREDIENT=True`) or the unprepared ingredient (`PREPARED_INGREDIENT=False`).

* Add `starting_index` attribute to IngredientText objects, indicating the index of the token that starts the IngredientText. 

* Improve detection of composite amounts in sentences.

* Add `quantity_fractions` keyword argument to `parse_ingredient`. When True, the `quantity` and `quantity_max` fields of `IngredientAmount` objects will be `fractions.Fraction` objects instead of floats. This allows fractions such as 1/3 to be represented exactly. The default behaviour is when `quantity_fractions=False`, where quantities are floats as previously. For Example

  ```python
  >>> parse_ingredient("1 1/3 cups flour").amount[0]
  IngredientAmount(
      quantity=1.333,
      quantity_max=1.333,
      unit=<Unit('cup')>, 
      text='1 1/3 cups', 
      ...
  )
  >>> parse_ingredient("1 1/3 cups flour", quantity_fractions=True).amount[0]
  IngredientAmount(
      quantity=Fraction(4, 3),
      quantity_max=Fraction(4, 3),
      unit=<Unit('cup')>,
      text='1 1/3 cups',
      ...
  )
  ```


### Model

* Addition of new dataset: tastecooking. This is a relatively small dataset, but includes a number of unique abbreviations for units and sizes.

## 1.2

### General

* New optional keyword argument to extract foundation foods from the ingredient name. Foundation foods are the fundamental item of food, excluding any qualifiers or descriptive adjectives, e.g. for the name `organic cucumber`, the foundation food is `cucumber`. 

  See https://ingredient-parser.readthedocs.io/en/latest/guide/foundation.html for additional details.

* Some minor post processing fixes.

## 1.1.2

Require NLTK >= 3.9.1, due to change in their resources format.

## 1.1.1

Revert upgrade to NLTK 3.8.2 after 3.8.2 removed from PyPI.

## 1.1

### General

Require NLTK >= 3.8.2 due to change in POS tagger weights format.

### Model

* Include new tokens features, which help improve performance:
  * Word shape (e.g. cheese -> xxxxxx; Cheese -> Xxxxxx)
  * N-gram (n=3, 4, 5) prefixes and suffixes of tokens
* Add 15,000 new sentences to training data from AllRecipes. This dataset includes lots of branded ingredients, which the existing datasets were quite light on.
* Tweaks to the model hyperparameters have yielded a model that is ~25% smaller, but with better performance than the previous model.

### Processing

* Change processing of numbers written as words (e.g. 'one', 'two' ). If the token is labelled as QTY, then the number will be converted to a digit (i.e. 'one' -> 1) or collapsed into a range (i.e. 'one or two' -> 1-2), otherwise the token is left unchanged.

## 1.0.1

> [!WARNING]
>
> This version requires NLTK >=3.8.2

NLTK 3.8.2 changes the file format (from pickle to json) of the weights used by the part of speech tagger used in this project, to address some security concerns. This patch updates the NLTK resource checks performed when `ingredient-parser` is imported to check for the new JSON files, and downloads them if they are not present. 

This version requires NLTK>=3.8.2.

## 1.0

### General

* Improve performance when tagging multiple sentences. For large numbers of sentences (>1000), the performance improvement is ~100x.

### Processing

* Extend support for composite amounts that have the form e.g. `1 cup plus 1 tablespoon` or `1 cup minus 1 tablespoon`. Previously the phrase `plus/minus 1 tablespoon` would be returned in the comment. Now the whole phrase is captured as a `CompositeAmount` object.
* Fix cases where the incorrect `pint.Unit` would be returned, caused by pint interpreting the unit as something else e.g. "pinch" -> "pico-inch".

## 0.1.0-beta11

### General

* Refactor package structure to make it more suitable for expansion to over languages. 

  **Note:** There aren't any plans to support other languages yet.

### Model

* Reduce duplication in training data
* Introduce PURPOSE label for tokens that describe the purpose of the ingredient, such as `for the dressing` and `for garnish`.
* Replace quantities with "!num" when determining the features for tokens so that the model doesn't need to learn all possible values quantities can take. This results in a small reduction in model size.

### Processing

* Various bug fixes to post-processing of tokens with labels NAME, COMMENT, PREP, PURPOSE, SIZE to correct punctuation and confidence calculations.
* Modification of tokenizer to split full stops from the end of tokens. This helps to model avoid treating "`token.`" and "`token`" as different cases to learn.
* Add fallback functionality to `parse_ingredient` for cases where none of the tokens are labelled as NAME. This will select name as the token with the highest confidence of being labelled NAME, even though a different label has a high confidence for that token. This can be disabled by setting `expect_name_in_output=False` in `parse_ingredient`.

## 0.1.0-beta10

### Bugfix

Fix incorrect python version specifier in package which was preventing pip in Python 3.12 downloading the latest version.

## 0.1.0-beta9

### General

- Add GitHub actions to run tests (#7, @boxydog)

- Add pre-commit for use with development  (#10, @boxydog)

### Model 

- Add additional model performance metrics.
- Add model hyperparameter tuning functionality with `python train.py gridsearch` to iterate over specified training algorithms and hyperparameters.
- Add `--detailed` argument to output detailed information about model performance on test data.  (#9, @boxydog)
- Change model labels to treat label all punctuation as PUNC - this resolves some of the ambiguity in token labeling
- Introduce SIZE label for tokens that modify the size of the ingredient. Note that his only applies to size modifiers of the ingredient. Size modifiers of the unit will remain part of the unit e.g. large clove.

### Processing

- Integration of `pint` library for units

  - By default, units in `IngredientAmount` object will be returned as `pint.Unit` objects (where possible). This enables the easy conversion of amounts between different units. This can be disabled by setting `string_units=True` in the `parse_ingredient` function calls.

  - For units that have US customary and Imperial version with the same name (e.g., cup), setting `imperial_units=True` in the `parse_ingredient` function calls will return the imperial version. The default is US customary.
  - This only applies to units in `pint`'s unit registry (basically all common, standardised units). If the unit can't be found, then the string is returned as previously.

- Additions to `IngredientAmount` object:

  - New `quantity_max` field for handling upper limit of ranges. If the quantity is not a range, this will default to same as the `quantity` field.
  - Flags for RANGE and MULTIPLIER
    - RANGE is set to True for quantity ranges e.g. `1-2`
    - MULTIPLIER is set to True for quantities like `1x`
  - Conversion of quantity field to `float` where possible
- `PreProcessor` improvements 
  - Be less aggressive about replacing written numbers (e.g. one) with the digit version. For example, in sentences like `1 tsp Chinese five-spice`, `five-spice` is now kept as written instead of being replaced by two tokens: `5 spice`.
  - Improve handling of ranges that duplicate the units e.g. `1 pound to 2 pound` is now returned as `1-2 pound`


## 0.1.0-beta8

### General

- Support Python 3.12

### Model

- Include more training data, expanding the Cookstr and BBC data by 5,000 additional sentences each
- Change how the training data is stored. An SQLite database is now used to store the sentences and their tokens and labels. This fixes a long standing bug where tokens in the training data would be assigned the wrong label. CSV exports are still available.
- Discard any sentences containing OTHER label prior to training model, so a parsed ingredient sentence can never contain anything labelled OTHER.

### Processing

- Remove `other` field from `ParsedIngredient` return from `parse_ingredient` function.

- Added `text` field to `IngredientAmount`. This is autogenerated on when the object is created and proves a human readable string for the amount e.g. "100 g"

- Allow SINGULAR flag to be set if the amount it's being applied to is in brackets

- Where a sentence has multiple related amounts e.g. `14 ounce (400 g)` , any flags set for one of the related amounts are applied to all the related amounts

- Rewrite the tokenizer so it doesn't require all handled characters to be explicitly stated

- Add an option to `parse_ingredient` to discard isolated stop words that appear in the name, comment, and preparation fields.

- `IngredientAmount.amount` elements are now ordered to match the order in which they appear in the sentence.

- Initial support for composite ingredient amounts e.g. `1 lb 2 oz` is now consider to be a single `CompositeIngredientAmount` instead of two separate `IngredientAmount`.

  - Further work required to handle other cases such `1 tablespoon plus 1 teaspoon`.
  - This solution may change as it develops

## 0.1.0-beta7

- Automatically download required NLTK resources if they're not found when importing
- Require python version <3.12 because python-crfsuite does not yet support 3.12
- Various minor tweaks and fixes.

## 0.1.0-beta6
- Support parsing of preparation steps from ingredients e.g. finely chopped, diced
  - These are returned in the `ParsedIngredient.preparation` field instead of the comment field as previously
- Removal of StrangerFoods dataset from model training due to lack of PREP labels
- Addition of a BBC Food dataset in the model training
  - 10,000 additional ingredient sentences from the archive of 10599 recipes found at https://archive.org/details/recipes-en-201706
- Miscellaneous bugfixes to the preprocessing steps to resolve reported issues
  - Handling of fractions with the format: 1 and 1/2
  - Handling of amounts followed by 'x' e.g. 1x can
  - Handling of ranges where the units were duplicated: 100g - 200g

## 0.1.0-beta5

- Support the extraction of multiple amounts from the input sentence.
- Change output dataclass to put confidence values with each field.
  - The name, comment, other fields are output as an `IngredientText` object containing the text and confidence
  - The amounts are output as an `IngredientAmount` object containing the quantity, unit, confidence, and flags for whether the amount is approximate or for a singular item of the ingredient.
- Rewrite post-processing functionality to make it more maintainable and extensible in the future.
- Add a [model card](https://github.com/strangetom/ingredient-parser/blob/master/ingredient_parser/ModelCard.md), which provides information about the data used to train and evaluate the model, the purpose of the model and it's limitations.
- Increase l1 regularisation during model training.
  - This reduces model size by a factor of ~4.
  - This should improve performance on sentences not seen before by forcing to the model to rely less on labelling specific words.
- Improve the model guide in the documentation.
- Add a simple webapp that can be used to view the output of the parser in a more human-readable way.

Example of the output at this release

```python
>>> parse_ingredient("50ml/2fl oz/3½tbsp lavender honey (or other runny honey if unavailable)")
ParsedIngredient(
    name=IngredientText(
        text='lavender honey',
        confidence=0.998829),
    amount=[
        IngredientAmount(
            quantity='50',
            unit='ml',
            confidence=0.999189,
            APPROXIMATE=False,
            SINGULAR=False),
        IngredientAmount(
            quantity='2',
            unit='fl oz',
            confidence=0.980392,
            APPROXIMATE=False,
            SINGULAR=False),
        IngredientAmount(
            quantity='3.5',
            unit='tbsps',
            confidence=0.990711,
            APPROXIMATE=False,
            SINGULAR=False)
    ],
    comment=IngredientText(
            text='(or other runny honey if  unavailable)',
            confidence=0.973682
    ),
    other=None,
    sentence='50ml/2fl oz/3½tbsp lavender honey (or other runny  honey if unavailable)'
)
```

## 0.1.0-beta4

- Include new source of training data: cookstr.

  - 10,000 additional ingredient sentences from the archive of 7918 recipes (~40,000 total ingredient sentences) found at https://archive.org/details/recipes-en-201706 are now used in the training of the model.

- The parse_ingredient function now returns a  `ParsedIngredient`  dataclass instead of a dict.
  - Remove dependency on typing_extensions as a result of this

- A model card is now provided that gives details about how the model was trained, performs, is intended to be used, and limitations.

  - The model card is distributed with the package and there is a function `show_model_card()` that will open the model card in the default application for markdown files.

- Improvements to the ingredient sentence preprocessing:

  - Expand the list of units
  - Tweak the tokenizer to handle more punctuation
  - Fix various bugs with the cleaning steps

As a result of these updates the model performance has improved to:

```
Sentence-level results:
    Total: 12030
    Correct: 10776
    Incorrect: 1254
    -> 89.58% correct

Word-level results:
    Total: 75146
    Correct: 72329
    Incorrect: 2817
    -> 96.25% correct
```

## 0.1.0-beta3

Correct minimum python version to 3.10 due to use of type hints introduced in 3.10.

## 0.1.0-beta2

- Add new feature that indicates if a token is ambiguous, for example "clove" could be a unit or a name.
- Add preprocessing step to remove trailing periods from certain units e.g. `tsp.` becomes `tsp`

## 0.1.0-beta1

- Change the features extracted from an ingredient sentence
  - Replace the word with the stem of the word
  - Add feature for follows "plus"
  - Change features combining current and next/previous part of speech to just use the next/previous part of speech
- Improve handling of plural units
  - Units are made singular before passing to CRF model. The repluralisation of units is based on whether they were made singular in the first place or not.
- Add test cases for the parser_ingredient function
  - Not all test cases pass yet - failures will be future improvements (hopefully)
- Better align behaviour of regex parser with CRF-based parser.

## 0.1.0-alpha4

- Minor fixes to documentation
- Apply re-pluralization to regex parser

## 0.1.0-alpha3

Incremental changes:

- Fix re-pluralisation of units not actually working in 0.1.0-alpha2.
- Configure development tools in pyproject.toml.
- Fixes to documentation.
- Fixes to NYT data.
- Additional sentence features:
  - is_stop_word
  - is_after_comma
- Only create features that are possible for the token e.g. there is no prev_word for the first token, so don't create the feature at all instead of using an empty string.
- Refactor code for easier maintenance and flake8 compliance .

## 0.1.0-alpha2

Incremental changes:

- Improved documentation
  - Automatically extract code and version from source files.
- Added regular expression based parser
  - This provides an alternative to the CRF-based parser, but is more limited
- Improvements to labelling of New York Times dataset
  - Label size modifiers for unit as part of the unit e.g. large clove, small bunch
  - Consistent labelling of "juice of..." variants
  - Consistent labelling of "chopped"
  - Consistent labelling of "package"
  - Reduce number of token labelled as OTHER because they were missing from the label
- Fixes and improvements to pre-processing input sentences
  - Expand list of units to be singularised
  - Fix the preprocessing incorrectly handling words with different cases
  - Improve matching and replacement of string numbers e.g. one -> 1
  - Fix unicode fraction replacement not replacing
- Improvements to post-processing the model output
  - Pluralise units if the quantity is not singular
- Start adding tests to PreProcessor class methods

## 0.1.0-alpha1

Initial release of package.

There are probably a bunch of errors to fix and improvements to make since this is my first attempt and building a python package.

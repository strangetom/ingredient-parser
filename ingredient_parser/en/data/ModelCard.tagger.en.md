# Tagger Model Card

## Model Details

### Person or Organisation

<https://github.com/strangetom>

### Model Date and Version

Date: December 2026

Version: The model version is the same has the `ingredient_parser_nlp` package version.

Filename: pos_tagger.en.json.gz

### Model Type

Natural language model for part of speech tagging tokens in a recipe ingredient sentence.

The model is an Averaged Perceptron model, inspired by the implementation available in [NLTK](https://github.com/nltk/nltk). This model is trained specifically for use with recipe ingredient sentences. The training data has been derived from [spaCy](https://spacy.io/)'s English transformer model, with modifications to correct tags.

### License

The model, including the training data and training scripts and python package, are released under an [MIT License](https://github.com/strangetom/ingredient-parser/blob/master/LICENSE).

### Questions or Comments

Questions or comments can be raised by opening an issue on GitHub: https://github.com/strangetom/ingredient-parser/issues.

## Intended Use

The part of speech tagger model tags tokens in recipe ingredient sentences with their part of speech.

### Primary Intended Uses

- Tag tokens in English language recipe ingredient sentences with their part of speech. The parts of speech tags are the same as output by spaCy's [`en_core_web_trf`](https://spacy.io/models/en#en_core_web_trf) model.

### Primary Intended Users

- Developers and users of recipe management software or services

### Out-of-Scope Uses

- Part of speech tagging for sentences in languages other than English.
- Part of speech tagging for sentences written in scripts other than the Latin alphabet using standard special characters.
- 

## Limitations

The model has been trained of recipe ingredient sentences that have been pre-processed and tokenized by the `PreProcessor` class defined in `ingredient_parser/en/preprocess.py`.

Sentences tokenized with a different tokenizer (including NLTK's or spaCy's tokenizers) may result in unexpected outputs.

The training data is derived from spaCy's [`en_core_web_trf`](https://spacy.io/models/en#en_core_web_trf) model and therefore may result similar incorrect tags as that model. Work is ongoing to improve the training data.

## Metrics

Word level accuracy measures the percentage of words in the evaluation data that were correctly labelled.

Sentence level accuracy measures the percentage of ingredient sentences where all words were correctly labelled.

## Training and Evaluation Data

There are 7 datasets used to train and evaluate model performance.

1. New York Times, originally found at https://github.com/nytimes/ingredient-phrase-tagger.

2. Cookstr, originally found as part of https://archive.org/details/recipes-en-201706.

3. BBC Food, originally found as part of https://archive.org/details/recipes-en-201706.

4. AllRecipes, originally found as part of https://archive.org/details/recipes-en-201706.

5. Tastecooking, scraped in September 2024.

6. Bon Appetit, scraped in September 2024.

7. Manually written sentences.


All datasets have been through extensive cleaning to make the data consistent. The cleaned versions of the data are found in the repository for the ingredient_parser_nlp package: https://github.com/strangetom/ingredient-parser.

These datasets provide a total corpus of 361,291 recipe ingredient sentences.

The model is trained on a randomised set of 80% of the total data, and evaluated on the remaining 20%.

## Quantitative Analysis

The model has the following performance metrics:

| Word level accuracy | Sentence level accuracy |
| ------------------- | ----------------------- |
| 98.60% ± 0.04%      | 90.85% ± 0.32%          |

These metrics were determined by executing 25 training/evaluation cycles and calculating the mean and standard deviation for the two metrics across all cycles. The uncertainty values provided represent the 99.7% confidence bounds (i.e. 3x standard deviation). The uncertainty is due to the randomisation of the selection of training and evaluation data whenever the model is trained.

The random seed used for the train/test split for this model was 824009412.

## Ethical Considerations

There are no known ethical considerations related to this model.

## Caveats and Recommendations

The model is under active development and the stated performance is likely to change between releases. Best efforts will be made to keep this model card up to date.

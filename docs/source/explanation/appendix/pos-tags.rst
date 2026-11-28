.. _reference-explanation-appendix-pos-tags:

Improving part of speech tagging
================================

.. versionchanged:: v2.11.0

    A custom trained part of speech tagger replaced the previously used NLTK tagger.

    This page describes the justification and details of the custom trained tagger.


Why do we need a part of speech tagger?
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

Part of speech tags are used during feature generation.
A number of the :ref:`lexical features <lexical-features>` make use of the part of speech tags directly, and they are used in the identification :ref:`structural features <structural-features>`.
Additionally, some of the post-processing functionality makes use of part of speech tags, for example to determine if two candidate names should be merged.

Having an accurate part of speech tagger is key to the accuracy of the library as a whole, since the part of speech tags are used directly in the model features and become embedded in the weights the :abbr:`CRF (Condition Random Fields)` model learns.

There are two libraries that provide out of the box part of speech taggers that are convenient to use with Python:

#. `NLTK <https://www.nltk.org/>`_, previously used by this library.
#. `spaCy <https://www.spacy.io/>`_, which offers a number of model of varying sizes and accuracies.

In both cases the available models are trained are general text which limits their accuracy for recipe ingredient sentences, which don't typically follow standard sentence constructions found in articles, books etc.
Obtaining accurate tags from these models can be possible, but there are limitations to what can be practically achieved.

For the NLTK tagger, previous versions of this library provided a extended ``tagdict``.
The NLTK tagger model uses the ``tagdict`` to skip the model inference for tokens that have unambiguous tags, so by providing an extension to the default ``tagdict``, the accuracy could be improved.
However this approach only works for unambiguous tokens and requires continual maintenance to update the extended ``tagdict`` with new entries are they are discovered that the model outputs the incorrect for them.

.. tip::

   Investigating how many of NLTK's model features are actually applicable to recipe ingredient sentences reveals that only about 20% of the features are ever used.
   Of the unused features, 96% of them are based on the word (rather than a prefix or suffix, or a previous tag).
   This shows that this model is not well-suited to this application.

The spaCy models are a general improvement of the NLTK model but that improvement comes at a size and complexity cost.
The spaCy library itself introduces a large number of dependencies, which I prefer to avoid where possible.
The smallest spacy model (which claims to have similar performance to the model NLTK provides) is larger than NLTK's model by a factor of 8, due in part because it does much more than part of speech tagging.
Obtaining more accurate tags requires using a larger model, the best of which is a transformer based model which is 436 MB in size and requires a GPU to achieve the best execution performance.

These limitations make training a custom part of speech tagger a desirable option.

Training a custom part of speech tagger
^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^

The custom part of speech tagger will follow this rough outline:

#. Use the same Averaged Perceptron model type as the NLTK tagger.

   We already have an implementation of this model optimised for execution performance, so we only need to add training functionality.

#. Use the same token features as the NLTK tagger.

   To start with we'll use the same features as the NLTK model since those features have already been demonstrated to be effective.
   Future work may investigate changing the features to improve tag accuracy.

#. Generate the training data from spaCy's transformer based model.

   This is the most accurate model practically available.

#. Use the existing corpora of recipe ingredient sentences used in this library.

   This library already has an extensive corpus of recipe ingredient sentence, a subset of which are used to training the :abbr:`CRF (Conditional Random Fields)` parser model.
   This tagger model will make use of all available data, not just the data used for the parser model.


Generating the training data
++++++++++++++++++++++++++++

The training data is generated automatically from the existing corpora of recipe ingredient sentences using spaCy's transformer based model.
During the data generation, corrections are applied to the tag spaCy's model applies where they are known to be incorrect for recipe ingredient sentences.
These corrections cover the following

* Corrected verbs that precede nouns to adjectives e.g. **2 cooked red peppers**.
* Assigning the CD tag to fractions that are in the intermediate format e.g. **1#1$2**, because spaCy's model does not recognise these tokens.
* Correcting the tag of the word **in** if it immediately follows a number and therefore represents **inch** rather than a preposition.
* Correcting tags for various tokens that typically appear in ingredient sentences e.g. **c**, **g**, **/**, **and/or** etc.

The intention is that the training data generation is entirely automated so that future changes to the tokenizer or corrections to tags can easily be applied and the model retrained.

Training the tagger
+++++++++++++++++++

#. Generate the training data

... code::

    $ python generate_pos_tagger_data.py


This requires installing spaCy and the **en_core_web_trf** model.

#. Train the tagger model

... code::

    $ python train.py train --model tagger --database train/data/pos_deps.sqlite3
    [INFO] (tagger_utils) Loading training data.
    [INFO] (tagger_utils) 361293 usable vectors.
    [INFO] (train_tagger) 91271438 is the random seed used for the train/test split.
    [INFO] (train_tagger) 289034 training vectors.
    [INFO] (train_tagger) 72259 testing vectors.
    [INFO] (perceptron) Iter 0: 96.73% correct tokens.
    [INFO] (perceptron) Iter 1: 97.54% correct tokens.
    [INFO] (perceptron) Iter 2: 97.76% correct tokens.
    [INFO] (perceptron) Iter 3: 97.91% correct tokens.
    [INFO] (perceptron) Iter 4: 98.00% correct tokens.
    [INFO] (perceptron) Iter 5: 98.11% correct tokens.
    [INFO] (perceptron) Iter 6: 98.19% correct tokens.
    [INFO] (perceptron) Iter 7: 98.26% correct tokens.
    [INFO] (perceptron) Iter 8: 98.30% correct tokens.
    [INFO] (perceptron) Iter 9: 98.34% correct tokens.
    [INFO] (perceptron) Iter 10: 98.38% correct tokens.
    [INFO] (perceptron) Iter 11: 98.39% correct tokens.
    [INFO] (perceptron) Iter 12: 98.43% correct tokens.
    [INFO] (perceptron) Iter 13: 98.45% correct tokens.
    [INFO] (perceptron) Iter 14: 98.46% correct tokens.
    [INFO] (perceptron) Iter 15: 98.49% correct tokens.
    [INFO] (perceptron) Iter 16: 98.50% correct tokens.
    [INFO] (perceptron) Iter 17: 98.52% correct tokens.
    [INFO] (perceptron) Iter 18: 98.52% correct tokens.
    [INFO] (perceptron) Iter 19: 98.53% correct tokens.
    [INFO] (tagger_eval) Evaluating model using test data.
    [INFO] (tagger_eval)
    ╒══════════════════════════╤══════════════════════════╕
    │ Sentence-level results   │ Word-level results       │
    ╞══════════════════════════╪══════════════════════════╡
    │ Accuracy: 90.56%         │ Accuracy: 98.56%         │
    │                          │ Precision (micro) 98.56% │
    │                          │ Recall (micro) 98.56%    │
    │                          │ F1 score (micro) 98.56%  │
    ╘══════════════════════════╧══════════════════════════╛


By default, 80% of the available data for training and the remaining 20% is used for evaluation only.

.. tip::

    We can compare accuracy of this custom model against the NLTK's tagger model (including the ``tagdict`` extensions from this library):
    ... code::

        ╒══════════════════════════╤══════════════════════════╕
        │ Sentence-level results   │ Word-level results       │
        ╞══════════════════════════╪══════════════════════════╡
        │ Accuracy: 35.68%         │ Accuracy: 86.40%         │
        ╘══════════════════════════╧══════════════════════════╛


    The new model is a substantial improvement over NLTK's tagger, even when using the ``tagdict`` extension.

    Even better, this new model is roughly a third of the size as NLTK's.

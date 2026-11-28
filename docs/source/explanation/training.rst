.. _reference-explanation-training:

Model Training
==============

The model chosen is a Condition Random Fields (:abbr:`CRF (Conditional Random Fields)`) model.
This was selected largely because the New York Times work on this used the same model quite successfully, and :abbr:`CRF (Conditional Random Fields)` models are commonly used in sequence labelling machine learning applications.

The :abbr:`CRF (Conditional Random Fields)` implementation that we use is through `python-crfsuite <https://github.com/scrapinghub/python-crfsuite>`_, which provides python bindings for `crfsuite <http://www.chokkan.org/software/crfsuite/>`_.

The training data is stored in an sqlite3 database. The ``en`` table contains the following fields:

+------------------+------------------------------------------------------+
| Field            | Description                                          |
+==================+======================================================+
| id               | Unique ID for the sentence.                          |
+------------------+------------------------------------------------------+
| source           | The source dataset the sentence is from.             |
+------------------+------------------------------------------------------+
| sentence         | The ingredient sentence, not normalised.             |
+------------------+------------------------------------------------------+
| tokens           | List of tokens for the sentence.                     |
+------------------+------------------------------------------------------+
| labels           | List of token labels.                                |
+------------------+------------------------------------------------------+

This method of storing the training data means that we can load the data straight from the database in the format required for training the model.
The utility function :func:`load_datasets` in ``train/training_utils.py`` loads the data from the specified datasets, with an option (default true) to discard any sentence that contain OTHER labels.

The data is then split into training and evaluation sets.
A split of 80% training, 20% evaluation is used by default and data in the training and evaluation sets are randomised using :func:`sklearn.model_selection.train_test_split`.
The split of the data is stratified so that equal proportions of data from each dataset is contained in the training and evaluation sets.

Training
^^^^^^^^

With the data ready, we can now train the model using `python-crfuite <https://github.com/scrapinghub/python-crfsuite>`_.

.. note::

    To train the model, you will need the additional dependencies listed in ``requirements-dev.txt``. These can be installed by running the command:

    .. code::

        $ python -m pip install -r requirements-dev.txt


A outline of the code for training the model is shown below, which trains the model and saves the model to the file specified.

.. code:: python

    import pycrfsuite

    # Instantiate Trainer object
    trainer = pycrfsuite.Trainer(verbose=False)

    # Configure model hyper-parameters
    trainer.set_params(
        {
            "feature.possible_states": True,
            "feature.possible_transitions": True,
            "c1": 0.2,
            "c2": 1,
            ...
        }
    )
    # Add data to the Trainer
    for X, y in zip(features_train, truth_train):
        trainer.append(X, y)
    # Train the model and save to the given file
    trainer.train("model.crfsuite")

All of the above steps are implemented in the ``train.py`` script.
The following command will execute the script and train the model on all datasets, then output the evaluation results.

.. code::

    $ python train.py train --database train/data/training.sqlite3 --html --detailed --confusion
    [INFO] (training_utils) Loading and transforming training data.
    [INFO] (training_utils) 88062 usable vectors.
    [INFO] (training_utils) 83 discarded due to OTHER labels.
    [INFO] (train_model) 436724183 is the random seed used for the train/test split.
    [INFO] (train_model) 70449 training vectors.
    [INFO] (train_model) 17613 testing vectors.
    [INFO] (trainers) Training started at 14:22:24
    [INFO] (trainers) Training model with training data.
    [INFO] (trainers) Model trained in 0:26:20.
    [INFO] (trainers) Stopped after 776 iterations.
    [INFO] (training_eval) Evaluating model using test data.
    [INFO] (training_eval)
    ╒══════════════════════════╤══════════════════════════╕
    │ Sentence-level results   │ Word-level results       │
    ╞══════════════════════════╪══════════════════════════╡
    │ Accuracy: 94.52%         │ Accuracy: 97.96%         │
    │                          │ Precision (micro) 97.96% │
    │                          │ Recall (micro) 97.96%    │
    │                          │ F1 score (micro) 97.96%  │
    ╘══════════════════════════╧══════════════════════════╛
    [INFO] (test_results_to_detailed_results) Written 'classification_results_tokens.tsv'.
    [INFO] (test_results_to_detailed_results) Written 'classification_results_features.tsv'.
    [INFO] (test_results_to_detailed_results) Written 'classification_results_token_sentences.tsv'.
    [INFO] (test_results_to_detailed_results) Written 'classification_results_sentences.tsv'.
    [INFO] (training_utils) Confusion matrix saved to 'confusion_matrix.svg'.
    [INFO] (training_eval) Evaluating model (including invalid label corrections) using test data.
    [INFO] (training_eval)
    ╒══════════════════════════╤══════════════════════════╕
    │ Sentence-level results   │ Word-level results       │
    ╞══════════════════════════╪══════════════════════════╡
    │ Accuracy: 94.92%         │ Accuracy: 98.02%         │
    │                          │ Precision (micro) 98.02% │
    │                          │ Recall (micro) 98.02%    │
    │                          │ F1 score (micro) 98.02%  │
    ╘══════════════════════════╧══════════════════════════╛
    [INFO] (training_eval) Evaluating model (including invalid label corrections) and post-processing using test data.
    [INFO] (training_eval) 95.09% of test sentences had the correct parsed output.



You can run ``python train.py --help`` to view all the available options for tweaking the training process.

.. warning::

    It takes about 30 minutes to train the model using the all the available training data on a laptop with an Intel Core 15-10300H and 64 GB of RAM.

    You will not need 64 GB of RAM to train the model, 8 GB should be more than sufficient and less will probably work too.

    No GPU is required.

Evaluation
^^^^^^^^^^

The model is evaluated under 3 cases:

1. The direct model output.
    This evaluates the raw model output and compares it to the true output for each sentence in the test dataset.
2. The corrected model output.
    This evaluates the model output after corrections have been applied to correct certain invalid label sequences.

    .. note::

        The :ref:`labelling scheme <labelling-scheme>` means that there are certain sequence of labels that are not valid.
        However, the model may still output invalid sequences so `custom inference code <https://github.com/strangetom/ingredient-parser/blob/master/ingredient_parser/inference.py>`_ has been written that detects and corrects some of the errors.

        Not all invalid sequences are currently be detected, and of those that are detected only a subset are corrected.
        This will continue to be developed.

3. The post processed output.
    This evaluates the post processed corrected model output.

For the first two cases, two key metrics are used to evaluate the model:

1. Word-level accuracy
    This is a measure of the percentage of tokens in the evaluation data that the model predicted the correct label for.
2. Sentence-level accuracy
    This is a measure of the percentage of sentences in the evaluation data where the model predicted the correct label for all tokens.

.. tip::

    See the `Parser Model Card <https://github.com/strangetom/ingredient-parser/blob/master/ingredient_parser/en/data/ModelCard.parser.en.md>`_ for the current model performance, which shows the performance for the corrected model output.

To aid in assessing the model performance in more detail, a number of optional outputs can be created by using the following arguments to the ``train.py`` command.

* ``--html``

  This will output an html file listing all the sentences where the model labelled any token incorrectly and what the errors where.

* ``--detailed``

  This will output a set of :abbr:`TSV (Tab Separated Value)` files containing statistics about the types of errors made by the model.

* ``--confusion``

  This will output a confusion matrix showing the mapping between true label and predicted label.


Each time the model is trained, the training data is partitioned randomly between the training and evaluation sets.
This means there will be some variation in model performance each time the model is trained.
However, if the model is representing the training data well, then the variation in performance metrics should be small (i.e. << 1%).

The model training process can be executed multiple times to obtain the average performance and the uncertainty in the performance, by running the following command:

.. code::

    $ python train.py multiple --model parser --database train/data/training.sqlite3 --runs 10

where the ``--runs`` argument sets the number of training cycles to run.

Tuning
^^^^^^

`python-crfsuite <https://github.com/scrapinghub/python-crfsuite>`_ offers a few different algorithms for training the model, each of which has a number of hyper-parameters that can be used to tune its performance.
The selection of the best algorithm and optimal hyper-parameters involves iterating over the algorithms and their hyper-parameters and evaluating the trade-off between model size, model accuracy and training time.

To run a grid search over a number of different algorithms and hyper-parameters for each one, the ``gridsearch`` sub-command of ``train.py`` can be used.

.. code::

    # Show all the options
    $ python train.py gridsearch --help

.. code::

    # Train models using the LBFGS and AP algorithms, using default hyper-parameters
    $ python train.py gridseach --model parser --database train/data/training.sqlite3 --algos lbfgs ap

.. code::

    # Train models using the LBFGS algorithm, using all combinations of the specified hyper-parameters and the default values for any not specified
    $ python train.py gridseach --model parser --database train/data/training.sqlite3 --algos lbfgs --lbfgs-params '{"c1": [0.05, 0.1, 0.5, 1], "c2":[0.1, 0.5, 1, 2]}'

.. code::

    # Train models using the LBFGS and AP algorithms, only varying the global hyper-parameters which apply to all models
    $ python train.py gridseach --model parser --database train/data/training.sqlite3 --algos lbfgs  ap --global-params '{"feature.minfreq":[0, 1, 5],"feature.possible_transitions":[true, false],"feature.possible_states":[true, false]}'

.. code::

    # Specify the parameters via a JSON file instead of as command line arguments.
    # The JSON file uses the same command arguments (but replacing - with _).
    # For example "--lbfgs-params" is changed to "lbfgs_params" in JSON.
    $ python train.py gridseach --model parser --database train/data/training.sqlite3 --algos lbfgs  --params-from-json gridsearch_params.json

When a grid search is performed, the same train/evaluation split of the data is used for every model, so the performances can be directly compared.
Each model trained is given a random unique name.
By default the models are deleted after their performance has been evaluated.
To keep the models, the ``--keep-models`` option can be used.

For example, to train models using each of the possible algorithms with their default hyper-parameters:

.. code::

    $ python train.py gridsearch --model parser --database train/data/training.sqlite3 --algos lbfgs l2sgd ap pa arow
    [INFO] Loading and transforming training data.
    [INFO] 59,928 usable vectors
    [INFO] 72 discarded due to OTHER labels
    [INFO] Grid search over 5 hyperparameters combinations.
    [INFO] 727897090 is the random seed used for the train/test split.
    100%|█████████████████████████████████████████████████████████| 5/5 [02:51<00:00, 34.32s/it]
    ┌─────────────┬──────────────┬──────────────────┬─────────────────────┬─────────┬─────────────┐
    │ Algorithm   │ Parameters   │ Token accuracy   │ Sentence accuracy   │ Time    │   Size (MB) │
    ├─────────────┼──────────────┼──────────────────┼─────────────────────┼─────────┼─────────────┤
    │ lbfgs       │ {...}        │ 97.32%           │ 93.07%              │ 0:02:48 │        3.31 │
    │ l2sgd       │ {...}        │ 97.30%           │ 93.04%              │ 0:00:57 │        3.31 │
    │ ap          │ {...}        │ 97.06%           │ 92.18%              │ 0:00:34 │        2.25 │
    │ pa          │ {...}        │ 97.05%           │ 92.11%              │ 0:00:48 │        2.21 │
    │ arow        │ {...}        │ 95.46%           │ 87.61%              │ 0:00:44 │        1.82 │
    └─────────────┴──────────────┴──────────────────┴─────────────────────┴─────────┴─────────────┘

See the `CRFSuite documentation <https://www.chokkan.org/software/crfsuite/manual.html>`_ for details on the hyper-parameters for each algorithm.

Post-training hyperparameters can also be specified using the ``--pt-params`` argument.
The options are:

* **quantize_bits**: an integer value which determines how many bits to quantize the weights using after training; or null to disable quantization.

* **min_abs_weight**: a float value which determines the minimum absolute of weights to keep. Weights smaller than this are discarded. Use null to disable this.

See :ref:`NumPy based inference <reference-explanation-appendix-numpy-inference>` for more details on these options.

Model reproducibility
^^^^^^^^^^^^^^^^^^^^^

The model file output from the training process can be reliably reproduced as long as the training database is the same, and the same split between the training and evaluation data is used.

Unless a seed is specified, a random integer is used as the seed for :func:`train_test_split <sklearn.model_selection.train_test_split>`.
This is printed to the command line.
A seed value can be specified using the ``--seed`` argument, which will result in the same split between training and evaluation data every time the same seed value is used.
With this, the model can be reproduced.

.. code::

    $ python train.py train --model parser --database train/data/training.sqlite3 --seed 354876538
    [INFO] Loading and transforming training data.
    [INFO] 59,928 usable vectors.
    [INFO] 72 discarded due to OTHER labels.
    [INFO] 354876538 is the random seed used for the train/test split.
    ...

Historical performance
^^^^^^^^^^^^^^^^^^^^^^

The model performance has improved over time as a result of improvements to the labelling consistency of the training data, the sentence normalization steps and the feature selection.
The figure below shows how the sentence- and word-level performance has changed over time.

.. image:: /_static/diagrams/performance-history.svg
  :class: .dark-light
  :alt: Bar graph showing the model performance improving which each new release

.. note::

    * At v2.0.0 the labelling scheme was changed to be able to separate the names of each ingredient in an ingredient sentence. This is a more complex labelling scheme than previously and therefore the model accuracy dropped slightly.

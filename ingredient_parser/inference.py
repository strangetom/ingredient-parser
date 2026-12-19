#!/usr/bin/env python3

import gzip
import json
import logging
import mimetypes
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

import numpy as np

from ._common import group_consecutive_idx, incremental_sublists

logger = logging.getLogger(__name__)

# Type alias for dict of token features.
FeatureDict = dict[str, str | bool]


class AlternativeSequence(NamedTuple):
    labels: list[str]
    scores: list[float]


# Prohibited transitions between labels.
# These are based on the labelling scheme and confirmed as being not present in the
# training data, rather than just being derived directly from the training data.
PROHIBITED_TRANSITIONS = {
    "B_NAME_TOK": {"NAME_MOD", "NAME_VAR"},
    "I_NAME_TOK": {"NAME_MOD"},
    "NAME_MOD": {"PURPOSE", "I_NAME_TOK", "UNIT", "QTY"},
    "NAME_SEP": {"PURPOSE", "I_NAME_TOK", "NAME_SEP"},
    "NAME_VAR": {"COMMENT", "PURPOSE", "I_NAME_TOK", "NAME_MOD", "UNIT", "QTY"},
    "QTY": {"PURPOSE", "NAME_SEP"},
    "PURPOSE": {
        "SIZE",
        "I_NAME_TOK",
        "B_NAME_TOK",
        "NAME_SEP",
        "NAME_MOD",
        "PREP",
        "UNIT",
        "NAME_VAR",
        "QTY",
    },
}

WEIGHT_DTYPES = {
    "float32": np.float32,
    "int32": np.int32,
    "int16": np.int16,
    "int8": np.int8,
}


class NumpyCRFInference:
    """Class to performance inference using trained CRF model for ingredient sentence
    labelling.


    Attributes
    ----------
    model : NumpyViterbiInference
        Implementation of Viterbi for inference.
    combined_name_labels : bool
        Set to True if there only a single NAME label present in the weights.
        Set to False otherwise.
    """

    def __init__(self, model_file: Path, combined_name_labels: bool = False):
        """Initialise

        Parameters
        ----------
        model_file : Path
            Path to model file.
        combined_name_labels : bool, optional
            If True, name labels are considered combined into a single NAME label.
        """
        self.model_file = model_file
        self.load(model_file)
        self.combined_name_labels = combined_name_labels

    def __repr__(self):
        return (
            f"NumpyCRFInference(model_file='{self.model_file}', "
            f"combined_name_labels={self.combined_name_labels})"
        )

    def _trained_with_combined_name_labels(self) -> bool:
        """Return True is model was trained with combined name labels.

        Combined name labels means there is a single "NAME" label, rather than labels
        for the different parts of names (e.g. B_NAME_TOK, I_NAME_TOK, NAME_MOD etc.)

        Returns
        -------
        bool
            Description
        """
        return (
            "NAME" in self.model.label_to_idx
            and "B_NAME_TOK" not in self.model.label_to_idx
        )

    def tag_from_features(
        self,
        sentence_features: list[FeatureDict],
        expect_name_in_output: bool = True,
        constrain_transitions: bool = True,
    ) -> list[tuple[str, float]]:
        """Tag a sentence with labels using model.

        This function accepts a list of features for each token, rather than
        calculating the features from the tokens.

        If self.combined_name_labels=True, then we cannot apply label transition
        constraints. In this case, constrain_transitions is forced to False.

        Parameters
        ----------
        sentence_features : list[FeatureDict]
            List of feature dicts for each token.
        expect_name_in_output : bool, optional
            If True and the model doesn't label any words in the sentence as the name,
            fallback to selecting the most likely name from any token even though the
            model gives it a different label. Note that this does guarantee the output
            contains a name.
            Default is True.
        constrain_transitions : bool, optional
            If True, constrain label transitions to prevent certain invalid label
            sequences.
            Default is True.

        Returns
        -------
        list[tuple[str, float]]
            List of (label, confidence) tuples.
        """
        if (
            self.model.emission_weights.size == 0
            or self.model.transition_weights.size == 0
        ):
            raise ValueError("NumpyViterbiInference model does not have any weights.")

        if self.combined_name_labels and constrain_transitions:
            logger.debug(
                "Ignoring constrain_transitions=True because combine_name_labels=True."
            )
            constrain_transitions = False

        features = [self._convert_features(f) for f in sentence_features]
        labels, scores = self.model.predict_sequence(
            features, constrain_transitions=constrain_transitions
        )

        if (
            expect_name_in_output
            and all("NAME" not in label for label in labels)
            and not self._trained_with_combined_name_labels()
        ):
            # No tokens were assigned the NAME_* label, so guess if there's a name.
            # Don't attempt this is the model was trained using combined name labels
            # because the function doesn't work for that case.
            logger.debug("No tokens labelled as NAME by model: %s", labels)
            labels, scores = self._guess_ingredient_name(labels, scores)

        if constrain_transitions:
            labels, scores = self._detect_invalid_label_sequence(labels, scores)

        return list(zip(labels, scores))

    def _convert_features(self, features: FeatureDict) -> set[str]:
        """Convert features dict to set of strings.

        The model weights use the features as keys, so they need to be a string rather
        than a key: value pair.
        For string features, the string is prepared by joining the key and value by ":".
        For boolean features, the string is prepared just using the key if the boolean
        value is True.

        This only support features that are strings or booleans, which is fine because
        the PreProcessor only outputs features that are string of booleans.
        To support continuous features (float, int) in the future the output of this
        function should be converted to dict[str, float | int] where the key is the
        feature string and the value is a weight that is used to multiply the learned
        model weight for the feature. For string features, the weight would always be 1.
        For boolean features the weight would 1 for True and 0 for False (i.e. the
        feature is ignored by multiplying the learned weight by 0).

        Parameters
        ----------
        features : FeatureDict
            Dictionary of token features token, obtained from PreProcessor.

        Returns
        -------
        set
            Set of features as strings
        """
        return {
            key if isinstance(value, bool) else f"{key}:{value}"
            for key, value in features.items()
            if value is not False  # Skip False booleans
        }

    def marginal(self, label: str, position: int) -> float:
        """Return the probability of label, label, at position, position, for the most
        recent sequence passed to predict_sequence.

        Parameters
        ----------
        label : str
            Label at position.
        index : int
            Position in sequence.

        Returns
        -------
        float
            Marginal probability of given label at given position.

        Raises
        ------
        ValueError
            Raised if marginals matrix does not exist.
        """
        if self.model.marginals.size == 0:
            raise ValueError(
                "Cannot return marginals until tag_from_features() has been called."
            )

        label_idx = self.model.label_to_idx[label]
        return float(self.model.marginals[position, label_idx])

    def marginal_with_exclusions(
        self, position: int, excluded_labels: set[str]
    ) -> tuple[str, float]:
        """Return the label with the highest marginal that is not one of the excluded
        labels.

        Parameters
        ----------
        position : int
            Position in sequence.
        excluded_labels : set[str]
            Set of labels to exclude when finding highest marginal.

        Returns
        -------
        tuple[str, float]
            Label of highest marginal at given position.
            Value of highest marginal probability at given position.

        Raises
        ------
        ValueError
            Raised if marginals matrix does not exist.
            Raised if all labels have been excluded.
            Raised if marginal cannot be found.
        """
        if self.model.marginals.size == 0:
            raise ValueError(
                "Cannot return marginals until tag_from_features() has been called."
            )

        if len(excluded_labels) == self.model.n_labels:
            raise ValueError("Cannot return marginal if all labels have been excluded.")

        # Sort by best score first.
        sorted_idx = np.argsort(self.model.marginals[position])
        sorted_idx = np.flip(sorted_idx)

        for idx in sorted_idx:
            label = self.model.idx_to_label[idx]
            if label in excluded_labels:
                continue

            score = self.model.marginals[position, idx]
            return label, float(score)

        raise ValueError(f"Could not find highest marginal at position {position}.")

    def load(self, path: Path) -> None:
        """Load saved model at given path.

        Parameters
        ----------
        path : Path
            Path to model to load.
        """
        mimetype, encoding = mimetypes.guess_type(path)
        if not (mimetype == "application/json" and encoding == "gzip"):
            raise ValueError("Model must be a .json.gz file.")

        with open(path, "rb") as f:
            data = json.loads(gzip.decompress(f.read()))

        self.model = NumpyViterbiInference(
            labels=data["labels"],
            feature_weights=data["state_features"],
            transition_weights=data["transitions"],
            scale_factor=data["quantization_scale"],
            zero_offset=data["quantization_zero_offset"],
            dtype=WEIGHT_DTYPES.get(data["weight_dtype"], np.float32),
        )

    def _guess_ingredient_name(
        self, labels: list[str], scores: list[float], min_score: float = 0.15
    ) -> tuple[list[str], list[float]]:
        """Guess ingredient name from list of labels and scores.

        This only applies if the token labelling resulted in no tokens being assigned
        the NAME label. When this happens, calculate the confidence of each token being
        NAME, and select the most likely value where the confidence is greater than
        min_score.
        If there are consecutive tokens that meet that criteria, give them all the NAME
        label.

        Parameters
        ----------
        labels : list[str]
            List of token labels.
        scores : list[float]
            List of scores.
        min_score : float
            Minimum score to consider as candidate name.

        Returns
        -------
        list[str], list[float]
            Labels and scores, modified to assign a name if possible.
        """
        # For each element of the sequence, determine the most likely *NAME label whose
        # score exceeds the minimum threshold.
        # Store in a dict -> {element_index: (score, label)}
        candidate_score_labels: dict[int, tuple[float, str]] = {}
        for i, _ in enumerate(labels):
            alt_label_scores = [
                (self.marginal(label, i), label)
                for label in [
                    "B_NAME_TOK",
                    "I_NAME_TOK",
                    "NAME_VAR",
                    "NAME_MOD",
                    "NAME_SEP",
                ]
            ]
            max_score = max(alt_label_scores, key=lambda x: x[0])
            if max_score[0] > min_score:
                candidate_score_labels[i] = max_score

        if len(candidate_score_labels) == 0:
            logger.debug("No viable name tokens identified.")
            return labels, scores

        # Group element indices into groups of consecutive indices.
        groups = [
            list(group)
            for group in group_consecutive_idx(list(candidate_score_labels.keys()))
        ]

        # Take longest group of consecutive indices and replace the labels and scores at
        # these indices with the most likely *NAME labels and their score.
        indices = sorted(groups, key=len, reverse=True)[0]
        for token_index in indices:
            new_score, new_label = candidate_score_labels[token_index]
            labels[token_index] = new_label
            scores[token_index] = new_score

        logger.debug("Found alternative name at token indices: %s", indices)
        return labels, scores

    def _detect_invalid_label_sequence(
        self, labels: list[str], scores: list[float]
    ) -> tuple[list[str], list[float]]:
        """Detect invalid label sequences in token labels.

        Invalid label sequences are those that violate the labelling scheme. The current
        list of checks are as follows:

        NAME_VAR
        * If there is a NAME_VAR label, there should be at least 2 groups of consecutive
          NAME_VAR groups.
        * The groups of consecutive NAME_VAR labels should be separated by NAME_SEP or
          PUNC.

        NAME_MOD
        * If there is a NAME_MOD label, there should be either
          * 2+ NAME_VARS and 1+ B_NAME_TOK
          * 2+ B_NAME_TOK

        The current implementation only outputs debug messages when invalid sequences
        are detected. Future versions may attempt to fix the problems too.

        Parameters
        ----------
        labels : list[str]
            List of token labels.
        scores : list[float]
            List of scores.

        Returns
        -------
        list[str], list[float]
            Labels and scores, modified to correct invalid sequence if possible.
        """

        # NAME_VAR checks
        name_var_idx = [i for i, label in enumerate(labels) if label == "NAME_VAR"]
        name_var_groups = [list(g) for g in group_consecutive_idx(name_var_idx)]
        if len(name_var_groups) == 1:
            # There should be at least 2 groups of consecutive NAME_VAR labels.
            logger.debug(
                "Invalid label sequence for NAME_VAR label: single NAME_VAR group."
            )
            labels, scores = self._fix_single_name_var_group(labels, scores)
        elif len(name_var_groups) > 1:
            for group1, group2 in pairwise(name_var_groups):
                # Get indices between groups and check for NAME_SEP or PUNC.
                inbetween_idx = list(range(group1[-1] + 1, group2[0]))
                inbetween_labels = [labels[i] for i in inbetween_idx]
                if not any(label in {"NAME_SEP", "PUNC"} for label in inbetween_labels):
                    # Groups of consecutive NAME_VAR labels should be separated by a
                    # PUNC or NAME_SEP label.
                    logger.debug(
                        (
                            "Invalid label sequence for NAME_VAR label: "
                            "NAME_VAR groups not separated by NAME_SEP or PUNC. "
                            "Parsed names may be incorrect."
                        )
                    )

                # NAME_VAR should be followed by B_NAME_TOK.
                last_name_var_idx = name_var_groups[-1][-1]
                if "B_NAME_TOK" not in labels[last_name_var_idx:]:
                    logger.debug(
                        (
                            "Invalid label sequence for NAME_VAR label: "
                            "NAME_VAR not followed by B_NAME_TOK."
                        )
                    )
                    labels, scores = self._fix_trailing_name_var_group(labels, scores)

        # NAME_MOD checks
        name_mod_idx = [i for i, label in enumerate(labels) if label == "NAME_MOD"]
        if name_mod_idx:
            # Get index of last NAME_MOD label.
            name_mod_idx = max(name_mod_idx)
            # Count number of NAME_VAR and B_NAME_TOK labels that occur after the
            # NAME_MOD label.
            name_var_count = sum(
                1 for label in labels[name_mod_idx:] if label == "NAME_VAR"
            )
            b_name_tok_count = sum(
                1 for label in labels[name_mod_idx:] if label == "B_NAME_TOK"
            )
            if not (
                b_name_tok_count >= 2 or (name_var_count >= 2 and b_name_tok_count >= 1)
            ):
                # NAME_MOD should be followed by at least 2 B_NAME_TOK or at least 2
                # NAME_VAR and at least 1 B_NAME_TOK.
                logger.debug(
                    (
                        "Invalid label sequence for NAME_MOD label: "
                        "NAME_MOD is not followed by at least 2 NAME_VAR "
                        "or 2 B_NAME_TOK. "
                        "Parsed names may be incorrect."
                    )
                )

        return labels, scores

    def _fix_single_name_var_group(
        self, labels: list[str], scores: list[float]
    ) -> tuple[list[str], list[float]]:
        """Correct invalid NAME_VAR sequence due to a single NAME_VAR group by changing
        the NAME_VAR labels to *_NAME_TOK or *_NAME_TOK labels to NAME_VAR to find the
        alternative sequence that maximises the total sequence score.

        Groups of consecutive labels of the same type are identified and changed
        together. The changing of labels for a group results in a candidate alternative
        label sequence. The total score for the new sequence is used to identify the
        best alternative sequence.

        In order to make sure that output sequence is still valid, there are a couple of
        special cases to consider.

        1. If a NAME_VAR group contains a single element, we need to check if the token
           that follows has the B_NAME_TOK label. If it does, then we change it to
           I_NAME_TOK to prevent consecutive B_NAME_TOK labels.
        2. If a *_NAME_TOK group contains a single element and is the last *_NAME_TOK
           group in the sequence, do not make changes.
        3. If a *_NAME_TOK group contains a more than one element and is the last
           *_NAME_TOK group in the sequence, do not change the last element. We will,
           however, generate multiple alternative sequences where we vary the number of
           elements of the group that have their labels changed starting with just the
           first element, then first and second, etc.

        Parameters
        ----------
        labels : list[str]
            Invalid label sequence.
        scores : list[float]
            Scores for invalid label sequence.

        Returns
        -------
        tuple[list[str], list[float]]
            List of labels, list of scores.
        """
        alternative_sequences = []

        name_var_idx = [i for i, label in enumerate(labels) if label == "NAME_VAR"]
        name_var_groups = [list(g) for g in group_consecutive_idx(name_var_idx)]
        for name_var_group in name_var_groups:
            # Convert NAME_VAR indices in this group to *_NAME_TOK
            alt_labels = labels.copy()
            alt_scores = scores.copy()
            for i, idx in enumerate(name_var_group):
                if i == 0:
                    alt_labels[idx] = "B_NAME_TOK"
                    alt_scores[idx] = self.marginal("B_NAME_TOK", idx)
                else:
                    alt_labels[idx] = "I_NAME_TOK"
                    alt_scores[idx] = self.marginal("I_NAME_TOK", idx)

            # Since we've modified label to be B_NAME_TOK/I_NAME_TOK, we need to
            # look ahead at the next label (outside this group). If the next label
            # is B_NAME_TOK already, then we need to change it to I_NAME_TOK to
            # prevent consecutive B_NAME_TOK labels, or a B_NAME_TOK immediately
            # following I_NAME_TOK.
            next_idx = name_var_group[-1] + 1
            if next_idx < len(labels) and labels[next_idx] == "B_NAME_TOK":
                alt_labels[next_idx] = "I_NAME_TOK"
                alt_scores[next_idx] = self.marginal("I_NAME_TOK", next_idx)

            alternative_sequences.append(
                AlternativeSequence(
                    labels=alt_labels,
                    scores=alt_scores,
                )
            )

        name_tok_idx = [i for i, label in enumerate(labels) if "NAME_TOK" in label]
        name_tok_groups = [list(g) for g in group_consecutive_idx(name_tok_idx)]
        for group_number, name_tok_group in enumerate(name_tok_groups):
            # Generate new sequences that convert the labels in each group to NAME_VAR.
            #
            # For the last name_tok_group in the sentence, ensure that there is always
            # at least one *_NAME_TOK retained at the end.
            #
            # If the name_tok_group does not end at the end of the label sequence, then
            # just change all labels for the group at once.

            # If the group only contains a single B_NAME_TOK at the end of the sequence
            # then we don't do anything.
            if len(name_tok_group) == 1 and group_number == len(name_tok_groups) - 1:
                # Last name_tok_group with only one element, therefore make no changes.
                continue
            elif group_number == len(name_tok_groups) - 1:
                # This is the last name_tok_group in the sentence, so make sure the last
                # token of this group remains *_NAME_TOK
                name_tok_group = name_tok_group[:-1]
                for sublist_idx in incremental_sublists(name_tok_group):
                    alt_labels = labels.copy()
                    alt_scores = scores.copy()
                    for idx in sublist_idx:
                        alt_labels[idx] = "NAME_VAR"
                        alt_scores[idx] = self.marginal("NAME_VAR", idx)

                    # Change last index+1 to B_NAME_TOK
                    end_idx = sublist_idx[-1] + 1
                    alt_labels[end_idx] = "B_NAME_TOK"
                    alt_scores[end_idx] = self.marginal("B_NAME_TOK", end_idx)

                    alternative_sequences.append(
                        AlternativeSequence(
                            labels=alt_labels,
                            scores=alt_scores,
                        )
                    )
            else:
                alt_labels = labels.copy()
                alt_scores = scores.copy()
                # Convert all in this group to NAME_VAR
                for idx in name_tok_group:
                    alt_labels[idx] = "NAME_VAR"
                    alt_scores[idx] = self.marginal("NAME_VAR", idx)

                alternative_sequences.append(
                    AlternativeSequence(
                        labels=alt_labels,
                        scores=alt_scores,
                    )
                )

        sorted_alt_sequences = sorted(
            alternative_sequences, key=lambda s: sum(s.scores), reverse=True
        )
        logger.debug("Original sequence: %s had total score %.4f", labels, sum(scores))
        for alt in sorted_alt_sequences:
            logger.debug(
                "Alternative sequence: %s has total score %.4f",
                alt.labels,
                sum(alt.scores),
            )
        return sorted_alt_sequences[0].labels, sorted_alt_sequences[0].scores

    def _fix_trailing_name_var_group(
        self, labels: list[str], scores: list[float]
    ) -> tuple[list[str], list[float]]:
        """Correct invalid NAME_VAR sequence due to having trailing NAME_VAR groups not
        followed by B_NAME_TOK by finding an alternative sequence that maximises the
        total sequence score.

        There are two cases that we explicitly handle here:

        1. There is not a B_NAME_TOK in the sequence at all.
           In this case, we take the last NAME_VAR group and generate all possible
           combinations of *_NAME_TOK by varying the number of elements of the group
           that are changed starting at the end.
        2. There is a B_NAME_TOK in the sequence, before a NAME_VAR group.
           In this case, we take all the NAME_VAR and NAME_SEP labels after the
           B_NAME_TOK and convert each label to the highest scoring label that isn't
           NAME_VAR or NAME_SEP.

        Parameters
        ----------
        labels : list[str]
            Invalid label sequence.
        scores : list[float]
            Scores for invalid label sequence.

        Returns
        -------
        tuple[list[str], list[float]]
            List of labels, list of scores.
        """
        alternative_sequences = []

        name_var_idx = [i for i, label in enumerate(labels) if label == "NAME_VAR"]
        name_var_groups = [list(g) for g in group_consecutive_idx(name_var_idx)]
        name_tok_idx = [i for i, label in enumerate(labels) if "NAME_TOK" in label]

        if name_tok_idx == []:
            # There's no B_NAME_TOK in the sequence, so take the last NAME_VAR group
            # and generate the alternative sequences by converting incrementally more of
            # the elements of this group to *_NAME_TOK.
            name_var_group = name_var_groups[-1]
            for sublist_idx in incremental_sublists(name_var_group, reverse=True):
                alt_labels = labels.copy()
                alt_scores = scores.copy()
                for i, idx in enumerate(reversed(sublist_idx)):
                    if i == 0:
                        alt_labels[idx] = "B_NAME_TOK"
                        alt_scores[idx] = self.marginal("B_NAME_TOK", idx)
                    else:
                        alt_labels[idx] = "I_NAME_TOK"
                        alt_scores[idx] = self.marginal("I_NAME_TOK", idx)

                alternative_sequences.append(
                    AlternativeSequence(
                        labels=alt_labels,
                        scores=alt_scores,
                    )
                )
        else:
            name_var_sep_idx_after_name_tok = [
                i
                for i, label in enumerate(labels)
                if label in ["NAME_VAR", "NAME_SEP"] and i > max(name_tok_idx)
            ]
            if len(name_var_sep_idx_after_name_tok) > 0:
                # There is more than one NAME_VAR (or NAME_SEP) after the last
                # *_NAME_TOK group. Convert these labels in these groups to the next
                # highest scoring label that isn't NAME_VAR, NAME_SEP or NAME_MOD.
                alt_labels = labels.copy()
                alt_scores = scores.copy()
                for idx in name_var_sep_idx_after_name_tok:
                    alt_labels[idx], alt_scores[idx] = self.marginal_with_exclusions(
                        idx, {"NAME_VAR", "NAME_SEP", "NAME_MOD"}
                    )

                alternative_sequences.append(
                    AlternativeSequence(
                        labels=alt_labels,
                        scores=alt_scores,
                    )
                )

        if not alternative_sequences:
            return labels, scores

        sorted_alt_sequences = sorted(
            alternative_sequences, key=lambda s: sum(s.scores), reverse=True
        )
        logger.debug("Original sequence: %s had total score %.4f", labels, sum(scores))
        for alt in sorted_alt_sequences:
            logger.debug(
                "Alternative sequence: %s has total score %.4f",
                alt.labels,
                sum(alt.scores),
            )
        return sorted_alt_sequences[0].labels, sorted_alt_sequences[0].scores


class NumpyViterbiInference:
    def __init__(
        self,
        labels: dict[str, int],
        feature_weights: dict[str, dict[str, float | int]],
        transition_weights: dict[str, dict[str, float | int]],
        scale_factor: float,
        zero_offset: float,
        dtype: np.dtype,
    ) -> None:
        """
        Parameters
        ----------
        labels : dict[str, int]
            Dict mapping label string to index.
        feature_weights : dict[str, dict[str, int | float]]
            Dict of weights for each feature-label combination.
        transition_weights : dict[str, dict[str, int | float]]
            Dict of weights for each label-label transition.
        scale_factor : float
            Quantization scale factor.
        zero_offset : float
            Quantization zero offset.
        weight_dtype : np.dtype
            Data type of weights.
        """
        self.label_to_idx = labels
        self.idx_to_label = {idx: label for label, idx in self.label_to_idx.items()}
        self.n_labels = len(labels)
        self.n_features = len(feature_weights)
        self.scale_factor = scale_factor
        self.zero_offset = zero_offset

        self._set_constraint_label_idx()
        self.transition_constraint_mask = None

        # Create a NumPy matrix with size (n_features, n_labels) and populate with the
        # weights.
        # Build the dict mapping feature to index at the same time.
        self.features_to_idx = {}
        self.emission_weights = np.zeros((self.n_features, self.n_labels), dtype=dtype)
        for feature, label_weight in feature_weights.items():
            feature_idx = len(self.features_to_idx)
            self.features_to_idx[feature] = feature_idx
            for label, weight in label_weight.items():
                label_idx = self.label_to_idx[label]
                self.emission_weights[feature_idx, label_idx] = weight

        # Create a NumPy matrix with size (n_labels, n_labels) and populate with the
        # weights.
        self.transition_weights = np.zeros((self.n_labels, self.n_labels), dtype=dtype)
        for prev_label, label_weights in transition_weights.items():
            prev_label_idx = self.label_to_idx[prev_label]
            for current_label, weight in label_weights.items():
                current_label_idx = self.label_to_idx[current_label]
                self.transition_weights[prev_label_idx, current_label_idx] = weight

        # Calculate the de-quantized transition weights now because these do not change.
        self.dq_transition_weights = self._dequantize_affine(self.transition_weights)

        # Attribute to store marginals matrix once labels have been predicted for a
        # sequence.
        self.marginals = np.array([])

    def __repr__(self):
        return f"NumpyViterbiInference(labels={sorted(self.label_to_idx.keys())})"

    def _dequantize_affine(self, weights: np.ndarray) -> np.ndarray:
        """Restores the float values from quantized weights by reversing affine scaling.

        w = (w_q - zero_offset) * scale

        Parameters
        ----------
        weights : np.ndarray
            Weights to de-quantize.

        Returns
        -------
        np.ndarray
            De-quantized weights.
        """
        return (weights.astype(np.float32) - self.zero_offset) / self.scale_factor

    def _features_to_idx_array(self, features: set[str]) -> list[int]:
        """Map set of feature strings to row indices in emission matrix.

        Parameters
        ----------
        features : set[str]
            Set of feature strings to return indices of.

        Returns
        -------
        list[int]
            List of integer indices for string features.
        """
        return [
            self.features_to_idx[feat]
            for feat in features
            if feat in self.features_to_idx
        ]

    def _precompute_constraint_mask(self) -> np.ndarray:
        """Compute constraint mask.

        This is a boolean matrix of shape (n_labels, n_labels) where a value of 1 means
        that the transition from previous label (row) to current label (column) is
        forbidden.

        Returns
        -------
        np.ndarray
            Boolean matrix indicating forbidden transitions.

        """
        mask = np.zeros((self.n_labels, self.n_labels), dtype=np.bool_)

        for prev_label, constrained_labels in PROHIBITED_TRANSITIONS.items():
            prev_idx = self.label_to_idx[prev_label]
            for idx in [self.label_to_idx[label] for label in constrained_labels]:
                mask[prev_idx, idx] = 1

        return mask

    def _set_constraint_label_idx(self) -> None:
        """Set attributes specifying the index of labels used in transition constraints
        during decoding.

        If any of the labels are missing from the model, we set
        transition_constraints_possible=False and decoding will be performed without
        the constraints applied.
        """
        self.transition_constraints_possible = True
        missing_labels = []

        self.b_name_idx = self.label_to_idx.get("B_NAME_TOK")
        if self.b_name_idx is None:
            self.transition_constraints_possible = False
            missing_labels.append("B_NAME_TOK")

        self.i_name_idx = self.label_to_idx.get("I_NAME_TOK")
        if self.i_name_idx is None:
            self.transition_constraints_possible = False
            missing_labels.append("I_NAME_TOK")

        self.name_sep_idx = self.label_to_idx.get("NAME_SEP")
        if self.name_sep_idx is None:
            self.transition_constraints_possible = False
            missing_labels.append("NAME_SEP")

        self.name_var_idx = self.label_to_idx.get("NAME_VAR")
        if self.name_var_idx is None:
            self.transition_constraints_possible = False
            missing_labels.append("NAME_VAR")

        self.name_mod_idx = self.label_to_idx.get("NAME_MOD")
        if self.name_mod_idx is None:
            self.transition_constraints_possible = False
            missing_labels.append("NAME_MOD")

        if not self.transition_constraints_possible:
            logger.debug(
                "The following labels are missing from the model: %s.", missing_labels
            )
            logger.debug(
                "Transition constraints during model decoding will not be applied."
            )

    def predict_sequence(
        self, features_seq: list[set[str]], constrain_transitions: bool = True
    ) -> tuple[list[str], list[float]]:
        """Predict the label sequence using Viterbi algorithm for a sequence of tokens
        described by sequence of features sets.

        If constrain_transitions is True, then transitions that are not allowed by the
        labelling scheme are enforced:
        * I_NAME_TOK is prohibited if B_NAME_TOK has not occurred since the start of the
          sentence or since the last NAME_SEP label.
        * NAME_SEP is prohibited if B_NAME_TOK, NAME_MOD or NAME_VAR has not occurred
          since the start of the sentence.

        Parameters
        ----------
        features_seq : list[set[str]]
            List of sets of features for tokens in sequence.
        constrain_transitions : bool, optional
            If True, enforce label transition constraints.
            Default is True.

        Returns
        -------
        tuple[list[str], list[float]]
            (List of labels, list of confidences) for the sequence.
        """
        seq_len = len(features_seq)

        # Only compute the transition constraint mask if we're constraining transitions.
        if (
            constrain_transitions
            and self.transition_constraints_possible
            and self.transition_constraint_mask is None
        ):
            self.transition_constraint_mask = self._precompute_constraint_mask()

        # Pre-compute state scores for all elements of sequence from emission matrix.
        # Rows: sequence elements
        # Columns: labels
        state_scores = np.zeros((seq_len, self.n_labels), dtype=np.float64)
        for t, features in enumerate(features_seq):
            indices = self._features_to_idx_array(features)
            if len(indices) > 0:
                # Sum the weights for the selected features by column (label) and assign
                # to the correct row of the emission_scores matrix.
                state_scores[t] = self.emission_weights[indices].sum(axis=0)

        # Auxiliary matrix to track if B_NAME_TOK has occurred in the best path
        # for each label at each time step since the beginning or last NAME_SEP.
        # Rows: sequence elements
        # Columns: labels
        has_b_name = np.zeros((seq_len, self.n_labels), dtype=bool)
        # Auxiliary matrix to track if B_NAME_TOK, NAME_VAR or NAME_MOD has occurred in
        # the best path for each label at each time step since the beginning.
        # Rows: sequence elements
        # Columns: labels
        has_name_start = np.zeros((seq_len, self.n_labels), dtype=bool)

        # Initialize the Viterbi lattice as NumPy arrays.
        # One array for the scores, initialized to -inf. This is the best score for each
        # label given the previous label specified by the backpointers array.
        # One array for the backpointers, which hold the index of the previous label
        # that resulted in the score in the lattice_scores array.
        lattice_scores = np.full((seq_len, self.n_labels), -np.inf)
        backpointers = np.zeros((seq_len, self.n_labels), dtype=np.int8)

        # Deal with the first element of the sequence separately because the scores here
        # are only based on the emission features.
        lattice_scores[0] = state_scores[0]

        # Apply initial constraints (i.e., I_NAME_TOK and NAME_SEP cannot be first).
        if constrain_transitions and self.transition_constraints_possible:
            lattice_scores[0, self.i_name_idx] = -np.inf
            lattice_scores[0, self.name_sep_idx] = -np.inf
            # Update has_b_name matrix for first sequence element.
            has_b_name[0, self.b_name_idx] = True
            # Update has_name_start matrix for first sequence element.
            has_name_start[0, self.b_name_idx] = True
            has_name_start[0, self.name_mod_idx] = True
            has_name_start[0, self.name_var_idx] = True

        # Forward pass, starting at t=1 because we've already initialised t=0
        for t in range(1, seq_len):
            # Get the scores for each label from the previous lattice row.
            # [:, np.newaxis] rotates this into a column vector because this is the
            # previous label to the current label, so we need to broadcast across the
            # rows of the transition matrix.
            prev_el_scores = lattice_scores[t - 1][:, np.newaxis]

            # Candidates is a (n_label, n_label) shaped matrix containing the total
            # scores for transition from each previous label to the current label.
            # We broadcast the prev_el_scores across all rows in the transition
            # matrix and broadcast the emission_scores across all columns to end up
            # with the sum of relevant weights for each label -> label transition.
            candidates = prev_el_scores + self.transition_weights + state_scores[t]

            # Force the scores from constrained transitions to -inf
            if constrain_transitions and self.transition_constraints_possible:
                candidates[self.transition_constraint_mask] = -np.inf
                # Mask transitions to I_NAME_TOK from paths that lack a B_NAME_TOK
                invalid_prev_paths = ~has_b_name[t - 1]
                candidates[invalid_prev_paths, self.i_name_idx] = -np.inf
                # Mask transitions to NAME_SEP from paths that lack a B_NAME_TOK,
                # NAME_MOD or NAME_VAR
                invalid_prev_paths = ~has_name_start[t - 1]
                candidates[invalid_prev_paths, self.name_sep_idx] = -np.inf

            # Find the best score in each column and the index of the best score in each
            # column and save to the lattice_scores and backpointers matrices
            # respectively.
            lattice_scores[t] = np.max(candidates, axis=0)
            backpointers[t] = np.argmax(candidates, axis=0)

            # Update has_b_name matrix
            if constrain_transitions and self.transition_constraints_possible:
                # Inherit state from the best predecessor for each current label.
                # We are setting the value of for each column to the value from the
                # previous row (i.e. t-1) at the index given by backpointers[t] so that
                # we inherit whether the best sequence has a B_NAME_TOk.
                has_b_name[t] = has_b_name[t - 1, backpointers[t]]
                # If current label is B_NAME_TOK, the path now has a B_NAME_TOK
                has_b_name[t, self.b_name_idx] = True
                # If current label is NAME_SEP, the B_NAME_TOK requirement resets
                has_b_name[t, self.name_sep_idx] = False
                # And do the same for the has_name_start matrix.
                has_name_start[t] = has_name_start[t - 1, backpointers[t]]
                # If current label is B_NAME_TOK, NAME_VAR or NAME_MOD, then the path
                # now has a name start.
                has_name_start[t, self.b_name_idx] = True
                has_name_start[t, self.name_mod_idx] = True
                has_name_start[t, self.name_var_idx] = True

        # Back tracking through the lattice to find the best scoring sequence.
        label_indices = [0] * seq_len
        # Find the best label for the last element of the lattice, since there isn't a
        # backpointer for this.
        label_indices[-1] = int(np.argmax(lattice_scores[-1]))
        # Iterate backwards through the lattice.
        # At each step, append the backpointer that yielded the best score to the label
        # sequence.
        for t in range(seq_len - 2, -1, -1):
            label_indices[t] = int(backpointers[t + 1, label_indices[t + 1]])

        predicted_labels = [self.idx_to_label[idx] for idx in label_indices]

        self.marginals = self._compute_marginals(seq_len, state_scores)
        # Extract the confidence for the specific labels chosen by Viterbi
        confidences = [
            float(self.marginals[t, idx]) for t, idx in enumerate(label_indices)
        ]

        return predicted_labels, confidences

    def _compute_marginals(self, seq_len: int, state_scores: np.ndarray) -> np.ndarray:
        """Compute marginals using Log-Sum-Exp for numerical stability

        The marginal is calculated as
            `P(y_t = i| x) = alpha_{t, i} x beta_{t, i} / Z`

        Where P is the probability of the label at position t having the value i given
        the sequence x.
        alpha{t, i} is the sum of the scores for all possible paths from the start of
        the sequence to position t that end with label i.
        beta{t, i} is the sum of the scores for all possible paths from position t
        with label i to the end of the sequence.
        Z is the partition function, a normalisation term that is the total score of
        all possible paths through the sequence.
        The calculation is more straight forward and stable to implement as logs:
            `log(P) = log(alpha_{t, i}) + log(beta_{t, i}) - log(Z)`

        Parameters
        ----------
        seq_len : int
            Sequence length.
        state_scores : np.ndarray
            State score matrix.

        Returns
        -------
        np.ndarray
            Marginal probability matrix for each label at each position in the sequence.
        """
        # De-quantize state scores for marginal calculations.
        state_scores = self._dequantize_affine(state_scores)

        log_alpha = np.full((seq_len, self.n_labels), -np.inf)
        log_beta = np.full((seq_len, self.n_labels), -np.inf)

        # Forward pass
        log_alpha[0] = state_scores[0]
        for t in range(1, seq_len):
            # logsumexp(prev_alpha + transitions) + current_emissions
            # Get the scores for each label from the previous row of log_alpha.
            # [:, np.newaxis] rotates this into a column vector because this is the
            # previous label to the current label, so we need to broadcast across the
            # rows of the transition matrix.
            log_alpha[t] = (
                np.logaddexp.reduce(
                    log_alpha[t - 1][:, np.newaxis] + self.dq_transition_weights, axis=0
                )
                + state_scores[t]
            )

        # Backward pass
        log_beta[-1] = 0.0  # log(1)
        for t in range(seq_len - 2, -1, -1):
            # logsumexp(transitions + next_emissions + next_beta)
            log_beta[t] = np.logaddexp.reduce(
                self.dq_transition_weights + state_scores[t + 1] + log_beta[t + 1],
                axis=1,
            )

        # Log partition function Z
        log_z = np.logaddexp.reduce(log_alpha[-1])

        # Marginal Probabilities P(y_t | x) = exp(log_alpha + log_beta - log_z)
        log_marginals = log_alpha + log_beta - log_z
        return np.exp(log_marginals)

#!/usr/bin/env python3

import gzip
import io
import json
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import pycrfsuite


@dataclass
class CRFModelParameters:
    labels: dict[str, int]
    state_features: dict[str, dict[str, float | int]]
    transitions: dict[str, dict[str, float | int]]
    quantization_scale: float
    quantization_zero_offset: int


def quantize_bit_to_type(quantize_bits: int | None) -> str:
    """Map quantize bits to an appropriate data type.

    Parameters
    ----------
    quantize_bits : | int | None
        Quantize bits, or None if not quantized.

    Returns
    -------
    str
        String of data type.
    """
    if quantize_bits is None:
        return "float32"

    if quantize_bits <= 8:
        return "int8"
    elif quantize_bits <= 16:
        return "int16"
    else:
        return "int32"


def to_nested_dict(
    tuple_dict: dict[tuple[str, str], float],
) -> dict[str, dict[str, float | int]]:
    """Convert a dict when tuple keys to a nested dict.

    pycrfsuite._dumpparser.ParsedDump has the state_features and transitions attributes
    as dicts where the keys are (feature, label) tuples and the value is a weight.

    Convert dicts in this format to a nested dict, where the top level key is a feature
    and the value for each feature is a dict mapping the label to the weight for that
    feature.

    Parameters
    ----------
    tuple_dict : dict[tuple[str, str], float]
        Dict with tuple keys.

    Returns
    -------
    dict[str, dict[str, float | int]]
        Nested dict.
    """
    nested_dict = defaultdict(dict)
    for (feature, label), weight in tuple_dict.items():
        nested_dict[feature][label] = weight

    return dict(nested_dict)


def export_crfsuite_to_json(
    model: pycrfsuite.Tagger,  # type: ignore
    path: Path,
    quantize_bits: int | None,
    min_abs_weight: float | None,
) -> None:
    """Export crfsuite model to gzipped json file.

    The exported json file contains the following fields:

    * labels : dict[str int]
      Name of each label (key) and their index (value).
    * state_features :  dict[str, dict[str, float | int]]
      The weights for each feature for each label.
      The keys are the feature name.
      Each value is a dict containing the labels that have non-zero weights and the
      values of those weights.
    * transitions : dict[str, dict[str, float | int]]
      The weights for each label to label transition.
      The keys are the previous label.
      Each value is a dict containing the current labels that have non-zero weights and
      the values for those weights.

    Parameters
    ----------
    model : pycrfsuite.Tagger
        Trained model to export.
    path : Path
        Path to export model to.
    quantize_bits : int | None
        Number of bits to quantize the model to, or None to disable quantization.
    min_abs_weight : float | None
        Weights with an absolute value less than this are pruned, or None to disable
        weight pruning.
    """
    if not path.name.endswith(".json.gz"):
        raise ValueError("Output path must end with '.json.gz'.")

    info = model.info()
    params = CRFModelParameters(
        labels={k: int(v) for k, v in info.labels.items()},
        state_features=to_nested_dict(info.state_features),
        transitions=to_nested_dict(info.transitions),
        quantization_scale=1.0,
        quantization_zero_offset=0,
    )

    if min_abs_weight is not None:
        params = prune_weights(params, min_abs_weight)

    if quantize_bits is not None:
        params = quantize(params, quantize_bits)

    # We use gzip.GzipFile and io.TextIOWrapper so that we can set mtime=0 for the gzip.
    # This removes the timestamp from the output file meaning it is always identical
    # for the same set of model weights.
    with gzip.GzipFile(path, mode="wb", mtime=0) as gz:
        with io.TextIOWrapper(gz, encoding="utf-8") as f:
            json.dump(
                asdict(params) | {"weight_dtype": quantize_bit_to_type(quantize_bits)},
                f,
            )


def quantize(params: CRFModelParameters, nbits: int) -> CRFModelParameters:
    """Quantize weights to nbit signed integer using linear scaling.

    Parameters
    ----------
    params : CRFModelParameters
        CRF model parameters
    nbits : int
        Number of bits for integer scaling.

    Returns
    -------
    CRFModelParameters
        Model parameters with quantized state_features and transitions.
    """
    if nbits < 2 or nbits > 32:
        raise ValueError("Quantization is only realistic for 2 <= nbits <= 32.")

    max_weight = 0
    for label_weights in params.state_features.values():
        for w in label_weights.values():
            max_weight = max(max_weight, abs(w))
    for label_weights in params.transitions.values():
        for w in label_weights.values():
            max_weight = max(max_weight, abs(w))
    scale = (2 ** (nbits - 1) - 1) / max_weight

    quantized_state_features = defaultdict(dict)
    for feature, label_weights in params.state_features.items():
        for label, weight in label_weights.items():
            quantized_weight = round(weight * scale)
            if quantized_weight != 0:
                quantized_state_features[feature][label] = quantized_weight

    quantized_transitions = defaultdict(dict)
    for feature, label_weights in params.transitions.items():
        for label, weight in label_weights.items():
            quantized_weight = round(weight * scale)
            if quantized_weight != 0:
                quantized_transitions[feature][label] = quantized_weight

    params.state_features = dict(quantized_state_features)
    params.transitions = dict(quantized_transitions)
    params.quantization_scale = scale
    return params


def prune_weights(
    params: CRFModelParameters, min_abs_weight: float
) -> CRFModelParameters:
    """Prune weights by removing weights with absolute values less min_abs_weight.

    Parameters
    ----------
    params : CRFModelParameters
        CRF model parameters
    min_abs_weight : float
        Minimum absolute weight to keep.

    Returns
    -------
    CRFModelParameters
        Model parameters with pruned state_features and transitions.
    """
    pruned_state_features = defaultdict(dict)
    for feature, label_weights in params.state_features.items():
        for label, weight in label_weights.items():
            if abs(weight) >= min_abs_weight:
                pruned_state_features[feature][label] = weight

    pruned_transitions = defaultdict(dict)
    for feature, label_weights in params.transitions.items():
        for label, weight in label_weights.items():
            if abs(weight) >= min_abs_weight:
                pruned_transitions[feature][label] = weight

    params.state_features = dict(pruned_state_features)
    params.transitions = dict(pruned_transitions)
    return params

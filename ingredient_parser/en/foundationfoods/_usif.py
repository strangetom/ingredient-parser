#!/usr/bin/env python3

import logging
from collections import defaultdict
from functools import lru_cache

import numpy as np

from .._embeddings import GloVeModel
from .._loaders import load_embeddings_model
from ._ff_dataclasses import FDCIngredient, FDCIngredientMatch, IngredientToken
from ._ff_utils import load_fdc_ingredients, top_k_indices

logger = logging.getLogger("ingredient-parser.foundation-foods.usif")


class uSIF:
    """Modified implementation of Unsupervised Smooth Inverse Frequency [1]_ weighting
    scheme for calculation of sentence embedding vectors.

    This implementation is modified from the reference in the following ways:
    * It does not implement the piecewise common component removal, primarily to avoid
      introducing a new dependency.
    * It scales the vectors by a scale factor derived from the vocabulary rather than
      each phrase individually.

    References
    ----------
    .. [1] Kawin Ethayarajh. 2018. Unsupervised Random Walk Sentence Embeddings: A
       Strong but Simple Baseline. In Proceedings of the Third Workshop on
       Representation Learning for NLP, pages 91–100, Melbourne, Australia. Association
       for Computational Linguistics. https://aclanthology.org/W18-3012/

    Attributes
    ----------
    a : float
        'a' parameter.
    embeddings : GloVeModel
        GloVe embeddings model.
    embeddings_dimension : int
        Dimension of embeddings model.
    fdc_ingredients : list[FDCIngredient]
        Lists of FDC ingredients.
    min_prob : float
        Minimum token probability.
    token_prob : dict[str, float]
        Dictionary of token probabilities.
    """

    def __init__(self, embeddings: GloVeModel, fdc_ingredients: list[FDCIngredient]):
        """Initialize.

        Parameters
        ----------
        embeddings : GloVeModel
            GloVe embeddings model.
        fdc_ingredients : list[FDCIngredient]
            List of FDC ingredients.
        """
        self.embeddings = embeddings
        self.embeddings_dimension: int = embeddings.dimension

        self.fdc_ingredients: list[FDCIngredient] = fdc_ingredients
        self.token_prob: dict[str, float] = self._estimate_token_probability(
            self.fdc_ingredients
        )
        self.min_prob: float = min(self.token_prob.values())
        self.a: float = self._calculate_a_factor()

        # Calculate scale factor, used to normalise vectors. This is because a more
        # typical normalisation ((1.0 / np.linalg.norm(token_vectors, axis=0))) results
        # in only the signs being retained for a phrase comprising a single word (which
        # is quite often for ingredient names) because there is only one value per
        # column. Instead, we will normalise with _dim_scale which will retain the fine
        # detail of the embeddings instead of reducing one word vectors to patterns of
        # signs.
        vocab = np.array([embeddings[t] for t in self.token_prob if t in embeddings])
        norms = np.linalg.norm(vocab, axis=0)
        # Avoid divide by zero
        self._dim_scale = 1.0 / np.where(norms > 0, norms, 1.0)

        self._build_vector_index(self._embed_fdc_ingredients())

        # Generate dicts that map cluster name to indices of self.fdc_ingredients.
        self._cluster_to_index = defaultdict(list)
        for idx, fdc in enumerate(self.fdc_ingredients):
            self._cluster_to_index[fdc.cluster].append(idx)
        self._cluster_slices = {
            cluster: np.asarray(indices, dtype=np.intp)
            for cluster, indices in self._cluster_to_index.items()
        }

    def _estimate_token_probability(
        self, fdc_ingredients: list[FDCIngredient]
    ) -> dict[str, float]:
        """Estimate word probability from the frequency of occurrence of token in FDC
        ingredient descriptions.

        Parameters
        ----------
        fdc_ingredients : list[FDCIngredient]
            List of FDC ingredient objects.

        Returns
        -------
        dict[str, float]
            Dict of token: probability.
        """
        token_counts = defaultdict(int)
        for ingredient in fdc_ingredients:
            for token in ingredient.embedding_tokens:
                token_counts[token] += 1

        total = sum(token_counts.values())
        return {token: count / total for token, count in token_counts.items()}

    def _average_sentence_length(self) -> int:
        """Calculate average sentence length for FDC ingredient descriptions.

        Returns
        -------
        int
            Average sentence length.
        """
        token_count = 0
        sentence_count = 0
        for fdc in self.fdc_ingredients:
            token_count += len(fdc.embedding_tokens)
            sentence_count += 1

        return int(token_count / sentence_count)

    def _calculate_a_factor(self) -> float:
        """Calculate 'a' factor used in token weight calculations.

        Returns
        -------
        float
            'a' factor.
        """
        average_sentence_length = self._average_sentence_length()

        vocab_size = float(len(self.token_prob))
        threshold = 1 - (1 - 1 / vocab_size) ** average_sentence_length
        alpha = (
            len([token for token, prob in self.token_prob.items() if prob > threshold])
            / vocab_size
        )
        Z = 0.5 * vocab_size
        return (1 - alpha) / (alpha * Z)

    def _build_vector_index(self, vectors: np.ndarray) -> None:
        """Prepare the FDC vectors so that scoring a query is a single matrix-vector
        product.

        Vectors are L2-normalised up front so cosine similarity reduces to a dot
        product. Rows that are identical (many FDC entries share the same embedding
        tokens, e.g. the same food in different datasets) are collapsed so that they are
        scored once and, importantly, always receive exactly the same score. The
        consistent-top-result check relies on exact score ties.

        Rows with zero norm (every token weighted to 0) are left as zero vectors, giving
        them a cosine distance of 1 (i.e. no similarity) rather than NaN.

        Two arrays are created:
        _unique_unit_vectors: contains the unique embedding vectors for the FDC
        ingredients.
        _row_to_unique: Has one entry per entry in self.fdc_ingredients, which contains
        the row index of _unique_units_vectors that maps to the FDC ingredient at that
        position i.e. the unit vector for FDC ingredient with index i (in
        self.fdc_ingredients) can be found at row _row_to_unique[i] within
        _unique_unit_vectors.

        Parameters
        ----------
        vectors : np.ndarray
            Array with shape (n_fdc_ingredients, embeddings_dimension).
        """
        norms = np.linalg.norm(vectors, axis=1)
        unit = vectors / np.where(norms > 0, norms, 1.0)[:, np.newaxis]
        unique_rows, inverse = np.unique(unit, axis=0, return_inverse=True)

        self._unique_unit_vectors = np.ascontiguousarray(unique_rows)
        self._row_to_unique = inverse.reshape(-1)

    def _weight(self, token: str, pos_tag: str) -> float:
        """Return weight for token.

        This calculation is modified from the original papers [1]_ to add a multiplier
        to the weight based on the part of speech tag.
        The weight of a token is related to it's frequency in the corpus used to
        calculate the "a" factor - the idea being that more frequent tokens convey less
        useful meaning than lower frequency tokens.
        In this particular application, that isn't strictly true. The name of an
        ingredient conveys a lot of meaning but often occurs frequently in multiple
        entries in the FDC data. Therefore, we include a multiplier to the weight to
        increase the weight for nouns (i.e. ingredient names) and decrease it for verbs
        and adjectives (i.e. descriptive tokens).

        Parameters
        ----------
        token : str
            Token.
        pos_tag : str
            Part of speech of token.

        Returns
        -------
        float
            Token weight.
        """
        weight = self.a / (0.5 * self.a + self.token_prob.get(token, self.min_prob))
        if pos_tag.startswith("NN"):
            return 1.2 * weight
        elif pos_tag.startswith("JJ"):
            return 1.05 * weight
        elif pos_tag.startswith("VB"):
            return 0.7 * weight
        else:
            return weight

    def _embed_fdc_ingredients(self) -> np.ndarray:
        """Calculate embedding vectors for all FDC ingredients.

        Returns
        -------
        np.ndarray
            Array of embedded vectors for FDC ingredients.
            (n_fdc_ingredients, embeddings_dimension)
        """
        return np.vstack(
            [
                self._embed(
                    fdc.embedding_tokens, fdc.embedding_pos_tags, fdc.embedding_weights
                )
                for fdc in self.fdc_ingredients
            ]
        )

    def _embed(
        self, tokens: list[str], pos_tags: list[str], phrase_weight: list[float]
    ) -> np.ndarray:
        """Return single embedding vector for input tokens calculated from the weighted
        mean of the embeddings for each token.

        Parameters
        ----------
        tokens : list[str]
            List of input tokens.
        pos_tags : list[str]
            List of part of speech tags for tokens.
        phrase_weight : list[float]
            List of weight based on phrase position.

        Returns
        -------
        np.ndarray
            Embedding vector for input.
        """
        tokens_in_vocab = [
            (t, p, w)
            for t, p, w in zip(tokens, pos_tags, phrase_weight)
            if t in self.embeddings
        ]

        if not tokens_in_vocab:
            return np.zeros(self.embeddings_dimension)
        else:
            token_vectors = np.array(
                [self.embeddings[token] for token, _, _ in tokens_in_vocab]
            )
            normalised = token_vectors * self._dim_scale
            weighted = np.array(
                [
                    phrase_weight * self._weight(token, pos_tag) * normalised[i, :]
                    for i, (token, pos_tag, phrase_weight) in enumerate(tokens_in_vocab)
                ]
            )
            return np.mean(weighted, axis=0)

    @lru_cache(maxsize=256)
    def _query_similarities(self, tokens: tuple[IngredientToken]) -> np.ndarray:
        """Compute the cosine similarity between the vector for the input tokens and all
        FDC ingredients.

        Parameters
        ----------
        tokens : list[IngredientToken]
            List of tokens.

        Returns
        -------
        np.ndarray
            Array of cosine similarity values for each unique FDC vector.

        Raises
        ------
        ValueError
            Raised if none of the input tokens are in the embeddings.
        """
        vec = self._embed(
            [t.token for t in tokens], [t.pos_tag for t in tokens], [1] * len(tokens)
        )

        if not np.any(vec):
            raise ValueError(f"No tokens in embeddings for {tokens}.")

        norm = np.linalg.norm(vec)
        if norm > 0:
            return self._unique_unit_vectors @ (vec / norm)

        return np.zeros(len(self._unique_unit_vectors))

    def rank_matches(
        self,
        tokens: tuple[IngredientToken, ...],
        top_k: int,
        constrained_fdc_indices: np.ndarray | None = None,
    ) -> list[FDCIngredientMatch]:
        """Rank and score FDC Ingredients according to closest match to tokens.

        The score is the cosine distance, where smaller is better.

        .. important::

            This function assumes that prepare_tokens has already been called on the
            input tokens.

        Parameters
        ----------
        tokens : tuple[IngredientToken, ...]
            Tuple of tokens.
        top_k : int
            Number of highest ranking matches to return.
        constrained_fdc_indices : np.ndarray | None, optional
            Array of indices of FDC ingredients to constrain ranking to.
            If not provided, all FDC ingredients are ranked.

        Returns
        -------
        list[FDCIngredientMatch]
            Scored FDC ingredients, sorted by best (smallest) first.
        """
        unique_similarities = self._query_similarities(tuple(tokens))
        unique_scores = 1.0 - unique_similarities

        # If constrained_fdc_indices is provided, constrain the ranking to only
        # consider these indices.
        if constrained_fdc_indices is not None:
            # Expand score array so that there is a score for each permitted FDC
            # ingredient.
            scores = unique_scores[self._row_to_unique[constrained_fdc_indices]]
            # To avoid sorting the scores for every FDC ingredient, find the score of
            # the match at the top_kth position, then only sort scores less than or
            # equal to that. Because there are 11,000+ FDC ingredients, the effect of
            # this optimisation is quite substantial.
            order = top_k_indices(scores, top_k, bigger_is_better=False)

            sorted_candidates = [
                FDCIngredientMatch(
                    fdc=self.fdc_ingredients[constrained_fdc_indices[idx]],
                    score=float(scores[idx]),
                )
                for idx in order
            ]
            return sorted_candidates

        # Fall through to this path is constrained_fdc_indices=None.
        # Expand score array so that there is a score for each FDC ingredient.
        scores = unique_scores[self._row_to_unique]

        # To avoid sorting the scores for every FDC ingredient, find the score of the
        # match at the top_kth position, then only sort scores less than or equal to
        # that. Because there are 11,000+ FDC ingredients, the effect of this
        # optimisation is quite substantial.
        order = top_k_indices(scores, top_k, bigger_is_better=False)
        sorted_candidates = [
            FDCIngredientMatch(fdc=self.fdc_ingredients[idx], score=float(scores[idx]))
            for idx in order
        ]
        return sorted_candidates

    def cluster_similarity(
        self,
        tokens: tuple[IngredientToken, ...],
        top_k: int = 4,
        nouns_only: bool = False,
    ) -> list[tuple[str, float]]:
        """Calculate the cosine similarity scores for the input ingredient name to each
        FDC ingredient cluster.

        The score is determined by the mean of the top_k most similar FDC ingredients in
        each cluster to the vector for the input tokens. Similarity is determined using
        cosine similarity.

        .. important::

            This function assumes that prepare_tokens has already been called on the
            input tokens.

        Parameters
        ----------
        tokens : tuple[IngredientToken, ...]
            Tuple of tokens.
        top_k : int
            Number of most similar FDC ingredients to calculate the cluster similarity
            from.

        Returns
        -------
        list[tuple[str, float]]
            List of (cluster name, cosine similarity) pairs, ordered by most similar
            first.

        Raises
        ------
        ValueError
            Raised the vector for input comprises zeros.
            i.e. none of the tokens are in the embeddings.
        """
        if nouns_only and any(t.pos_tag.startswith("N") for t in tokens):
            # We should only do this if there is a noun. If there isn't a noun, fallback
            # to using all provided tokens.
            # We need to be only passed tokens that are in the embeddings - raise
            # exception if none of the nouns are in the embeddings.
            tokens = tuple(t for t in tokens if t.pos_tag.startswith("N"))

        # Calculate the cosine similarity between the vector for the input tokens
        # and every FDC ingredient.
        similarities = self._query_similarities(tokens)[self._row_to_unique]

        # Take the top 4 cosine similarity scores for FDC ingredients in each cluster
        # and average them.
        scores = {}
        for cluster, indices in self._cluster_slices.items():
            top = similarities[indices]
            if top.size > top_k:
                # Get top_k largest values.
                # .partition rearranges the array to the kth element is in the position
                # it would be in the sorted array with everything smaller before it and
                # everything larger after it (but unordered).
                # We can then grab the last top_k values to get the top_k largest.
                # This is much faster than sorting the entire array.
                top.partition(top.size - top_k)
                top = top[-top_k:]
            scores[cluster] = float(top.sum()) / top.size

        # Return (cluster, score) tuples in best first order.
        return [
            (cluster, float(score))
            for cluster, score in sorted(
                scores.items(), key=lambda item: item[1], reverse=True
            )
        ]

    def get_indices_for_clusters(self, clusters: set[str]) -> np.ndarray:
        """Return indices for FDC ingredient belonging to input clusters.

        We return indices here (rather than FDC IDs) because each ranking technique
        uses slicing to select only the ingredients that belonging to the clusters.
        Therefore we can do this process once here.

        Parameters
        ----------
        clusters : set[str]
            Set of cluster names to return FDC IDs for.

        Returns
        -------
        np.ndarray
            Array of indices for FDC ingredients belonging to input clusters.
        """
        return np.sort(np.concatenate([self._cluster_slices[c] for c in clusters]))


@lru_cache
def get_usif_ranker() -> uSIF:
    """Cached function for returning instantiated uSIF object.

    Returns
    -------
    uSIF
        Instantiation uSIF object.
    """
    logger.debug("Initializing uSIF ranker.")
    embeddings = load_embeddings_model()
    fdc_ingredients = load_fdc_ingredients()
    return uSIF(embeddings, fdc_ingredients)

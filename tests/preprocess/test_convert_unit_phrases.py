import pytest

from ingredient_parser.en import PreProcessor


@pytest.fixture
def p():
    """Define an empty PreProcessor object to use for testing the PreProcessor
    class methods.
    """
    return PreProcessor(".", custom_units={})


class TestPreProcessor_convert_unit_phrases:
    def test_can_sizes(self, p: PreProcessor):

        # number 1
        input_sentences_dict = {
            "1 number_one_can tomato puree": [
                "1 number 1 can tomato puree",
                "1 no 1 can tomato puree",
                "1 no. 1 can tomato puree",
                "1 can (no. 1) tomato puree",
                "1 #1 can tomato puree",
            ],
            "2 number_one_can tomato puree": [
                "2 number 1 cans tomato puree",
                "2 no 1 cans tomato puree",
                "2 no. 1 cans tomato puree",
                "2 cans (no. 1) tomato puree",
                "2 #1 cans tomato puree",
            ],
            "1 number_two_can tomato puree": [
                "1 number 2 can tomato puree",
                "1 no 2 can tomato puree",
                "1 no. 2 can tomato puree",
                "1 can (number 2) tomato puree",
                "1 can (#2) tomato puree",
            ],
            "2 number_two_can tomato puree": [
                "2 number 2 cans tomato puree",
                "2 no 2 cans tomato puree",
                "2 no. 2 cans tomato puree",
                "2 cans (number 2) tomato puree",
                "2 cans (#2) tomato puree",
            ],
            "1 number_three_can tomato puree": [
                "1 number 3 can tomato puree",
                "1 no 3 can tomato puree",
                "1 no. 3 can tomato puree",
            ],
            "2 number_three_can tomato puree": [
                "2 number 3 cans tomato puree",
                "2 no 3 cans tomato puree",
                "2 no. 3 cans tomato puree",
            ],
            "1 number_ten_can tomato puree": [
                "1 number 10 can tomato puree",
                "1 no 10 can tomato puree",
                "1 no. 10 can tomato puree",
            ],
            "2 number_ten_can tomato puree": [
                "2 number 10 cans tomato puree",
                "2 no 10 cans tomato puree",
                "2 no. 10 cans tomato puree",
            ],
            "1 number_two_half_can tomato puree": [
                "1 number 2.5 can tomato puree",
                "1 number 2#1$2 can tomato puree",
                "1 no 2.5 can tomato puree",
                "1 no. 2.5 can tomato puree",
                "1 can (number 2#1$2) tomato puree",
                "1 can (number 2.5) tomato puree",
                "1 can (#2#1$2) tomato puree",
            ],
            "2 number_two_half_can tomato puree": [
                "2 number 2.5 cans tomato puree",
                "2 number 2#1$2 cans tomato puree",
                "2 no 2.5 cans tomato puree",
                "2 no. 2.5 cans tomato puree",
                "2 cans (number 2#1$2) tomato puree",
                "2 cans (number 2.5) tomato puree",
                "2 cans (#2#1$2) tomato puree",
            ],
            "1 number_three_hundred_can tomato puree": [
                "1 number 300 can tomato puree",
                "1 no 300 can tomato puree",
                "1 no. 300 can tomato puree",
            ],
            "2 number_three_hundred_can tomato puree": [
                "2 number 300 cans tomato puree",
                "2 no 300 cans tomato puree",
                "2 no. 300 cans tomato puree",
            ],
        }

        for output_sentence, input_sentences in input_sentences_dict.items():
            for sentence in input_sentences:
                assert p._convert_unit_phrases(sentence) == output_sentence

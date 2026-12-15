"""The conversation ID of the agent's first words is reserved: the Chat
turn holds the same name as First words, since a use case may not import
another, and the two may never drift apart. The tests in
test_first_words_id_and_late_names.py hold the refusal itself."""

from theophilus.use_cases import chat_turn, first_words


def test_the_chat_turn_reserves_the_first_words_own_id():
    assert chat_turn.FIRST_WORDS == first_words.FIRST_WORDS == "first_words"

import pytest

from free_english_api.voice import ConversationPartner, NotConfigured, SpeechRecognizer, Turn, UnconfiguredPartner, UnconfiguredRecognizer


def test_stubs_implement_the_protocols():
    assert isinstance(UnconfiguredRecognizer(), SpeechRecognizer)
    assert isinstance(UnconfiguredPartner(), ConversationPartner)


def test_stubs_refuse_until_configured():
    with pytest.raises(NotConfigured):
        UnconfiguredRecognizer().transcribe(b"")
    with pytest.raises(NotConfigured):
        UnconfiguredPartner().reply([Turn(role="learner", text="Hello")], level="A1")

"""Optional local translation of a reply after its facts have been selected."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re


LANGUAGE_TOKENS = {"ms": "zsm_Latn", "id": "ind_Latn", "zh": "zho_Hans"}
PROTECTED = re.compile(r"\b(?:[A-Z]+[-_][A-Z0-9_-]+|\d+(?:[.,]\d+)?)\b")


@dataclass(frozen=True)
class ReplyTranslation:
    text: str
    language: str
    status: str


class LocalReplyTranslator:
    def __init__(self, model_dir):
        self.model_dir = Path(model_dir)
        self._engine = None
        self._pieces = None

    def _translate(self, text, target):
        if self._engine is None:
            import ctranslate2
            import sentencepiece

            pieces = sentencepiece.SentencePieceProcessor(
                model_file=str(self.model_dir / "sentencepiece.bpe.model")
            )
            self._engine = ctranslate2.Translator(
                str(self.model_dir), device="cpu", compute_type="int8", intra_threads=4
            )
            self._pieces = pieces
        source = ["eng_Latn", *self._pieces.encode(text, out_type=str), "</s>"]
        if len(source) > 240:
            raise ValueError("Reply is too long for this prototype.")
        prefix = [LANGUAGE_TOKENS[target]]
        result = self._engine.translate_batch(
            [source], target_prefix=[prefix], beam_size=3, max_decoding_length=300
        )
        tokens = result[0].hypotheses[0]
        if tokens[:1] != prefix or len(tokens) >= 299:
            raise ValueError("Translation could not be decoded completely.")
        return self._pieces.decode(tokens[1:]).strip()

    def translate(self, text, target, *, protected_terms=()):
        """Return English with a status if translation is unavailable or unsafe to show."""
        if target == "en":
            return ReplyTranslation(text, "en", "original")
        if target not in LANGUAGE_TOKENS:
            return ReplyTranslation(text, "en", "unsupported_language")
        try:
            output = self._translate(text, target)
        except (ImportError, OSError, RuntimeError, ValueError):
            return ReplyTranslation(text, "en", "translation_unavailable")

        # These checks catch changed numbers and identifiers, not changes in meaning.
        if (not output or output == text
                or Counter(PROTECTED.findall(text)) != Counter(PROTECTED.findall(output))
                or any(term in text and text.count(term) != output.count(term)
                       for term in protected_terms if term)):
            return ReplyTranslation(text, "en", "translation_rejected")
        return ReplyTranslation(output, target, "translated")


def translate_answer(response, target, translator, *, protected_terms=()):
    """Adapt an English service response without changing its evidence or routing fields."""
    original = response["answer"]
    translated = translator.translate(original, target, protected_terms=protected_terms)
    return {
        **response,
        "answer": translated.text,
        "original_answer": original,
        "reply_language": translated.language,
        "translation_status": translated.status,
    }

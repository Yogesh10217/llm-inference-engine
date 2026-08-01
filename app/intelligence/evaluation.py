import json

class EvaluationFramework:
    """
    Automatic evaluation of responses.
    """

    @staticmethod
    def check_json_validity(response_text: str) -> bool:
        """Check if the response is valid JSON."""
        try:
            # Strip markdown if present
            if response_text.startswith("```json"):
                response_text = response_text.replace("```json", "").replace("```", "").strip()
            json.loads(response_text)
            return True
        except ValueError:
            return False

    @staticmethod
    def calculate_bleu(reference: str, hypothesis: str) -> float:
        """Stub for BLEU score calculation."""
        # In a real implementation, use nltk.translate.bleu_score
        return 1.0 if reference == hypothesis else 0.5

    @staticmethod
    def calculate_rouge(reference: str, hypothesis: str) -> float:
        """Stub for ROUGE score calculation."""
        # In a real implementation, use rouge-score
        return 1.0 if reference == hypothesis else 0.5

    @staticmethod
    def semantic_similarity(text1: str, text2: str) -> float:
        """Stub for semantic similarity."""
        # In a real implementation, use sentence-transformers or embeddings
        return 1.0 if text1 == text2 else 0.8

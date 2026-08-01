import pytest
from app.intelligence.quality_engine import QualityEngine

def test_quality_engine():
    engine = QualityEngine()
    
    # Normally this connects to Prometheus or evaluation db
    # We test the placeholder output for now
    quality_score = engine.get_score("openai")
    
    # The default implementation likely returns a float between 0 and 100
    assert isinstance(quality_score, float)
    assert 0 <= quality_score <= 100

import pytest
from app.intelligence.feedback_engine import FeedbackEngine
from app.intelligence.models import ProviderFeedback
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.core.database import Base

@pytest.mark.asyncio
async def test_feedback_engine():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    session_maker = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    from app.intelligence.quality_engine import QualityEngine
    feedback_engine = FeedbackEngine(QualityEngine())
    
    async with session_maker() as db:
        await feedback_engine.record_feedback(
            db=db,
            provider_id="openai",
            model_id="gpt-4",
            stars=5,
            reason="Great response"
        )
    
    async with session_maker() as db:
        from sqlalchemy import select
        result = await db.execute(select(ProviderFeedback))
        feedbacks = result.scalars().all()
        assert len(feedbacks) == 1
        assert feedbacks[0].provider_id == "openai"
        assert feedbacks[0].stars == 5

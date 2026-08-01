import pytest
from app.intelligence.routing_history import RoutingHistoryService
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from app.core.database import Base

@pytest.mark.asyncio
async def test_routing_history():
    # Use in-memory SQLite for testing
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        
    session_maker = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with session_maker() as db:
        await RoutingHistoryService.log_decision(
            db=db,
            model_id="gpt-4",
            provider_id="openai",
            reason="adaptive_score",
            score=95.0,
            estimated_cost=0.01,
            latency_ms=250.0,
            organization_id="org1",
        )
        
        history = await RoutingHistoryService.get_history(db)
        assert len(history) == 1
        assert history[0].model_id == "gpt-4"
        assert history[0].provider_id == "openai"
        assert history[0].reason == "adaptive_score"
        
        # Test cleanup
        await RoutingHistoryService.cleanup_old_records(db, days_to_keep=-1) # -1 means clean everything older than in the future
        
        history_after = await RoutingHistoryService.get_history(db)
        assert len(history_after) == 0

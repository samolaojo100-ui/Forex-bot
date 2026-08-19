import sys
from pathlib import Path

# Add project root to Python path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


from src.ai_engine import AIEngine


ai = AIEngine()


print("=" * 40)
print("AI ENGINE TEST")
print("=" * 40)


result = ai.evaluate_trade(
    trend="bullish",
    rsi=55,
    volatility=0.0012
)


print(result)


print("=" * 40)
print("AI ENGINE TEST COMPLETE")
print("=" * 40)
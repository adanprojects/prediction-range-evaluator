# Prediction Range Evaluator

A small Python library for evaluating directional predictions against observed high and low prices. Extracted from the author's trading research project. It does not place orders, connect to a broker, or access a database.

## Setup

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e . pytest
python -m pytest
```

## Example

```python
from datetime import datetime, timezone
from prediction_range import Prediction, evaluate_prediction

now = datetime.now(timezone.utc)
prediction = Prediction(
    symbol="EXAMPLE", timeframe="H1", source="demo", prediction_type="trend",
    direction="BEARISH", confidence=0.5, reasoning="Synthetic example",
    entry_price=100, target_price=98, target_pips=200, stop_price=101,
    estimated_hours=2, time_range_min_hours=1, time_range_max_hours=4,
    created_at=now,
)
result = evaluate_prediction(prediction, 100.2, 97.8, 98.1, now, pip_size=0.01)
print(result.outcome_type)  # target_hit
```

## Interpretation and limits

Supply the instrument's actual pip size and the high and low observed **after** prediction creation. Target and stop within the same range produce a conflicted outcome because the order of touches is unknown. Direction describes the larger price excursion from entry, not the closing return. The strict score is 1 only for an unambiguous target hit. It does not measure profitability. Data quality, spread, fees, slippage, liquidity, and execution are outside scope. The library does not establish predictive performance and has not been validated for live trading.

## Development

Tests use synthetic prices and require no credentials or external services. Contributions should include regression tests for both directions and ambiguous ranges. Licensed under MIT.

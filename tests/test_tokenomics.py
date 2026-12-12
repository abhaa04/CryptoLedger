import pytest

from core.tokenomics import CAP, UNIT, block_reward, calculate_fee, parse_amount


@pytest.mark.parametrize("text", ["0", "-1", "NaN", "Infinity", "0.000000001", "bad", 1.0])
def test_invalid_input(text):
    with pytest.raises(ValueError):
        parse_amount(text)


def test_precision_and_fees():
    assert parse_amount("0.00000001") == 1
    assert [calculate_fee(n) for n in (1, 999, 1000, 1001)] == [1, 1, 1, 2]


def test_rewards():
    assert [block_reward(h, 0) for h in (100, 101, 200, 201)] == [
        50 * UNIT, 25 * UNIT, 25 * UNIT, 125 * UNIT // 10]
    assert block_reward(1, CAP - 3) == 3
    assert block_reward(1, CAP) == block_reward(3301, 0) == 0
    with pytest.raises(ValueError):
        block_reward(1, CAP + 1)

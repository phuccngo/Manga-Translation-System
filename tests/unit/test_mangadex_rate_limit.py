"""TC-01: the token bucket never exceeds its rate and honours pauses (fake clock, no sleep)."""

import pytest

from manga_translation.ingestion.mangadex.rate_limit import TokenBucket

pytestmark = [pytest.mark.unit, pytest.mark.anyio]


class FakeTime:
    """Clock and sleep that advance virtual time instead of waiting."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _bucket(fake: FakeTime, rate: float, capacity: float) -> TokenBucket:
    return TokenBucket(rate, capacity, clock=fake.clock, sleep=fake.sleep)


async def test_burst_up_to_capacity_does_not_wait() -> None:
    fake = FakeTime()
    bucket = _bucket(fake, rate=5, capacity=5)
    for _ in range(5):
        assert await bucket.acquire() == 0
    assert fake.sleeps == []


async def test_average_rate_never_exceeds_limit() -> None:
    fake = FakeTime()
    bucket = _bucket(fake, rate=5, capacity=5)
    start = fake.now
    for _ in range(55):
        await bucket.acquire()
    # 5 from the initial burst, then 50 more at 5 per second.
    assert fake.now - start == pytest.approx(10.0)


async def test_per_minute_bucket_waits_for_the_next_token() -> None:
    fake = FakeTime()
    bucket = _bucket(fake, rate=40 / 60, capacity=40)
    for _ in range(40):
        await bucket.acquire()
    waited = await bucket.acquire()
    assert waited == pytest.approx(1.5)


async def test_tokens_refill_over_time_up_to_capacity() -> None:
    fake = FakeTime()
    bucket = _bucket(fake, rate=1, capacity=2)
    await bucket.acquire()
    await bucket.acquire()
    fake.now += 100
    assert await bucket.acquire() == 0
    assert await bucket.acquire() == 0
    assert await bucket.acquire() == pytest.approx(1.0)


async def test_pause_delays_the_next_request_and_empties_the_bucket() -> None:
    fake = FakeTime()
    bucket = _bucket(fake, rate=5, capacity=5)
    bucket.pause(30)
    assert await bucket.acquire() == pytest.approx(30.2)


async def test_shorter_pause_does_not_shorten_a_longer_one() -> None:
    fake = FakeTime()
    bucket = _bucket(fake, rate=1, capacity=1)
    bucket.pause(10)
    bucket.pause(2)
    bucket.pause(0)
    assert await bucket.acquire() == pytest.approx(11.0)


@pytest.mark.parametrize(("rate", "capacity"), [(0, 1), (-1, 1), (1, 0.5)])
def test_invalid_parameters_are_rejected(rate: float, capacity: float) -> None:
    with pytest.raises(ValueError, match="must be"):
        TokenBucket(rate, capacity)

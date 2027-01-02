"""A stand-in for apify.Actor with the few methods the Actors use, for tests and
local runs. It records every call in order, so a test can check that files are
saved before anything is charged. Charging follows the SDK's rule: events are
charged only while the run's maximum total charge allows.
"""
import logging
from decimal import Decimal

START_EVENT = "apify-actor-start"


class ChargeResult:
    def __init__(self, charged_count, event_charge_limit_reached):
        self.charged_count = charged_count
        self.event_charge_limit_reached = event_charge_limit_reached


class PricingInfo:
    def __init__(self, prices, max_total):
        self.per_event_prices = dict(prices)
        self.is_pay_per_event = bool(prices)
        self.max_total_charge_usd = max_total
        self.pricing_model = "PAY_PER_EVENT" if prices else None


class FakeChargingManager:
    def __init__(self, prices=None, max_total_charge_usd=None):
        self.prices = {k: Decimal(str(v)) for k, v in (prices or {}).items()}
        self.max_total = (Decimal("inf") if max_total_charge_usd is None
                          else Decimal(str(max_total_charge_usd)))
        # like the SDK: a priced apify-actor-start is charged once, before the Actor runs
        self.counts = {START_EVENT: 1} if START_EVENT in self.prices else {}

    def calculate_total_charged_amount(self):
        return sum((self.prices.get(e, Decimal(0)) * n for e, n in self.counts.items()), Decimal(0))

    def calculate_max_event_charge_count_within_limit(self, event_name):
        price = self.prices.get(event_name)
        if not price:
            return None
        left = (self.max_total - self.calculate_total_charged_amount()) / price
        return max(0, int(left)) if left.is_finite() else None

    def get_max_total_charge_usd(self):
        return self.max_total

    def get_pricing_info(self):
        return PricingInfo(self.prices, self.max_total)

    def charge(self, event_name, count):
        if not self.prices:  # not pay per event: the SDK ignores the charge
            return ChargeResult(0, False)
        fits = self.calculate_max_event_charge_count_within_limit(event_name)
        charged = count if fits is None else min(count, fits)
        self.counts[event_name] = self.counts.get(event_name, 0) + charged
        after = self.calculate_max_event_charge_count_within_limit(event_name)
        return ChargeResult(charged, after is not None and after == 0)


class FakeActor:
    def __init__(self, actor_input, prices=None, max_total_charge_usd=None):
        self.input = actor_input
        self.manager = FakeChargingManager(prices, max_total_charge_usd)
        self.dataset = []
        self.store = {}
        self.content_types = {}
        self.calls = []
        self.status = []
        self.failed = None
        self.listeners = {}
        self.log = logging.getLogger("fake-actor")

    async def get_input(self):
        return self.input

    async def push_data(self, data, charged_event_name=None):
        items = data if isinstance(data, list) else [data]
        self.dataset.extend(items)
        self.calls.append(("push_data", len(items)))

    async def set_value(self, key, value, content_type=None):
        self.store[key] = value
        self.content_types[key] = content_type
        self.calls.append(("set_value", key))

    async def charge(self, event_name, count=1):
        result = self.manager.charge(event_name, count)
        self.calls.append(("charge", event_name, result.charged_count))
        return result

    async def set_status_message(self, status_message, is_terminal=None):
        self.status.append(status_message)

    async def fail(self, exit_code=1, exception=None, status_message=None):
        self.failed = status_message or str(exception)
        self.calls.append(("fail", exit_code))

    def on(self, event_name, listener):
        self.listeners.setdefault(event_name, []).append(listener)

    def get_charging_manager(self):
        return self.manager

    def charged(self, event_name=None):
        """Total charged events, or of one event."""
        if event_name:
            return self.manager.counts.get(event_name, 0)
        return sum(self.manager.counts.values())


def run_local(run, argv, description):
    """`python3 -m src --input FILE --out DIR`: run the Actor's `run(actor)` on a
    FakeActor (nothing is charged) and write its key-value store and dataset into DIR."""
    import argparse
    import asyncio
    import json
    import os

    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--input", required=True, help="input JSON file")
    parser.add_argument("--out", required=True, help="folder for the files, dataset and OUTPUT")
    args = parser.parse_args(argv)
    with open(args.input, encoding="utf-8") as handle:
        actor = FakeActor(json.load(handle))
    asyncio.run(run(actor))
    os.makedirs(args.out, exist_ok=True)
    for key, value in actor.store.items():
        if isinstance(value, (bytes, bytearray)):
            with open(os.path.join(args.out, key), "wb") as handle:
                handle.write(value)
        else:
            with open(os.path.join(args.out, key + ".json"), "w", encoding="utf-8") as handle:
                json.dump(value, handle, indent=1, ensure_ascii=False)
                handle.write("\n")
    with open(os.path.join(args.out, "dataset.json"), "w", encoding="utf-8") as handle:
        json.dump(actor.dataset, handle, indent=1, ensure_ascii=False)
        handle.write("\n")
    for message in actor.status:
        print(message)
    if actor.failed:
        print("FAILED: " + actor.failed)
        return 1
    return 0

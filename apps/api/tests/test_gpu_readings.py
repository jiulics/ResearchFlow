"""Run the shipped read-only probe with deterministic nvidia-smi responses."""

import json
import subprocess

import pytest

from researchflow.remote import monitor

from .remote_watch_peer import SyntheticLinux

BASE = "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,memory.free"
EXTENDED = BASE + ",temperature.gpu,power.draw,power.limit"
GPU = '0, "Synthetic, card", 0, 0, 1024, 1024'


class Driver(SyntheticLinux):
    def __init__(self, *responses):
        super().__init__()
        self.responses = iter(responses)
        self.queries = []

    def check_output(self, args, **options):
        assert args[0] == "nvidia-smi" and args[2:] == ["--format=csv,noheader,nounits"]
        self.queries.append((args[1], options["timeout"]))
        data = next(self.responses)
        if isinstance(data, Exception):
            raise data
        return data

    def cards(self):
        return json.loads(self.execute(monitor.SAMPLE, ""))["gpus"]


def test_power_temperature_and_capacity_in_one_sample():
    driver = Driver(
        GPU + ", 46, 112.35, 210.00\n"
        "1, Synthetic B, 20, 321, 4096, 3500, [N/A], 0.00, [Not Supported]\n"
        "2, Synthetic C, [N/A], 500, 8000, 6000, 0, N/A, 320.5\n"
    )
    cards = driver.cards()
    assert driver.queries == [(EXTENDED, 5)]
    assert cards[0]["name"] == "Synthetic, card" and cards[0]["free"] == 1024
    assert [(c["temperature_c"], c["power_w"], c["power_limit_w"]) for c in cards] == [
        (46, 112.35, 210),
        (None, 0, None),
        (0, None, 320.5),
    ]


@pytest.mark.parametrize("values", ["nan, inf, -inf", "-300, -1, -1", "N/A, [N/A], unknown"])
def test_non_finite_and_invalid_values_are_gaps(values):
    (card,) = Driver(GPU + ", " + values).cards()
    assert card["util"] == 0
    assert card["temperature_c"] is card["power_w"] is card["power_limit_w"] is None


def test_unsupported_columns_fall_back_to_basic_query():
    driver = Driver(subprocess.CalledProcessError(2, "nvidia-smi"), GPU)
    (card,) = driver.cards()
    assert driver.queries == [(EXTENDED, 5), (BASE, 3)]
    assert card["power_w"] is None and card["temperature_c"] is None
    assert card["free"] == 1024


@pytest.mark.parametrize("error", [FileNotFoundError(), subprocess.TimeoutExpired("nvidia-smi", 5)])
def test_missing_driver_or_timeout_keeps_the_rest_of_the_host(error):
    driver = Driver(error)
    data = json.loads(driver.execute(monitor.SAMPLE, ""))
    assert data["gpus"] == [] and data["disk"]["free"] == 4
    assert driver.queries == [(EXTENDED, 5)]

#!/usr/bin/env python3

"""Tests for US_CA.py"""

import zipfile
from datetime import UTC, datetime
from logging import getLogger
from unittest.mock import patch

import pandas as pd

from electricitymap.contrib.parsers import US_CA
from electricitymap.contrib.types import ZoneKey


def test_exchange_uses_historical_pacific_day():
    target = datetime(2025, 1, 1, 6, 30, tzinfo=UTC)
    data = pd.DataFrame({"Time": ["22:30"], "Imports": [123]})
    with patch.object(pd, "read_csv", return_value=data) as read:
        events = US_CA.fetch_exchange(
            "US-CAL-BANC", "US-CAL-CISO", target_datetime=target
        )

    assert events[0]["datetime"] == target
    assert "/history/20241231/fuelsource.csv" in read.call_args.args[0]


def test_consumption_keeps_opening_midnight():
    target = datetime(2024, 7, 2, 6, 55, 30, tzinfo=UTC)
    data = pd.DataFrame(
        {
            "Time": ["00:00", "23:55", "00:00"],
            "Day Ahead Forecast": [0, 0, 0],
            "Current demand": [10000, 11000, 12000],
        }
    )
    with patch.object(pd, "read_csv", return_value=data) as read:
        events = US_CA.fetch_consumption(target_datetime=target)

    assert [event["consumption"] for event in events] == [10000, 11000]
    assert events[0]["datetime"] == datetime(2024, 7, 1, 7, tzinfo=UTC)
    assert "/history/20240701/netdemand.csv" in read.call_args.args[0]


def test_production_keeps_single_midnight():
    target = datetime(2024, 3, 1, 2, tzinfo=UTC)
    data = pd.DataFrame(
        {mode: [1] for mode in US_CA.PRODUCTION_MODES_MAPPING}
        | {"Time": ["00:00"], "Batteries": [0]}
    )
    with patch.object(pd, "read_csv", return_value=data):
        events = US_CA.fetch_production(target_datetime=target)

    assert len(events) == 1
    assert events[0]["datetime"] == datetime(2024, 2, 29, 8, tzinfo=UTC)


def test_snapshot_fetch_wind_solar_forecasts(snapshot):
    def _mock_get_oasis_data(*args, **kwargs) -> pd.DataFrame:
        MOCK_ZIP_FILENAME = "electricitymap/contrib/parsers/tests/mocks/US_CA/20250204_20250211_SLD_REN_FCST_DAM_20250214_04_52_10_v1.zip"

        # Read zip and extract the csv file
        with zipfile.ZipFile(MOCK_ZIP_FILENAME, "r") as z:
            csv_filename = z.namelist()[
                0
            ]  # Get the first file in the zip (there is only one file)
            with z.open(csv_filename) as f:  # Read the CSV file into a pandas DataFrame
                df = pd.read_csv(f)
        return df

    # Mock the call to _get_oasis_data with above (with patch)
    with patch(
        "electricitymap.contrib.parsers.US_CA._get_oasis_data", _mock_get_oasis_data
    ):
        parsed_wind_solar_forecasts = US_CA.fetch_wind_solar_forecasts(
            zone_key=ZoneKey("US-CAL-CISO"), logger=getLogger("test")
        )

    snapshot.assert_match(parsed_wind_solar_forecasts)


def test_snapshot_fetch_consumption_forecast(snapshot):
    def _mock_get_oasis_data(*args, **kwargs) -> pd.DataFrame:
        MOCK_ZIP_FILENAME = "electricitymap/contrib/parsers/tests/mocks/US_CA/20250219_20250227_SLD_FCST_7DA_20250221_01_09_58_v1.zip"

        # Read zip and extract the csv file
        with zipfile.ZipFile(MOCK_ZIP_FILENAME, "r") as z:
            csv_filename = z.namelist()[
                0
            ]  # Get the first file in the zip (there is only one file)
            with z.open(csv_filename) as f:  # Read the CSV file into a pandas DataFrame
                df = pd.read_csv(f)
        return df

    # Mock the call to _get_oasis_data with above (with patch)
    with patch(
        "electricitymap.contrib.parsers.US_CA._get_oasis_data", _mock_get_oasis_data
    ):
        result = US_CA.fetch_consumption_forecast(
            zone_key=ZoneKey("US-CAL-CISO"), logger=getLogger("test")
        )

    snapshot.assert_match(result)

"""Validate the sole authorized adjacent NASA month; never selects test dates."""

import argparse
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

from pvcomm.config.power import WeatherConfig
from pvcomm.storage.hashing import file_sha256
from pvcomm.weather import HistoricalWeather


def validate(directory: Path) -> dict[str, object]:
    source = json.loads((directory / "source.json").read_bytes())
    raw = json.loads(Path("configs/trials/v2-lite-30m.json").read_bytes())["simulation"]["weather"]
    raw.update(
        directory=str(directory.resolve()),
        source_id=source["source_id"],
        sha256=source["canonical_sha256"],
        source_start="2024-07-01T00:00:00+00:00",
    )
    config = WeatherConfig.model_validate(raw)
    if config.source_id != "NASA_POWER_Hourly_huixian_20240701_31":
        raise ValueError("only the authorized adjacent July input is accepted here")
    for name, record in source["files"].items():
        if Path(name).name != name or "\\" in name or not (directory / name).is_file():
            raise ValueError("invalid retained source manifest member")
        if file_sha256(directory / name) != record["sha256"]:
            raise ValueError("retained source snapshot hash mismatch")
    weather = HistoricalWeather(directory / "weather.json", config)
    start = datetime(2024, 7, 1, tzinfo=UTC)
    end = datetime(2024, 8, 1, tzinfo=UTC)
    expected = [start + timedelta(hours=i) for i in range(31 * 24)]
    if sorted(weather.rows) != expected:
        raise ValueError("July source must cover every one of its 744 UTC hours exactly")
    weather.sample(0)
    weather.sample(31 * 86400 - 0.001)
    return dict(
        passed=True,
        source_id=config.source_id,
        utc_start=start.isoformat(),
        utc_end_exclusive=end.isoformat(),
        hours=len(weather.rows),
        timezone="UTC",
        source_weather_sha256=file_sha256(directory / "weather.json"),
        source_manifest_sha256=file_sha256(directory / "source.json"),
        validated_fields="GHI/DNI/DHI/T2M/WS10M; unchanged units and strict bounds",
        production_freeze_allowed=False,
        outstanding=(
            "historical boundary reconciliation, physical feasibility and station state chains"
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = validate(args.directory)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps(result, indent=2))

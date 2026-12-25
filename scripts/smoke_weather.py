"""Explicit live weather smoke using public, non-sensitive place data."""
import argparse
import sys

from tools.weather import WeatherClient, WeatherError


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Open-Meteo with a public Indian town.")
    parser.add_argument("--town", required=True, help="Public town/district, never a private address")
    parser.add_argument("--region", required=True, help="State or district in matching result")
    args = parser.parse_args()
    client = WeatherClient()
    try:
        results = client.search_locations(args.town)
        matches = [item for item in results
                   if item.name.casefold() == args.town.strip().casefold()
                   and args.region.strip().casefold() in item.region.casefold()]
        if len(matches) != 1:
            print("No unique matching public town. Matches returned:")
            for item in results:
                print(item.label)
            return 1
        chosen = matches[0]
        snapshot = client.fetch(chosen)
        print("Public town:", chosen.label)
        print(snapshot.model_dump_json(indent=2))
        print("Live weather response accepted. This tests provider connectivity and schema, not farm-level accuracy.")
        return 0
    except WeatherError as error:
        print(str(error), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

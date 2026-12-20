"""Check consistency of the Cozy Dream Nights research release (standard library)."""
import csv
from recency import build_report
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent


def read(name):
    with (HERE / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    videos = read("benchmarks-videos.csv")
    ids = {row["video_id"] for row in videos}
    urls = {row["video_url"] for row in videos}
    channels = read("benchmarks-channels.csv")
    require(len(ids) == len(videos) >= 200, "Benchmark IDs must be unique, with at least 200 videos.")
    require(len({row["channel_display_name"] for row in channels}) == len(channels) >= 50,
            "Channel display names must be unique, with at least 50 entries.")
    require(all(parse_qs(urlsplit(row["video_url"]).query).get("v") == [row["video_id"]]
                and int(row["duration_seconds"]) >= 1200 for row in videos), "Invalid benchmark video.")
    require(sum(int(row["videos_in_sample"]) for row in channels) == len(videos),
            "Channel totals do not match the video catalog.")
    keywords = [line.split("|") for line in (HERE / "keywords.txt").read_text().splitlines()]
    terms = {term for _, *words in keywords for term in words}
    require(len({row[0] for row in keywords}) >= 20 and len(terms) >= 100, "Insufficient category or keyword coverage.")
    plan = read("trends-plan.csv")
    require(len({(row["geo"], row["window"]) for row in plan}) == 32, "Expected eight markets and four windows.")
    require(all(parse_qs(urlsplit(row["link"]).query).get("gprop") == ["youtube"] for row in plan),
            "Trends plan must use YouTube Search.")
    studio = read("studio-trends-2026-12-10.csv")
    require(len({row["term"] for row in studio}) == len(studio) == 10, "Expected ten unique Studio terms.")
    require(sum(row["shorts_gap"] == "true" for row in studio) == 4, "Expected four Shorts gaps.")
    require(all(not row["search_volume"] and row["source_basis"] == "user_supplied" for row in studio),
            "Studio inputs must retain attribution and blank search volume.")
    editorial = read("editorial.csv")
    require(len(editorial) == 10 and sum(bool(row["piloto"]) for row in editorial) == 5, "Invalid pilot matrix.")
    require(all(row["benchmark"] in urls and row["demanda"] == "nao_medida" for row in editorial),
            "An editorial benchmark is missing or demand is incorrectly labeled.")
    correction = read("recency-correction-2026-12-10.csv")
    computed = build_report(read("discovery-hits.csv"), "2026-12-10")
    require([{k: str(v) for k, v in row.items()} for row in computed] == correction,
            "Historical recency correction differs from raw snapshot.")
    print(f"PASS: {len(videos)} videos, {len(channels)} channel names, {len(terms)} keywords, "
          f"{len(plan)} Trends slices, {len(studio)} Studio searches and {len(editorial)} opportunities.")


if __name__ == "__main__":
    main()

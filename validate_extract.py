
import json
import csv
import re
from pathlib import Path
from collections import Counter, defaultdict
from datetime import date, timedelta


def validate_extraction():

    data_dir = Path("data/raw/daily")
    files = sorted(data_dir.glob("batch_2025-*.json"))

    if not files:
        raise FileNotFoundError("No 2025 JSON files found.")

    # Validation counters
    total_records = 0
    unique_ids = set()
    duplicate_ids = 0
    invalid_ids = 0
    records_by_date = Counter()
    batches_by_date = defaultdict(list)
    date_mismatches = 0

    required_fields = [
        "unique_key",
        "created_date",
        "agency",
        "complaint_type"
    ]

    missing_fields = Counter()
    pattern = re.compile(r"batch_(\d{4}-\d{2}-\d{2})_(\d+)\.json")

    # Process each file independently
    for i, file in enumerate(files, start=1):

        match = pattern.fullmatch(file.name)

        if not match:
            raise ValueError(f"Unexpected filename: {file.name}")

        file_date = match.group(1)
        offset = int(match.group(2))

        with open(file, "r", encoding="utf-8") as f:
            records = json.load(f)

        if not isinstance(records, list):
            raise ValueError(f"Expected JSON list: {file.name}")

        batches_by_date[file_date].append((offset, len(records)))

        for record in records:

            total_records += 1

            # Check missing fields
            for field in required_fields:
                if not record.get(field):
                    missing_fields[field] += 1

            # Validate unique request ID
            request_id = record.get("unique_key")

            if request_id:
                try:
                    request_id = int(request_id)

                    if request_id in unique_ids:
                        duplicate_ids += 1
                    else:
                        unique_ids.add(request_id)

                except (ValueError, TypeError):
                    invalid_ids += 1

            # Count creation dates
            created_date = record.get("created_date")

            if created_date:
                record_date = created_date[:10]
                records_by_date[record_date] += 1

                if record_date != file_date:
                    date_mismatches += 1

        if i % 250 == 0:
            print(f"Validated {i}/{len(files)} files...")

    # Check calendar coverage
    expected_dates = set()

    current_date = date(2025, 1, 1)
    end_date = date(2026, 1, 1)

    while current_date < end_date:
        expected_dates.add(str(current_date))
        current_date += timedelta(days=1)

    actual_dates = set(records_by_date.keys())
    missing_dates = sorted(expected_dates - actual_dates)
    unexpected_dates = sorted(actual_dates - expected_dates)

    # Check whether batch offsets are contiguous
    batch_gaps = []

    for day, batches in batches_by_date.items():

        expected_offset = 0

        for offset, length in sorted(batches):

            if offset != expected_offset:
                batch_gaps.append(
                    (day, expected_offset, offset)
                )

            expected_offset = offset + length

    # Save daily counts for later analysis
    output_dir = Path("data/validation")
    output_dir.mkdir(parents=True, exist_ok=True)

    output_file = output_dir / "2025_daily_counts.csv"

    with open(output_file, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["date", "request_count"])

        for day in sorted(expected_dates):
            writer.writerow([day, records_by_date[day]])

    # Print validation report
    print("\nEXTRACTION VALIDATION")
    print("----------------------")
    print(f"Files processed: {len(files):,}")
    print(f"Total records: {total_records:,}")
    print(f"Unique request IDs: {len(unique_ids):,}")
    print(f"Duplicate IDs: {duplicate_ids:,}")
    print(f"Invalid IDs: {invalid_ids:,}")

    print("\nDate validation:")
    print(f"Expected dates: {len(expected_dates)}")
    print(f"Dates found: {len(actual_dates & expected_dates)}")
    print(f"Missing dates: {len(missing_dates)}")
    print(f"Unexpected dates: {len(unexpected_dates)}")
    print(f"File/date mismatches: {date_mismatches}")
    print(f"Batch offset gaps: {len(batch_gaps)}")

    if missing_dates:
        print("Missing:", missing_dates)

    if unexpected_dates:
        print("Unexpected:", unexpected_dates)

    if batch_gaps:
        print("First batch gaps:", batch_gaps[:10])

    print("\nMissing required fields:")
    for field in required_fields:
        print(f"{field}: {missing_fields[field]:,}")

    print("\nDaily count checks:")
    print("2025-01-01:", records_by_date["2025-01-01"])
    print("2025-01-02:", records_by_date["2025-01-02"])
    print("2025-06-01:", records_by_date["2025-06-01"])

    print(f"\nDaily counts saved to: {output_file}")
    print("Validation complete.")


if __name__ == "__main__":
    validate_extraction()

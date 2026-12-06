import requests
import json
import time
from pathlib import Path
from datetime import date, timedelta
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

def extract_api(batch_size=1000):

    url = "https://data.cityofnewyork.us/resource/erm2-nwe9.json"

    session = requests.Session()

    retry_strategy = Retry(
        total=4,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"],
        respect_retry_after_header=True,
        raise_on_status=False
    )

    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("https://", adapter)

    current_date = date(2025,1,1)
    end_date = date(2026,1,1)

    total_extracted = 0

    output_dir = Path("data/raw/daily")
    output_dir.mkdir(parents=True, exist_ok=True)

    while current_date < end_date:
        offset = 0
        next_date = current_date + timedelta(days=1)

        while True:
        
        # Build params using the current offset
            params = {
            
                "$where": (
            f"created_date >= '{current_date}T00:00:00' "
            f"AND created_date < '{current_date + timedelta(days=1)}T00:00:00'"
        ),
                "$limit": batch_size,
                "$offset": offset,
                "$order": "created_date ASC, unique_key ASC"
            }

        # Record start time
            start_time = time.perf_counter()
        # Send GET request to the API
            response = session.get(url, params=params, timeout=(10,60))
        # Verify response was successful
            response.raise_for_status()
        # Convert response to JSON
            data = response.json()
            length = len(data)
        # Check whether any records were returned
            if not data:
                print("No more records to extract.")
                break

        # Save batch to a JSON file
            filename = f'batch_{current_date}_{offset}.json'

            with open(output_dir/filename, 'w', encoding='utf-8') as f:
                json.dump(data, f)
        # Update offset and total_extracted
            offset += length
            total_extracted += length
        # Print batch size and elapsed time
            elapsed_time = time.perf_counter() - start_time
            print(f"Extracted {length} records in {elapsed_time:.2f} seconds. Total extracted: {total_extracted}")
            if length < batch_size:
                print("Reached the end of available records for this date.")
                break
        current_date = next_date
        for old_file in output_dir.glob(f"batch_{current_date}_*.json"):
            old_file.unlink()

    print(f'API extraction completed: {total_extracted} records extracted in total.')
    return total_extracted


def main():
    extract_api(batch_size=1000)

if __name__ == "__main__":
    main()

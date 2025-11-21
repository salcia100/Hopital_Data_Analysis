import os
import requests
import zipfile
from tqdm import tqdm
import traceback

BASE_URL = "https://download.open.fda.gov/drug/event"
YEARS = list(range(2004, 2026))
SPECIAL = ["all_other"]
OUTPUT_DIR = "openfda_drug_events"


def log(msg):
    print(msg, flush=True)


def download_file(url, dest_path):
    log(f"[download_file] {url}")
    try:
        response = requests.get(url, stream=True, timeout=30)
        if response.status_code == 200:
            total = int(response.headers.get("content-length", 0))
            with open(dest_path, "wb") as f, tqdm(
                total=total,
                unit="B",
                unit_scale=True,
                desc=os.path.basename(dest_path),
            ) as bar:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        bar.update(len(chunk))
            return True
        return False
    except Exception as e:
        log(f"[download_file] ERROR: {e}")
        log(traceback.format_exc())
        return False


def unzip_and_remove(zip_path, extract_folder):
    try:
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(extract_folder)
        os.remove(zip_path)
    except Exception as e:
        log(f"[unzip_and_remove] ERROR: {e}")
        log(traceback.format_exc())


def try_parts(url_prefix, folder):
    """
    Skip probing if JSON for a given part already exists.
    """
    part = 1
    while True:
        part_str = f"{part:04d}"
        url_base = f"{url_prefix}-{part_str}-of-"

        # Skip part if already downloaded (any total count)
        existing = [
            f
            for f in os.listdir(folder)
            if f.startswith(f"drug-event-{part_str}") and f.endswith(".json")
        ]
        if existing:
            log(f"[try_parts] Already extracted part {part_str}, skipping network calls.")
            part += 1
            continue

        success = False

        for total_guess in range(part, 50):
            total_str = f"{total_guess:04d}"
            full_url = f"{url_base}{total_str}.json.zip"

            dest_zip = os.path.join(folder, os.path.basename(full_url))
            dest_json = dest_zip.replace(".zip", "")

            # Skip if JSON output already exists
            if os.path.exists(dest_json):
                log(f"[try_parts] JSON already exists: {dest_json}, skipping.")
                success = True
                break

            # HEAD request
            try:
                r = requests.head(full_url, timeout=15)
                log(f"[try_parts] HEAD {full_url} status={r.status_code}")
            except:
                continue

            if r.status_code == 200:
                # Download → unzip → remove zip
                if download_file(full_url, dest_zip):
                    unzip_and_remove(dest_zip, folder)
                success = True
                break

        if not success:
            log(f"[try_parts] No more parts for prefix: {url_prefix}")
            break

        part += 1


def process_year(year):
    folder = os.path.join(OUTPUT_DIR, str(year))
    os.makedirs(folder, exist_ok=True)

    for q in ["q1", "q2", "q3", "q4"]:
        url_prefix = f"{BASE_URL}/{year}{q}/drug-event"

        # Skip entire quarter if JSON already downloaded (0001-of-0001)
        single_json = os.path.join(folder, f"drug-event-0001-of-0001.json")
        if os.path.exists(single_json):
            log(f"[process_year] Single-file quarter already downloaded: {year}{q}")
            continue

        test_url = f"{url_prefix}-0001-of-0001.json.zip"

        # HEAD check only if JSON does NOT already exist
        try:
            r = requests.head(test_url, timeout=10)
            log(f"[process_year] HEAD {test_url} status={r.status_code}")
        except:
            continue

        if r.status_code == 404:
            continue

        try_parts(url_prefix, folder)


def process_special():
    for name in SPECIAL:
        folder = os.path.join(OUTPUT_DIR, name)
        os.makedirs(folder, exist_ok=True)

        url_prefix = f"{BASE_URL}/{name}/drug-event"
        try_parts(url_prefix, folder)


if __name__ == "__main__":
    for year in YEARS:
        process_year(year)
    process_special()

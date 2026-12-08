import difflib
import json
import os
import re
import shutil

try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ==============================================================================
# CONFIGURATION
# ==============================================================================
# Master folder containing your exported .usdz files from batch_convert.py
SOURCE_MODELS_DIR = r"G:\My Drive\3d objects\__Models\Vehicles\Real\__Full Size\STLs to process\USDZ_Exports"

# Folder where you drop raw downloaded pictures (jpg, webp, png)
RAW_IMAGES_DIR = r"G:\My Drive\3d objects\__Models\Vehicles\Real\__Full Size\STLs to process\raw_images"

# Website output folder (defaults to the folder where build_museum.py is saved)
SITE_DIR = os.path.dirname(os.path.abspath(__file__))
DEST_MODELS_DIR = os.path.join(SITE_DIR, "models")
PAGES_DIR = os.path.join(SITE_DIR, "pages")
THUMBNAILS_DIR = os.path.join(SITE_DIR, "thumbnails")
INDEX_FILE = os.path.join(SITE_DIR, "index.html")
FACTS_FILE = os.path.join(SITE_DIR, "facts.json")

# Google Apps Script URL for teacher visibility checkboxes
TEACHER_API_URL = "https://script.google.com/macros/s/AKfycbxFBtu9WUcgEeOaGEJQjmDhIrcM-rMwNDvA_oTztDLUCXGNTDmQ_NnAQ4gTMCw4T4n3/exec"

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")

GENERIC_WORDS = {
    "boeing", "north", "american", "douglas", "curtiss", "lockheed",
    "grumman", "consolidated", "chance", "vought", "bell", "junkers",
    "supermarine", "brewster", "model", "flying", "airshow", "usaf",
    "cropped", "legends", "season", "premiere"
}

# Ordered list of the 12 student-facing factbox fields
FACT_FIELDS = [
    ("length", "Length"),
    ("wingspan", "Wingspan"),
    ("engine_type", "Engine Type"),
    ("country_of_origin", "Country of Origin"),
    ("date_of_first_flight", "Date of First Flight"),
    ("number_produced", "Number Produced"),
    ("crew_capacity", "Crew Capacity"),
    ("passenger_capacity", "Passenger Capacity"),
    ("range", "Range"),
    ("top_speed", "Top Speed"),
    ("service_ceiling", "Service Ceiling"),
    ("max_takeoff_weight", "Max Takeoff Weight"),
]

# Sample starter entries (can be expanded via facts.json or Google Sheets later)
DEFAULT_CUSTOM_FACTS = {
    "1903_Wright_Flyer": {
        "length": "21 ft 1 in",
        "wingspan": "40 ft 4 in",
        "engine_type": "12 hp Wright water-cooled inline-4",
        "country_of_origin": "United States",
        "date_of_first_flight": "December 17, 1903",
        "number_produced": "1",
        "crew_capacity": "1 pilot",
        "passenger_capacity": "0",
        "range": "852 ft (longest flight)",
        "top_speed": "30 mph",
        "service_ceiling": "30 ft",
        "max_takeoff_weight": "750 lb",
        "fact": "Built by brothers Orville and Wilbur Wright, this wood-and-fabric flyer made the world's first controlled, powered airplane flight at Kitty Hawk, North Carolina—lasting 12 seconds and covering 120 feet!"
    },
    "1916_Fokker_Dr1": {
        "country_of_origin": "Germany",
        "date_of_first_flight": "1917",
        "fact": "With three stacked wings instead of two, this nimble triplane could climb steeply and turn tightly in the sky. It was made famous by the Red Baron!"
    },
    "1934_Lockheed_Model_10_Electra": {
        "country_of_origin": "United States",
        "date_of_first_flight": "February 23, 1934",
        "fact": "Famous aviator Amelia Earhart flew a Lockheed Electra on her daring 1937 attempt to fly all the way around the world."
    },
    "1936_Supermarine_Spitfire": {
        "country_of_origin": "United Kingdom",
        "date_of_first_flight": "March 5, 1936",
        "fact": "Known for its sleek elliptical wings that looked like bird wings, the Spitfire was fast, agile, and powered by the famous Rolls-Royce Merlin engine."
    },
    "2009_Boeing_787": {
        "country_of_origin": "United States",
        "date_of_first_flight": "December 15, 2009",
        "fact": "Built mostly from lightweight carbon-fiber composites instead of heavy aluminum, the 787 Dreamliner uses 20% less fuel and has wings that flex smoothly upward in flight!"
    }
}
# ==============================================================================


# ------------------------------------------------------------------------------
# STEP 1: SYNC NEW / UPDATED .USDZ MODELS INTO REPO MODELS FOLDER
# ------------------------------------------------------------------------------
def sync_usdz_models(official_ids):
    print("--- Step 1: Syncing .usdz Models to Web Folder ---")
    os.makedirs(DEST_MODELS_DIR, exist_ok=True)

    copied = 0
    skipped = 0

    for oid in official_ids:
        fname = f"{oid}.usdz"
        src_path = os.path.join(SOURCE_MODELS_DIR, fname)
        dest_path = os.path.join(DEST_MODELS_DIR, fname)

        needs_copy = True
        if os.path.exists(dest_path):
            src_stat = os.stat(src_path)
            dest_stat = os.stat(dest_path)
            # Skip if file size matches and destination is at least as new as source
            if src_stat.st_size == dest_stat.st_size and dest_stat.st_mtime >= src_stat.st_mtime - 1:
                needs_copy = False

        if needs_copy:
            shutil.copy2(src_path, dest_path)
            size_mb = os.path.getsize(dest_path) / (1024 * 1024)
            warn = " [WARNING: >50 MB GitHub threshold!]" if size_mb > 50 else ""
            print(f"  [COPIED] {fname} ({size_mb:.1f} MB){warn}")
            copied += 1
        else:
            skipped += 1

    print(f"Synced models: {copied} copied/updated, {skipped} already up to date.\n")


# ------------------------------------------------------------------------------
# STEP 2: THUMBNAIL ALIGNMENT & PNG CONVERSION
# ------------------------------------------------------------------------------
def normalize_words(text):
    text = text.lower()
    text = re.sub(r"\bd[\s._-]+(vii|iii|1)\b", r"d\1", text)
    text = re.sub(r"\b([a-z]{1,4})[\s._-]+(\d{1,3}[a-z]?)\b", r"\1\2", text)
    cleaned = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", cleaned).strip()


def model_core_tokens(oid):
    parts = oid.split("_")
    if parts and re.match(r"^\d{4}$", parts[0]):
        parts = parts[1:]
    return normalize_words(" ".join(parts)).split()


def score_match(img_stem, oid):
    norm_img = normalize_words(img_stem)
    img_token_set = set(norm_img.split())
    core_tokens = model_core_tokens(oid)
    core_phrase = " ".join(core_tokens)
    distinctive_tokens = [t for t in core_tokens if t not in GENERIC_WORDS and len(t) >= 2]

    if not norm_img or not core_tokens:
        return 0.0
    if norm_img == core_phrase:
        return 100.0
    if f" {core_phrase} " in f" {norm_img} ":
        return 95.0
    if distinctive_tokens and all(t in img_token_set for t in distinctive_tokens):
        return 90.0

    specific_hits = [
        t for t in distinctive_tokens
        if t in img_token_set and (any(ch.isdigit() for ch in t) or len(t) >= 6)
    ]
    if specific_hits:
        return 75.0 + (5.0 * len(specific_hits))

    ratio = difflib.SequenceMatcher(None, norm_img, core_phrase).ratio()
    if ratio >= 0.80:
        return ratio * 85.0
    return 0.0


def find_best_matches(img_stem, official_ids):
    scored = []
    for oid in official_ids:
        s = score_match(img_stem, oid)
        if s >= 70.0:
            scored.append((s, oid))
    scored.sort(key=lambda item: (-item[0], item[1]))
    if not scored:
        return []
    top_score = scored[0][0]
    return [oid for s, oid in scored if top_score - s < 5.0]


def save_as_thumbnail(src_path, dest_png_path):
    os.makedirs(os.path.dirname(dest_png_path), exist_ok=True)
    ext = os.path.splitext(src_path)[1].lower()
    if ext == ".png":
        shutil.copy2(src_path, dest_png_path)
    elif HAS_PIL:
        with Image.open(src_path) as img:
            img.convert("RGBA").save(dest_png_path, "PNG")
    else:
        fallback_path = os.path.splitext(dest_png_path)[0] + ext
        shutil.copy2(src_path, fallback_path)
        return fallback_path
    return dest_png_path


def align_thumbnails(official_ids):
    print("--- Step 2: Aligning Thumbnails ---")
    os.makedirs(RAW_IMAGES_DIR, exist_ok=True)
    os.makedirs(THUMBNAILS_DIR, exist_ok=True)

    images = sorted(
        f for f in os.listdir(RAW_IMAGES_DIR)
        if f.lower().endswith(IMAGE_EXTENSIONS)
    )
    if not images:
        print(f"No raw images found in: {RAW_IMAGES_DIR}\n")
        return

    if not HAS_PIL:
        print("[NOTE] Pillow not installed; non-PNG files will not be converted to .png.")

    aligned = 0
    for fname in images:
        stem, _ = os.path.splitext(fname)
        src_path = os.path.join(RAW_IMAGES_DIR, fname)
        matches = find_best_matches(stem, official_ids)
        chosen_id = None

        if len(matches) == 1:
            chosen_id = matches[0]
        elif len(matches) > 1:
            print(f"\nMultiple models match '{fname}':")
            for idx, m in enumerate(matches, start=1):
                print(f"  [{idx}] {m}")
            print("  [0] Skip")
            choice = input("Pick a number: ").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(matches):
                chosen_id = matches[int(choice) - 1]
        else:
            print(f"  [NO MATCH] {fname}")
            continue

        if chosen_id:
            dest_png = os.path.join(THUMBNAILS_DIR, f"{chosen_id}.png")
            saved = save_as_thumbnail(src_path, dest_png)
            print(f"  [OK] {fname} -> {os.path.basename(saved)}")
            aligned += 1

    print(f"Aligned {aligned} of {len(images)} image(s).\n")


# ------------------------------------------------------------------------------
# STEP 3: AIRCRAFT CLASSIFICATION & INDIVIDUAL PAGES
# ------------------------------------------------------------------------------
def classify_aircraft(oid, custom_facts):
    parts = oid.split("_")
    year = int(parts[0]) if parts[0].isdigit() and len(parts[0]) == 4 else 0
    name = " ".join(parts[1:]) if year else oid.replace("_", " ")
    display_name = f"{year} {name}" if year else name

    if 0 < year < 1914:
        era_label = "Pioneer Era"
    elif 1914 <= year <= 1918:
        era_label = "WWI Era"
    elif 1919 <= year <= 1935:
        era_label = "Golden Age"
    elif 1936 <= year <= 1945:
        era_label = "WWII Era"
    elif year > 1945:
        era_label = "Jet Age"
    else:
        era_label = "Aviation History"

    custom = custom_facts.get(oid, {})

    specs = {}
    for key, _label in FACT_FIELDS:
        val = str(custom.get(key, "")).strip()
        if not val and key == "date_of_first_flight" and year:
            val = str(year)
        specs[key] = val if val else "—"

    fact = str(custom.get("fact", "")).strip()
    if not fact:
        fact = f"Step right up to the {name} in Augmented Reality to explore its wings, cockpit, and design up close!"

    return {
        "id": oid,
        "year": str(year) if year else "Historic",
        "name": name,
        "display_name": display_name,
        "era_label": era_label,
        "specs": specs,
        "fact": fact,
    }


def generate_individual_pages(official_ids, custom_facts):
    print("--- Step 3: Generating Individual Aircraft Pages ---")
    os.makedirs(PAGES_DIR, exist_ok=True)

    ar_icon_svg = (
        "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' "
        "fill='none' stroke='white' stroke-width='2.2' stroke-linecap='round' "
        "stroke-linejoin='round'%3E%3Cpath d='M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 "
        "4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z'/%3E"
        "%3Cpolyline points='3.27 6.96 12 12.01 20.73 6.96'/%3E%3Cline x1='12' y1='22.08' "
        "x2='12' y2='12'/%3E%3C/svg%3E"
    )

    for oid in official_ids:
        plane = classify_aircraft(oid, custom_facts)
        stat_cards_html = "\n".join(
            f"""                <div class="stat">
                    <div class="stat-label">{label}</div>
                    <div class="stat-val">{plane['specs'][key]}</div>
                </div>"""
            for key, label in FACT_FIELDS
        )

        page_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{plane['display_name']} - AR Aircraft Museum</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600;700&family=Nunito:wght@600;700;800&display=swap" rel="stylesheet">
    <style>
        * {{ box-sizing: border-box; }}
        body {{
            font-family: 'Nunito', -apple-system, BlinkMacSystemFont, sans-serif;
            background: #f0f9ff;
            color: #0f172a;
            margin: 0;
            padding: 1.5rem 1rem 3rem 1rem;
            display: flex;
            justify-content: center;
        }}
        .card {{
            background: #ffffff;
            width: 100%;
            max-width: 640px;
            border-radius: 28px;
            overflow: hidden;
            border: 3px solid #bae6fd;
            box-shadow: 0 14px 30px rgba(14, 165, 233, 0.16);
        }}
        .header {{
            background: linear-gradient(135deg, #0ea5e9, #2563eb);
            color: #ffffff;
            padding: 1.5rem;
            text-align: center;
        }}
        .header h1 {{
            font-family: 'Fredoka', sans-serif;
            font-size: 1.75rem;
            margin: 0;
        }}
        .thumb {{
            width: 100%;
            aspect-ratio: 16 / 10;
            object-fit: cover;
            display: block;
            background: #e0f2fe;
        }}
        .body {{ padding: 1.5rem; }}
        .stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 0.75rem;
            margin-bottom: 1.25rem;
        }}
        .stat {{
            background: #f0f9ff;
            border: 2px solid #bae6fd;
            border-radius: 16px;
            padding: 0.7rem 0.9rem;
        }}
        .stat-label {{
            font-size: 0.74rem;
            font-weight: 800;
            text-transform: uppercase;
            color: #0284c7;
        }}
        .stat-val {{
            font-family: 'Fredoka', sans-serif;
            font-size: 1.05rem;
            margin-top: 0.15rem;
            color: #0f172a;
        }}
        .story {{
            background: #fffbeb;
            border: 2px solid #fde68a;
            border-radius: 18px;
            padding: 1rem 1.15rem;
            font-size: 1.05rem;
            line-height: 1.5;
            color: #451a03;
            margin-bottom: 1.25rem;
        }}
        .btn {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 0.6rem;
            width: 100%;
            min-height: 52px;
            border-radius: 14px;
            font-family: 'Fredoka', sans-serif;
            font-size: 1.1rem;
            font-weight: 600;
            text-decoration: none;
            margin-bottom: 0.75rem;
        }}
        .btn-ar {{
            background: #2563eb;
            color: #ffffff;
            box-shadow: 0 4px 0 #1d4ed8;
        }}
        .btn-back {{
            background: #f1f5f9;
            color: #334155;
            border: 2px solid #cbd5e1;
            margin-bottom: 0;
        }}
        .btn img {{ width: 22px; height: 22px; }}
    </style>
</head>
<body>
    <div class="card">
        <div class="header">
            <h1>{plane['display_name']}</h1>
        </div>
        <img class="thumb" src="../thumbnails/{plane['id']}.png" alt="{plane['display_name']}" onerror="this.style.display='none'">
        <div class="body">
            <div class="stats">
{stat_cards_html}
            </div>
            <div class="story">{plane['fact']}</div>
            <a rel="ar" href="../models/{plane['id']}.usdz" class="btn btn-ar">
                <img src="{ar_icon_svg}" alt="">
                <span>View in AR</span>
            </a>
            <a href="../index.html" class="btn btn-back">← Back to AR Aircraft Museum</a>
        </div>
    </div>
</body>
</html>
"""
        out_path = os.path.join(PAGES_DIR, f"{oid}.html")
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(page_html)

    print(f"Generated {len(official_ids)} page(s) in: {PAGES_DIR}\n")


# ------------------------------------------------------------------------------
# STEP 4: GENERATE MAIN INDEX.HTML
# ------------------------------------------------------------------------------
def generate_index(official_ids, custom_facts):
    print("--- Step 4: Building Main index.html ---")
    ids_json = json.dumps(official_ids, indent=12)
    facts_json = json.dumps(custom_facts, indent=12)
    fields_json = json.dumps(FACT_FIELDS, indent=12)

    index_html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>AR Aircraft Museum</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600;700&family=Nunito:wght@600;700;800&display=swap" rel="stylesheet">
    <style>
        :root {{
            --sky-top: #0ea5e9;
            --sky-bottom: #38bdf8;
            --bg-cloud: #f0f9ff;
            --card-bg: #ffffff;
            --text-dark: #0f172a;
            --text-muted: #475569;
            --ar-blue: #2563eb;
            --ar-blue-dark: #1d4ed8;
            --shadow-card: 0 10px 25px -5px rgba(14, 165, 233, 0.14), 0 4px 10px -2px rgba(15, 23, 42, 0.06);
        }}

        * {{ box-sizing: border-box; }}

        body {{
            font-family: 'Nunito', -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            background-color: var(--bg-cloud);
            background-image: radial-gradient(#bae6fd 1.5px, transparent 1.5px);
            background-size: 28px 28px;
            color: var(--text-dark);
            margin: 0;
            padding: 0 0 4rem 0;
            -webkit-tap-highlight-color: transparent;
        }}

        .hero {{
            background: linear-gradient(135deg, var(--sky-top) 0%, var(--sky-bottom) 100%);
            color: #ffffff;
            text-align: center;
            padding: 1.25rem 1rem;
            border-bottom-left-radius: 24px;
            border-bottom-right-radius: 24px;
            box-shadow: 0 6px 18px rgba(14, 165, 233, 0.22);
        }}

        h1 {{
            font-family: 'Fredoka', sans-serif;
            font-size: clamp(1.6rem, 3.2vw, 2.2rem);
            margin: 0;
            text-shadow: 0 2px 6px rgba(0, 0, 0, 0.12);
        }}

        .controls-wrapper {{
            max-width: 1120px;
            margin: 1.5rem auto 1.75rem auto;
            padding: 0 1rem;
        }}

        .search-box {{
            background: #ffffff;
            border-radius: 20px;
            padding: 0.5rem 1rem;
            display: flex;
            align-items: center;
            gap: 0.75rem;
            box-shadow: 0 8px 20px rgba(15, 23, 42, 0.08);
            border: 3px solid #bae6fd;
            max-width: 620px;
            margin: 0 auto 1rem auto;
        }}

        .search-box:focus-within {{ border-color: var(--ar-blue); }}

        #search-input {{
            width: 100%;
            border: none;
            outline: none;
            font-family: inherit;
            font-size: 1.1rem;
            font-weight: 700;
            color: var(--text-dark);
            padding: 0.5rem 0;
            background: transparent;
        }}

        .clear-btn {{
            background: #e2e8f0;
            border: none;
            border-radius: 50%;
            width: 32px;
            height: 32px;
            font-weight: 800;
            color: #475569;
            cursor: pointer;
            display: none;
            align-items: center;
            justify-content: center;
        }}

        .era-filters {{
            display: flex;
            flex-wrap: wrap;
            justify-content: center;
            gap: 0.5rem;
        }}

        .era-pill {{
            font-family: 'Fredoka', sans-serif;
            font-size: 0.95rem;
            font-weight: 600;
            padding: 0.55rem 1.05rem;
            border-radius: 999px;
            border: 2px solid #cbd5e1;
            background: #ffffff;
            color: var(--text-muted);
            cursor: pointer;
            transition: all 0.15s ease;
        }}

        .era-pill:hover {{
            transform: translateY(-1px);
            border-color: var(--sky-top);
        }}

        .era-pill.active {{
            background: var(--text-dark);
            color: #ffffff;
            border-color: var(--text-dark);
            box-shadow: 0 4px 10px rgba(15, 23, 42, 0.2);
        }}

        .grid {{
            display: grid;
            grid-template-columns: repeat(auto-fill, minmax(290px, 1fr));
            gap: 1.5rem;
            max-width: 1160px;
            margin: 0 auto;
            padding: 0 1.25rem;
        }}

        .card {{
            background: var(--card-bg);
            border-radius: 24px;
            overflow: hidden;
            box-shadow: var(--shadow-card);
            border: 3px solid #e0f2fe;
            display: flex;
            flex-direction: column;
            transition: transform 0.18s ease, box-shadow 0.18s ease;
        }}

        .card:hover {{
            transform: translateY(-4px);
            box-shadow: 0 16px 32px -6px rgba(14, 165, 233, 0.22);
            border-color: #7dd3fc;
        }}

        .thumb-wrap {{
            position: relative;
            width: 100%;
            aspect-ratio: 16 / 10;
            background: linear-gradient(180deg, #e0f2fe 0%, #f8fafc 100%);
            display: flex;
            align-items: center;
            justify-content: center;
            overflow: hidden;
            border-bottom: 2px solid #f1f5f9;
        }}

        .thumb-wrap img {{
            width: 100%;
            height: 100%;
            object-fit: cover;
            display: block;
        }}

        .thumb-fallback {{
            display: none;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            color: #0284c7;
            padding: 1rem;
            text-align: center;
        }}

        .thumb-fallback span {{
            font-size: 0.8rem;
            font-weight: 800;
            margin-top: 0.35rem;
            color: #64748b;
        }}

        .year-badge {{
            position: absolute;
            top: 12px;
            left: 12px;
            background: #0f172a;
            color: #ffffff;
            font-family: 'Fredoka', sans-serif;
            font-size: 0.95rem;
            padding: 0.25rem 0.75rem;
            border-radius: 999px;
            box-shadow: 0 2px 6px rgba(0, 0, 0, 0.2);
        }}

        .era-tag {{
            position: absolute;
            top: 12px;
            right: 12px;
            font-size: 0.78rem;
            font-weight: 800;
            padding: 0.28rem 0.7rem;
            border-radius: 999px;
            text-transform: uppercase;
            letter-spacing: 0.03em;
        }}

        .era-pioneer {{ background: #fef3c7; color: #92400e; }}
        .era-ww1     {{ background: #dcfce7; color: #166534; }}
        .era-golden  {{ background: #ffedd5; color: #9a3412; }}
        .era-ww2     {{ background: #dbeafe; color: #1e40af; }}
        .era-jet     {{ background: #f3e8ff; color: #6b21a8; }}

        .card-body {{
            padding: 1.15rem 1.25rem 1.35rem 1.25rem;
            display: flex;
            flex-direction: column;
            flex-grow: 1;
            justify-content: space-between;
            gap: 1rem;
        }}

        .card h2 {{
            font-family: 'Fredoka', sans-serif;
            font-size: 1.32rem;
            line-height: 1.25;
            margin: 0;
            color: var(--text-dark);
        }}

        .button-group {{
            display: flex;
            flex-direction: column;
            gap: 0.65rem;
        }}

        .btn {{
            display: flex;
            align-items: center;
            justify-content: center;
            gap: 0.55rem;
            width: 100%;
            min-height: 48px;
            padding: 0.7rem 1rem;
            border-radius: 14px;
            font-family: 'Fredoka', sans-serif;
            font-size: 1.05rem;
            font-weight: 600;
            text-decoration: none;
            border: none;
            cursor: pointer;
            transition: transform 0.1s ease, filter 0.15s ease;
        }}

        .btn:active {{ transform: scale(0.97); }}

        .btn-ar {{
            background: var(--ar-blue);
            color: #ffffff;
            box-shadow: 0 4px 0 var(--ar-blue-dark);
        }}

        .btn-ar:hover {{ filter: brightness(1.06); }}

        .btn-facts {{
            background: #fef3c7;
            color: #92400e;
            border: 2px solid #fcd34d;
            box-shadow: 0 3px 0 #f59e0b;
        }}

        .btn-facts:hover {{ background: #fde68a; }}

        .btn svg, .btn img {{
            width: 22px;
            height: 22px;
            flex-shrink: 0;
        }}

        .empty-state {{
            display: none;
            text-align: center;
            max-width: 460px;
            margin: 2rem auto;
            background: #ffffff;
            padding: 2rem;
            border-radius: 24px;
            border: 3px dashed #bae6fd;
        }}

        .modal-backdrop {{
            display: none;
            position: fixed;
            inset: 0;
            background: rgba(15, 23, 42, 0.65);
            backdrop-filter: blur(4px);
            z-index: 1000;
            align-items: center;
            justify-content: center;
            padding: 1rem;
        }}

        .modal-backdrop.open {{ display: flex; }}

        .modal-card {{
            background: #ffffff;
            width: 100%;
            max-width: 680px;
            max-height: 90vh;
            display: flex;
            flex-direction: column;
            border-radius: 28px;
            overflow: hidden;
            box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.35);
            border: 4px solid #38bdf8;
            animation: popIn 0.2s ease-out;
        }}

        @keyframes popIn {{
            from {{ transform: scale(0.92); opacity: 0; }}
            to {{ transform: scale(1); opacity: 1; }}
        }}

        .modal-header {{
            background: linear-gradient(135deg, #0ea5e9, #2563eb);
            color: #ffffff;
            padding: 1.15rem 1.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-shrink: 0;
        }}

        .modal-header h3 {{
            font-family: 'Fredoka', sans-serif;
            font-size: 1.45rem;
            margin: 0;
        }}

        .modal-close {{
            background: rgba(255, 255, 255, 0.25);
            border: none;
            color: #ffffff;
            width: 40px;
            height: 40px;
            border-radius: 50%;
            font-size: 1.35rem;
            font-weight: 800;
            cursor: pointer;
        }}

        .modal-body {{
            padding: 1.25rem 1.5rem 1.5rem 1.5rem;
            overflow-y: auto;
        }}

        .fact-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(175px, 1fr));
            gap: 0.65rem;
            margin-bottom: 1.15rem;
        }}

        .fact-stat {{
            background: #f0f9ff;
            border: 2px solid #bae6fd;
            border-radius: 14px;
            padding: 0.65rem 0.85rem;
        }}

        .fact-stat-label {{
            font-size: 0.72rem;
            font-weight: 800;
            text-transform: uppercase;
            color: #0284c7;
        }}

        .fact-stat-value {{
            font-family: 'Fredoka', sans-serif;
            font-size: 1.02rem;
            color: var(--text-dark);
            margin-top: 0.15rem;
        }}

        .fact-story {{
            background: #fffbeb;
            border: 2px solid #fde68a;
            border-radius: 18px;
            padding: 0.95rem 1.1rem;
            font-size: 1.02rem;
            line-height: 1.5;
            color: #451a03;
            margin-bottom: 1.15rem;
        }}

        .modal-actions {{
            display: flex;
            gap: 0.75rem;
        }}
    </style>
</head>
<body>

    <header class="hero">
        <h1>AR Aircraft Museum</h1>
    </header>

    <div class="controls-wrapper">
        <div class="search-box">
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#0284c7" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round">
                <circle cx="11" cy="11" r="8"></circle>
                <line x1="21" y1="21" x2="16.65" y2="16.65"></line>
            </svg>
            <input type="text" id="search-input" placeholder="Search plane name or year (like 1903 or Spitfire)..." oninput="filterModels()">
            <button class="clear-btn" id="clear-btn" onclick="clearSearch()" aria-label="Clear search">✕</button>
        </div>

        <div class="era-filters" id="era-filters">
            <button class="era-pill active" data-era="all" onclick="setEraFilter('all', this)">All Aircraft</button>
            <button class="era-pill" data-era="pioneer" onclick="setEraFilter('pioneer', this)">First Flight (1903)</button>
            <button class="era-pill" data-era="ww1" onclick="setEraFilter('ww1', this)">WWI Biplanes</button>
            <button class="era-pill" data-era="golden" onclick="setEraFilter('golden', this)">1930s Golden Age</button>
            <button class="era-pill" data-era="ww2" onclick="setEraFilter('ww2', this)">WWII Classics</button>
            <button class="era-pill" data-era="jet" onclick="setEraFilter('jet', this)">Modern Jets</button>
        </div>
    </div>

    <main class="grid" id="catalog-grid"></main>

    <div class="empty-state" id="empty-state">
        <h2>No planes found!</h2>
        <p>Try clearing your search or tapping <strong>All Aircraft</strong> above.</p>
    </div>

    <div class="modal-backdrop" id="facts-modal" onclick="closeFactsModal(event)">
        <div class="modal-card" onclick="event.stopPropagation()">
            <div class="modal-header">
                <h3 id="modal-title">Aircraft Name</h3>
                <button class="modal-close" onclick="closeFactsModal()" aria-label="Close">✕</button>
            </div>
            <div class="modal-body">
                <div class="fact-grid" id="modal-fact-grid"></div>

                <div class="fact-story" id="modal-fact">
                    Fun fact text goes here!
                </div>

                <div class="modal-actions">
                    <a id="modal-ar-link" rel="ar" href="#" class="btn btn-ar">
                        <img src="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z'/%3E%3Cpolyline points='3.27 6.96 12 12.01 20.73 6.96'/%3E%3Cline x1='12' y1='22.08' x2='12' y2='12'/%3E%3C/svg%3E" alt="">
                        <span>View in AR</span>
                    </a>
                    <a id="modal-page-link" href="#" class="btn btn-facts" style="max-width: 150px;">
                        <span>Full Page</span>
                    </a>
                </div>
            </div>
        </div>
    </div>

    <script>
        const API_URL = "{TEACHER_API_URL}";

        const AIRCRAFT_IDS = {ids_json};

        const FACT_FIELDS = {fields_json};

        const CUSTOM_FACTS = {facts_json};

        let activeEra = 'all';

        function classifyAircraft(id) {{
            const parts = id.split("_");
            const year = parts[0].match(/^\\d{{4}}$/) ? parseInt(parts[0], 10) : 0;
            const name = year ? parts.slice(1).join(" ") : id.replace(/_/g, " ");

            let eraKey = "ww2";
            let eraLabel = "WWII Era";
            let eraClass = "era-ww2";

            if (year > 0 && year < 1914) {{
                eraKey = "pioneer"; eraLabel = "Pioneer Era"; eraClass = "era-pioneer";
            }} else if (year >= 1914 && year <= 1918) {{
                eraKey = "ww1"; eraLabel = "WWI Era"; eraClass = "era-ww1";
            }} else if (year >= 1919 && year <= 1935) {{
                eraKey = "golden"; eraLabel = "Golden Age"; eraClass = "era-golden";
            }} else if (year >= 1936 && year <= 1945) {{
                eraKey = "ww2"; eraLabel = "WWII Era"; eraClass = "era-ww2";
            }} else if (year > 1945) {{
                eraKey = "jet"; eraLabel = "Jet Age"; eraClass = "era-jet";
            }}

            const custom = CUSTOM_FACTS[id] || {{}};
            const specs = {{}};
            FACT_FIELDS.forEach(([key]) => {{
                let val = (custom[key] || "").toString().trim();
                if (!val && key === "date_of_first_flight" && year) {{
                    val = String(year);
                }}
                specs[key] = val || "—";
            }});

            return {{
                id,
                year: year || "Historic",
                name,
                displayName: year ? `${{year}} ${{name}}` : name,
                eraKey,
                eraLabel,
                eraClass,
                specs,
                fact: (custom.fact || "").trim() || `Step right up to the ${{name}} in Augmented Reality to explore its wings, cockpit, and design up close!`
            }};
        }}

        function renderCatalog() {{
            const grid = document.getElementById("catalog-grid");
            const arIconSvg = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke='white' stroke-width='2.2' stroke-linecap='round' stroke-linejoin='round'%3E%3Cpath d='M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z'/%3E%3Cpolyline points='3.27 6.96 12 12.01 20.73 6.96'/%3E%3Cline x1='12' y1='22.08' x2='12' y2='12'/%3E%3C/svg%3E";

            grid.innerHTML = AIRCRAFT_IDS.map(id => {{
                const plane = classifyAircraft(id);
                return `
                <article class="card" data-id="${{plane.id}}" data-era="${{plane.eraKey}}" data-search="${{plane.displayName.toLowerCase()}}">
                    <div class="thumb-wrap">
                        <span class="year-badge">${{plane.year}}</span>
                        <span class="era-tag ${{plane.eraClass}}">${{plane.eraLabel}}</span>
                        <img src="thumbnails/${{plane.id}}.png"
                             alt="${{plane.displayName}}"
                             loading="lazy"
                             onerror="this.style.display='none'; this.nextElementSibling.style.display='flex';">
                        <div class="thumb-fallback">
                            <svg width="64" height="64" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
                                <path d="M17.8 19.2 16 11l3.5-3.5C21 6 21.5 4 21 3c-1-.5-3 0-4.5 1.5L13 8 4.8 6.2c-.5-.1-.9.1-1.1.5l-.3.5c-.2.5-.1 1 .3 1.3L9 12l-2 3H4l-1 1 3 2 2 3 1-1v-3l3-2 3.5 5.3c.3.4.8.5 1.3.3l.5-.2c.4-.3.6-.7.5-1.2z"/>
                            </svg>
                            <span>AR Aircraft Model</span>
                        </div>
                    </div>

                    <div class="card-body">
                        <h2>${{plane.name}}</h2>
                        <div class="button-group">
                            <a rel="ar" href="models/${{plane.id}}.usdz" class="btn btn-ar">
                                <img src="${{arIconSvg}}" alt="">
                                <span>View in AR</span>
                            </a>
                            <button type="button" class="btn btn-facts" onclick="openFactsModal('${{plane.id}}')">
                                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
                                    <circle cx="12" cy="12" r="10"></circle>
                                    <line x1="12" y1="16" x2="12" y2="12"></line>
                                    <line x1="12" y1="8" x2="12.01" y2="8"></line>
                                </svg>
                                <span>Facts about Aircraft</span>
                            </button>
                        </div>
                    </div>
                </article>`;
            }}).join("");
        }}

        function openFactsModal(id) {{
            const plane = classifyAircraft(id);
            document.getElementById("modal-title").textContent = plane.displayName;

            const factGrid = document.getElementById("modal-fact-grid");
            factGrid.innerHTML = FACT_FIELDS.map(([key, label]) => `
                <div class="fact-stat">
                    <div class="fact-stat-label">${{label}}</div>
                    <div class="fact-stat-value">${{plane.specs[key]}}</div>
                </div>
            `).join("");

            document.getElementById("modal-fact").textContent = plane.fact;
            document.getElementById("modal-ar-link").href = `models/${{plane.id}}.usdz`;
            document.getElementById("modal-page-link").href = `pages/${{plane.id}}.html`;
            document.getElementById("facts-modal").classList.add("open");
        }}

        function closeFactsModal() {{
            document.getElementById("facts-modal").classList.remove("open");
        }}

        function setEraFilter(era, btn) {{
            activeEra = era;
            document.querySelectorAll(".era-pill").forEach(p => p.classList.remove("active"));
            btn.classList.add("active");
            filterModels();
        }}

        function clearSearch() {{
            document.getElementById("search-input").value = "";
            filterModels();
        }}

        function filterModels() {{
            const input = document.getElementById("search-input");
            const query = input.value.toLowerCase().trim();
            document.getElementById("clear-btn").style.display = query ? "flex" : "none";

            const cards = document.querySelectorAll(".card");
            let visibleCount = 0;

            cards.forEach(card => {{
                if (card.getAttribute("data-disabled") === "true") {{
                    card.style.display = "none";
                    return;
                }}

                const title = card.getAttribute("data-search");
                const era = card.getAttribute("data-era");
                const matchesText = title.includes(query);
                const matchesEra = activeEra === "all" || era === activeEra;

                if (matchesText && matchesEra) {{
                    card.style.display = "flex";
                    visibleCount++;
                }} else {{
                    card.style.display = "none";
                }}
            }});

            document.getElementById("empty-state").style.display = visibleCount === 0 ? "block" : "none";
        }}

        async function syncTeacherVisibility() {{
            if (!API_URL || API_URL.includes("YOUR_SCRIPT_ID_HERE")) return;

            try {{
                const response = await fetch(API_URL);
                const config = await response.json();

                document.querySelectorAll(".card").forEach(card => {{
                    const modelId = card.getAttribute("data-id");
                    if (config.hasOwnProperty(modelId) && config[modelId] === false) {{
                        card.style.display = "none";
                        card.setAttribute("data-disabled", "true");
                    }} else {{
                        card.removeAttribute("data-disabled");
                    }}
                }});
                filterModels();
            }} catch (err) {{
                console.warn("Using default layout (could not reach control API):", err);
            }}
        }}

        renderCatalog();
        syncTeacherVisibility();
    </script>
</body>
</html>
"""

    with open(INDEX_FILE, "w", encoding="utf-8") as f:
        f.write(index_html)

    print(f"Updated '{INDEX_FILE}' with {len(official_ids)} aircraft.\n")


# ------------------------------------------------------------------------------
# MAIN ONE-CLICK PIPELINE
# ------------------------------------------------------------------------------
def main():
    if not os.path.exists(SOURCE_MODELS_DIR):
        print(f"[ERROR] Source models folder not found:\n  {SOURCE_MODELS_DIR}")
        return

    official_ids = sorted(
        os.path.splitext(f)[0]
        for f in os.listdir(SOURCE_MODELS_DIR)
        if f.lower().endswith(".usdz")
    )

    if not official_ids:
        print(f"[WARNING] No .usdz models found in:\n  {SOURCE_MODELS_DIR}")
        return

    # Load optional custom facts from facts.json (merges with DEFAULT_CUSTOM_FACTS)
    custom_facts = dict(DEFAULT_CUSTOM_FACTS)
    if os.path.exists(FACTS_FILE):
        with open(FACTS_FILE, "r", encoding="utf-8") as f:
            custom_facts.update(json.load(f))

    print(f"Found {len(official_ids)} .usdz model(s). Building museum...\n")

    sync_usdz_models(official_ids)
    align_thumbnails(official_ids)
    generate_individual_pages(official_ids, custom_facts)
    generate_index(official_ids, custom_facts)

    print("==================================================")
    print("ALL DONE! Your local GitHub repo is ready to push:")
    print(f"  - {DEST_MODELS_DIR}")
    print(f"  - {THUMBNAILS_DIR}")
    print(f"  - {PAGES_DIR}")
    print(f"  - {INDEX_FILE}")
    print("==================================================")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
    input("\nPress Enter to close this window...")
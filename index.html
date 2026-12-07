import json
import os

# ==============================================================================
# CONFIGURATION
# ==============================================================================
PAGES_DIR = "./pages"
FACTS_FILE = "./facts.json"   # Optional JSON file: {"1903_Wright_Flyer": {"role": "...", "fact": "..."}}
TEMPLATE_FILE = "index_template.html"
OUTPUT_FILE = "index.html"
TEACHER_API_URL = "https://script.google.com/macros/s/AKfycbxFBtu9WUcgEeOaGEJQjmDhIrcM-rMwNDvA_oTztDLUCXGNTDmQ_NnAQ4gTMCw4T4n3/exec"
# ==============================================================================

# 1. Scan ./pages for all generated aircraft HTML files
page_files = sorted([f for f in os.listdir(PAGES_DIR) if f.endswith(".html")])
aircraft_ids = [os.path.splitext(f)[0] for f in page_files]

# 2. Load optional custom facts from facts.json if present
custom_facts = {}
if os.path.exists(FACTS_FILE):
    with open(FACTS_FILE, "r", encoding="utf-8") as f:
        custom_facts = json.load(f)

# 3. Read the base HTML above and inject updated arrays + API URL
with open("index.html", "r", encoding="utf-8") as f:
    html = f.read()

start_ids = html.index("const AIRCRAFT_IDS = [")
end_ids = html.index("];", start_ids) + 2
html = (
    html[:start_ids]
    + f"const AIRCRAFT_IDS = {json.dumps(aircraft_ids, indent=12)};"
    + html[end_ids:]
)

if custom_facts:
    start_facts = html.index("const CUSTOM_FACTS = {")
    end_facts = html.index("};", start_facts) + 2
    html = (
        html[:start_facts]
        + f"const CUSTOM_FACTS = {json.dumps(custom_facts, indent=12)};"
        + html[end_facts:]
    )

with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
    f.write(html)

print(f"Updated '{OUTPUT_FILE}' with {len(aircraft_ids)} aircraft.")
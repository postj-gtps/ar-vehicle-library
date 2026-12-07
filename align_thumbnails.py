import os
import re
import shutil

# Optional: converts .jpg/.jpeg/.webp to .png automatically if Pillow is installed
try:
    from PIL import Image
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

# ==============================================================================
# CONFIGURATION
# ==============================================================================
MODELS_DIR = r"G:\My Drive\3d objects\__Models\Vehicles\Real\__Full Size\STLs to process\USDZ_Exports"
RAW_IMAGES_DIR = r"G:\My Drive\3d objects\__Models\Vehicles\Real\__Full Size\STLs to process\raw_pictures"
THUMBNAILS_DIR = r"G:\My Drive\3d objects\__Models\Vehicles\Real\__Full Size\STLs to process\thumbnails"

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".bmp")
# ==============================================================================


def normalize(text):
    """Lowercases and replaces underscores/spaces with hyphens for clean matching."""
    return re.sub(r"[\s_]+", "-", text.lower()).strip("-")


def strip_non_alnum(text):
    """Strips hyphens/spaces so 'B17' also matches 'B-17'."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


def find_matches(img_stem, official_ids):
    norm_query = normalize(img_stem)
    compact_query = strip_non_alnum(img_stem)

    # 1. Exact full-name match
    for oid in official_ids:
        if normalize(oid) == norm_query:
            return [oid]

    # 2. Token / designation match (e.g., "B-17" matches "1935_Boeing_B-17_Flying_Fortress")
    token_matches = []
    for oid in official_ids:
        tokens = [t for t in normalize(oid).split("-") if t]
        # Rejoin hyphenated codes like ["b", "17"] -> "b-17"
        raw_parts = [p.lower() for p in oid.split("_") if p]
        if norm_query in raw_parts or norm_query in tokens:
            token_matches.append(oid)

    if token_matches:
        return token_matches

    # 3. Substring or compact alphanumeric match (e.g., "b17" or "flying fortress")
    sub_matches = []
    for oid in official_ids:
        if (
            len(norm_query) >= 2
            and (norm_query in normalize(oid) or compact_query in strip_non_alnum(oid))
        ):
            sub_matches.append(oid)

    return sub_matches


def save_as_thumbnail(src_path, dest_png_path):
    os.makedirs(os.path.dirname(dest_png_path), exist_ok=True)
    ext = os.path.splitext(src_path)[1].lower()

    if ext == ".png":
        shutil.copy2(src_path, dest_png_path)
    elif HAS_PIL:
        with Image.open(src_path) as img:
            img.convert("RGBA").save(dest_png_path, "PNG")
    else:
        # Fallback if Pillow isn't installed: keeps original extension
        fallback_path = os.path.splitext(dest_png_path)[0] + ext
        shutil.copy2(src_path, fallback_path)
        return fallback_path

    return dest_png_path


def main():
    if not os.path.exists(MODELS_DIR):
        print(f"[ERROR] Models folder not found: {MODELS_DIR}")
        return

    os.makedirs(RAW_IMAGES_DIR, exist_ok=True)
    os.makedirs(THUMBNAILS_DIR, exist_ok=True)

    official_ids = sorted(
        os.path.splitext(f)[0]
        for f in os.listdir(MODELS_DIR)
        if f.lower().endswith(".usdz")
    )

    if not official_ids:
        print(f"[WARNING] No .usdz models found in {MODELS_DIR}")
        return

    images = sorted(
        f for f in os.listdir(RAW_IMAGES_DIR)
        if f.lower().endswith(IMAGE_EXTENSIONS)
    )

    if not images:
        print(f"Drop your pictures into:\n  {RAW_IMAGES_DIR}\nand run this script again.")
        return

    if not HAS_PIL:
        print("[NOTE] Pillow is not installed (pip install pillow). .jpg files will keep .jpg extension instead of converting to .png.\n")

    aligned_count = 0

    for fname in images:
        stem, _ = os.path.splitext(fname)
        src_path = os.path.join(RAW_IMAGES_DIR, fname)
        matches = find_matches(stem, official_ids)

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
            print(f"[NO MATCH] Could not match '{fname}' to any .usdz model.")
            continue

        if chosen_id:
            dest_png = os.path.join(THUMBNAILS_DIR, f"{chosen_id}.png")
            saved_path = save_as_thumbnail(src_path, dest_png)
            print(f"[OK] {fname}  -->  {os.path.basename(saved_path)}")
            aligned_count += 1

    print(f"\nDone! Aligned {aligned_count} of {len(images)} picture(s) into:\n  {THUMBNAILS_DIR}")


if __name__ == "__main__":
    main()
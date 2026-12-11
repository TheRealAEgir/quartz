
from pathlib import Path
import re
import sys
import unicodedata


# ============================================================
# CONFIGURATION
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

SOURCE = BASE_DIR / "../Dictionnaire.md"
OUTPUT = BASE_DIR / "../Pandoc" / "Abréviations_PDF.md"

# Categories to include in the generated document.
# Add or remove categories as needed.
PDF_CATEGORIES = [
    "acronym",
    "protein",
    "glossary"
]

# Category headings displayed in the generated document.
CATEGORY_TITLES = {
    "acronym": "Acronymes",
    "protein": "Protéines",
    "glossary": "Glossaire",
    "other": "Other abbreviations",
}


# ============================================================
# REGULAR EXPRESSIONS
# ============================================================

HEADING_RE = re.compile(r"^#\s+(.+?)\s*$")

CATEGORY_RE = re.compile(
    r"^\s*<!--\s*category:\s*(.*?)\s*-->\s*$",
    re.IGNORECASE
)

BULLET_RE = re.compile(r"^\s*[-*+]\s+(.*)$")


# ============================================================
# SORTING AND FORMATTING
# ============================================================

def sort_key(text):
    """Sort alphabetically, ignoring accents and case."""
    normalized = unicodedata.normalize("NFKD", text)
    normalized = "".join(
        char for char in normalized
        if not unicodedata.combining(char)
    )
    return normalized.casefold()


def clean_text(text):
    """Normalize whitespace and remove Markdown line breaks."""
    return re.sub(r"\s+", " ", text).strip()


def escape_table_cell(text):
    """Escape characters that could break a Markdown table."""
    return clean_text(text).replace("|", r"\|")


# ============================================================
# PARSE THE SOURCE FILE
# ============================================================

if not SOURCE.exists():
    sys.exit(f"ERROR: Source file not found: {SOURCE}")

lines = SOURCE.read_text(encoding="utf-8").splitlines()

entries = []

current_category = None
current_term = None
current_line = None
current_bullets = []


def save_entry():
    """Save the current abbreviation entry."""

    global current_term, current_bullets

    if current_term is None:
        return

    if current_category is None:
        raise ValueError(
            f"Missing category for '{current_term}' "
            f"(line {current_line})."
        )

    if not current_bullets:
        raise ValueError(
            f"Missing signification for '{current_term}' "
            f"(line {current_line})."
        )

    entries.append({
        "term": current_term,
        "meaning": clean_text(current_bullets[0]),
        "category": current_category,
        "line": current_line,
    })


for line_number, line in enumerate(lines, start=1):

    # --------------------------------------------------------
    # Category marker
    # --------------------------------------------------------

    category_match = CATEGORY_RE.match(line)

    if category_match:
        save_entry()

        current_category = category_match.group(1).strip().lower()

        if not current_category:
            raise ValueError(
                f"Empty category marker at line {line_number}."
            )

        current_term = None
        current_bullets = []

        continue

    # --------------------------------------------------------
    # Abbreviation heading
    # --------------------------------------------------------

    heading_match = HEADING_RE.match(line)

    if heading_match:
        save_entry()

        current_term = heading_match.group(1).strip()
        current_line = line_number
        current_bullets = []

        continue

    # --------------------------------------------------------
    # Bullet point
    # --------------------------------------------------------

    bullet_match = BULLET_RE.match(line)

    if bullet_match:
        if current_term is None:
            continue

        current_bullets.append(bullet_match.group(1).strip())
        continue

    # --------------------------------------------------------
    # Wrapped continuation of a bullet
    # --------------------------------------------------------

    if current_term is not None and current_bullets:
        continuation = line.strip()

        if continuation:
            current_bullets[-1] += " " + continuation


# Save the final entry
save_entry()


# ============================================================
# DUPLICATE DETECTION
# ============================================================

seen = {}
duplicates = []

for entry in entries:

    key = entry["term"].casefold()

    if key in seen:
        duplicates.append(
            (entry["term"], seen[key], entry["line"])
        )
    else:
        seen[key] = entry["line"]


if duplicates:
    print("\nDuplicate abbreviations found:")

    for term, first_line, duplicate_line in duplicates:
        print(
            f"  {term}: line {first_line} "
            f"and line {duplicate_line}"
        )

    sys.exit("\nPlease resolve duplicates before generating the document.")


# ============================================================
# VALIDATE CATEGORIES
# ============================================================

available_categories = {
    entry["category"] for entry in entries
}

unknown_categories = set(PDF_CATEGORIES) - available_categories

if unknown_categories:
    print(
        "\nWARNING: These selected categories contain no entries:",
        ", ".join(sorted(unknown_categories))
    )


# ============================================================
# FILTER AND SORT ENTRIES
# ============================================================

pdf_entries = [
    entry for entry in entries
    if entry["category"] in PDF_CATEGORIES
]

if not pdf_entries:
    sys.exit("ERROR: No entries selected for the generated document.")


# Preserve the order specified in PDF_CATEGORIES
grouped_entries = {}

for category in PDF_CATEGORIES:
    category_entries = [
        entry for entry in pdf_entries
        if entry["category"] == category
    ]

    category_entries.sort(
        key=lambda entry: sort_key(entry["term"])
    )

    if category_entries:
        grouped_entries[category] = category_entries


# ============================================================
# GENERATE TWO-COLUMN MARKDOWN
# ============================================================

output_lines = [
    "# Abréviations",
    "",
    "<u>Note :</u> La liste suivante a été séparée en deux, et les protéines ont été séparées. Un glossaire des termes les plus importants pour la compréhension a aussi été écrit à la suite.",
]

for category, category_entries in grouped_entries.items():

    title = CATEGORY_TITLES.get(
        category,
        category.replace("_", " ").title()
    )

    output_lines.extend([
        f"## {title}",
        "",
        "|  |  |",
        "|:---|:---|",
    ])

    # Pair entries side by side
    for i in range(0, len(category_entries), 2):

        left = category_entries[i]

        left_text = (
            f"**{escape_table_cell(left['term'])}** — "
            f"{escape_table_cell(left['meaning'])}"
        )

        if i + 1 < len(category_entries):

            right = category_entries[i + 1]

            right_text = (
                f"**{escape_table_cell(right['term'])}** — "
                f"{escape_table_cell(right['meaning'])}"
            )

        else:
            right_text = ""

        output_lines.append(
            f"| {left_text} | {right_text} |"
        )

    output_lines.append("")


# ============================================================
# WRITE OUTPUT
# ============================================================

OUTPUT.parent.mkdir(parents=True, exist_ok=True)

OUTPUT.write_text(
    "\n".join(output_lines),
    encoding="utf-8"
)

print(f"\nSuccessfully generated: {OUTPUT}")
print(f"Total entries in source: {len(entries)}")
print(f"Entries included in document: {len(pdf_entries)}")

for category, category_entries in grouped_entries.items():
    print(f"  {category}: {len(category_entries)}")

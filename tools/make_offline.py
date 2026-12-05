"""Make the website work without internet: replace the CDN links in the templates.

File:   tools/make_offline.py

Run from the project root (the folder that contains app.py):

    python tools/make_offline.py

What it does
    Bootstrap and Flatpickr are normally loaded from the internet (cdn.jsdelivr.net).
    Copies of both libraries are stored in backend/static/vendor. This script changes
    ONLY those web addresses inside backend/templates/*.html so the pages use the
    local copies. Nothing else in any file is touched, so other developers' work is
    kept exactly as it is. Running it twice is harmless.
"""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "backend" / "templates"
VENDOR = ROOT / "backend" / "static" / "vendor"


def local(path):
    return "{{ url_for('static', filename='vendor/%s') }}" % path


# (pattern of the internet address, local replacement). The Flatpickr script address is
# matched only when it ends right after "flatpickr" (the CSS address is longer).
RULES = [
    (r"https://cdn\.jsdelivr\.net/npm/bootstrap@[\d.]+/dist/css/bootstrap\.min\.css",
     local("bootstrap/bootstrap.min.css")),
    (r"https://cdn\.jsdelivr\.net/npm/bootstrap@[\d.]+/dist/js/bootstrap\.bundle\.min\.js",
     local("bootstrap/bootstrap.bundle.min.js")),
    (r"https://cdn\.jsdelivr\.net/npm/flatpickr(?:@[\d.]+)?/dist/flatpickr\.min\.css",
     local("flatpickr/flatpickr.min.css")),
    (r"https://cdn\.jsdelivr\.net/npm/flatpickr(?:@[\d.]+)?(?:/dist/flatpickr\.min\.js)?(?=[\"'])",
     local("flatpickr/flatpickr.min.js")),
]
STILL_EXTERNAL = re.compile(r"""(?:src|href)\s*=\s*["']\s*(?:https?:)?//[^"']+""", re.I)
NEEDED = ["bootstrap/bootstrap.min.css", "bootstrap/bootstrap.bundle.min.js",
          "flatpickr/flatpickr.min.css", "flatpickr/flatpickr.min.js"]


def main():
    missing = [n for n in NEEDED if not (VENDOR / n).is_file()]
    if missing:
        print("The library files are missing in backend/static/vendor:", ", ".join(missing))
        print("Copy the 'vendor' folder from the offline update first, then run this again.")
        return 1

    changed, problems = [], []
    for page in sorted(TEMPLATES.glob("*.html")):
        with open(page, encoding="utf-8", newline="") as f:      # newline="" keeps Windows line endings
            text = f.read()
        new = text
        for pattern, replacement in RULES:
            new = re.sub(pattern, replacement, new)
        if new != text:
            with open(page, "w", encoding="utf-8", newline="") as f:
                f.write(new)
            changed.append(page.name)
        for match in STILL_EXTERNAL.findall(new):
            problems.append(f"{page.name}: {match.strip()}")

    print("Changed files:", ", ".join(changed) if changed else "none (already offline)")
    if problems:
        print("\nStill loading something from the internet (tell Francis):")
        for p in problems:
            print("  ", p)
        return 2
    print("OK: no page loads anything from the internet any more.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Read selectivity labels from conference-specific public programs."""
import html
import re
import subprocess
from urllib.parse import urlsplit

AAAI_AWARDS = "https://aaai.org/about-aaai/aaai-awards/aaai-conference-paper-awards-and-recognition/"


def acl(year, get, key):
    url = f"https://aclanthology.org/{year}.acl-long/"
    page = get(url).decode()
    rows = []
    # Each paper's badge group sits directly before its title.
    for block in re.split(r'(?=<a class="badge text-bg-secondary[^>]+\.bib\b)', page):
        match = re.search(r'<strong><a class=align-middle href=(/\d{4}\.acl-long\.\d+/)>(.*?)</a>',
                          block, re.S)
        if not match:
            continue
        category = re.search(r'aria-label="(Outstanding Paper|Best(?: [A-Za-z]+)* Paper)"',
                             block[:match.start()])
        if category:
            level = "Outstanding Paper" if category[1] == "Outstanding Paper" else "Best Paper"
            title = re.sub("<[^>]+>", "", match[2])
            rows.append((key(title), level, "https://aclanthology.org" + match[1]))
    return rows


def aaai_awards(year, get, key):
    rows = []
    page = get(AAAI_AWARDS).decode()
    sections = re.split(r"<h[34][^>]*>(.*?)</h[34]>", page, flags=re.S)
    for heading, body in zip(sections[1::2], sections[2::2]):
        if f"AAAI-{str(year)[2:]}" not in heading or not re.search(
                r"(?:Outstanding|Best) Paper Award", heading, re.I):
            continue
        if re.search("candidate|mention|runner|student abstract|demo", heading, re.I):
            continue
        for part in re.findall(r"<strong>(.*?)</strong>", body, re.S):
            title = re.sub("<[^>]+>", "", re.split("<br", part)[0])
            rows.append((key(title), "Outstanding Paper" if "Outstanding" in heading else "Best Paper",
                         AAAI_AWARDS))
    return rows


def aaai_orals(year, get, key, candidates):
    yy = str(year)[2:]
    page = get(f"https://aaai.org/conference/aaai/aaai-{yy}/main-technical-track/").decode()
    pattern = r'<a\b[^>]*href="([^"]+)"[^>]*>\s*Main Track Oral (?:Talks|Presentations)\s*</a>'
    match = re.search(pattern, page, re.I)
    if not match:
        return []
    url = html.unescape(match[1])
    host = urlsplit(url).hostname
    # Older site paths can redirect to a different year's landing page.
    if host != "aaai.org" or not re.search(rf"(?:{year}|aaai-{yy})", url, re.I):
        return []
    document = get(url)
    if not document.startswith(b"%PDF"):
        return []
    raw = subprocess.run(["pdftotext", "-raw", "-", "-"], input=document, check=True,
                         capture_output=True, timeout=120).stdout.decode()
    rows = []
    # Match complete consecutive lines of the oral schedule, including wrapped titles.
    for page_no, page in enumerate(raw.split("\f"), 1):
        lines = [key(line) for line in page.splitlines() if line.strip()]
        for i, line in enumerate(lines):
            title = line
            for offset in range(6):
                if offset:
                    title += lines[i + offset]
                if title in candidates:
                    rows.append((title, "Oral", f"{url}#page={page_no}"))
                if i + offset + 1 >= len(lines) or len(title) > 400:
                    break
    return rows

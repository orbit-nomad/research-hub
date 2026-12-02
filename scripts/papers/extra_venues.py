"""Main-track paper awards with edition-specific publisher evidence."""
import html
import re


YEARS = {"ACM MM": (2025, 2026)}
CCF_URL = "https://www.ccf.org.cn/Academic_Evaluation/CGAndMT/#16456"
CCFDDL_MM = "https://raw.githubusercontent.com/ccfddl/ccf-deadlines/main/conference/CG/mm.yml"
MM_AWARDS = {
    2025: "https://2025.acmmm.org/awards/",
    2026: "https://2026.acmmm.org/site/awards.html",
}


def rows(venue, year, get, key):
    if year not in YEARS.get(venue, ()):
        return []
    # CCFDDL stores this venue in one series record. Check the series, rank,
    # and edition, so a change in its classification cannot silently pass.
    record = get(CCFDDL_MM).decode()
    if not (re.search(r"(?m)^- title: ACM MM\s*$", record)
            and re.search(r"(?m)^  rank:\s*\n    ccf: A\s*$", record)
            and re.search(rf"(?m)^    - year: {year}\s*$", record)):
        raise ValueError("CCFDDL 未确认该届 ACM MM 的 CCF A 资格")
    url = MM_AWARDS[year]
    page = get(url).decode()
    if year == 2025:
        # The publisher distinguishes student, demo, artwork and software
        # awards. Preserve their distinction by accepting just Best Paper.
        match = re.search(r'<h3>Best Paper</h3>\s*<p>([^<>]+)<br\s*/?>\s*Authors:', page)
        if not match:
            raise ValueError("ACM MM 2025 官网未提供可验证的最佳论文标题")
        return [(key(html.unescape(match[1]).strip('“” ')), "Best Paper", url)]

    main = re.search(r'<section>\s*<h2>Main Track</h2>(.*?)</section>', page, re.S)
    if not main:
        raise ValueError("ACM MM 2026 主赛道获奖名单不可用")
    results = []
    for level in ("Best Paper", "Outstanding Paper"):
        table = re.search(rf'<h3>{level} Awards \((\d+)\)</h3>\s*<table>(.*?)</table>',
                          main[1], re.S)
        if not table:
            raise ValueError(f"ACM MM 2026 官网缺少 {level} 表")
        # Topic separators have one colspan cell; each paper has title and authors.
        body = re.sub(r'</?(?:sup|sub|i|em|strong)>', '', table[2])
        entries = re.findall(r'<tr>\s*<td>([^<>]+)</td>\s*<td>[^<>]+</td>\s*</tr>', body)
        if len(entries) != int(table[1]) or not entries:
            raise ValueError(f"ACM MM 2026 {level} 表行数与官网公布数不一致")
        results.extend((key(title), level, url) for title in entries)
    return results

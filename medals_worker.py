"""
Medal table worker - fetches and parses the Olympic medal table from Wikipedia.
"""
import logging
import re

import requests
from bs4 import BeautifulSoup

from utils import sb_cache

debug = logging.getLogger("scoreboard")

CACHE_KEY = "olympic_medals_2026"
WIKI_URL = "https://en.wikipedia.org/wiki/2026_Winter_Olympics_medal_table"

# IOC country codes for Winter Olympics nations
IOC_CODES = {
    "Albania": "ALB",
    "Algeria": "ALG",
    "Andorra": "AND",
    "Argentina": "ARG",
    "Armenia": "ARM",
    "Australia": "AUS",
    "Austria": "AUT",
    "Azerbaijan": "AZE",
    "Belarus": "BLR",
    "Belgium": "BEL",
    "Bolivia": "BOL",
    "Bosnia and Herzegovina": "BIH",
    "Brazil": "BRA",
    "Bulgaria": "BUL",
    "Cambodia": "CAM",
    "Canada": "CAN",
    "Chile": "CHI",
    "China": "CHN",
    "Chinese Taipei": "TPE",
    "Colombia": "COL",
    "Croatia": "CRO",
    "Cyprus": "CYP",
    "Czech Republic": "CZE",
    "Czechia": "CZE",
    "Denmark": "DEN",
    "East Timor": "TLS",
    "Ecuador": "ECU",
    "Egypt": "EGY",
    "Eritrea": "ERI",
    "Estonia": "EST",
    "Ethiopia": "ETH",
    "Finland": "FIN",
    "France": "FRA",
    "Georgia": "GEO",
    "Germany": "GER",
    "Great Britain": "GBR",
    "Greece": "GRE",
    "Haiti": "HAI",
    "Hong Kong": "HKG",
    "Hungary": "HUN",
    "Iceland": "ISL",
    "India": "IND",
    "Iran": "IRI",
    "Ireland": "IRL",
    "Israel": "ISR",
    "Italy": "ITA",
    "Jamaica": "JAM",
    "Japan": "JPN",
    "Kazakhstan": "KAZ",
    "Kenya": "KEN",
    "Kosovo": "KOS",
    "Kyrgyzstan": "KGZ",
    "Latvia": "LAT",
    "Lebanon": "LBN",
    "Liechtenstein": "LIE",
    "Lithuania": "LTU",
    "Luxembourg": "LUX",
    "Madagascar": "MAD",
    "Malaysia": "MAS",
    "Mexico": "MEX",
    "Moldova": "MDA",
    "Monaco": "MON",
    "Mongolia": "MGL",
    "Montenegro": "MNE",
    "Morocco": "MAR",
    "Nepal": "NEP",
    "Netherlands": "NED",
    "New Zealand": "NZL",
    "Nigeria": "NGR",
    "North Korea": "PRK",
    "North Macedonia": "MKD",
    "Norway": "NOR",
    "Pakistan": "PAK",
    "Peru": "PER",
    "Philippines": "PHI",
    "Poland": "POL",
    "Portugal": "POR",
    "Puerto Rico": "PUR",
    "Romania": "ROU",
    "Russia": "RUS",
    "San Marino": "SMR",
    "Saudi Arabia": "KSA",
    "Serbia": "SRB",
    "Slovakia": "SVK",
    "Slovenia": "SLO",
    "South Africa": "RSA",
    "South Korea": "KOR",
    "Spain": "ESP",
    "Sweden": "SWE",
    "Switzerland": "SUI",
    "Thailand": "THA",
    "Trinidad and Tobago": "TTO",
    "Turkey": "TUR",
    "Ukraine": "UKR",
    "United States": "USA",
    "Uzbekistan": "UZB",
    "Venezuela": "VEN",
}


def _country_to_ioc(name):
    """Convert a country name to its IOC 3-letter code."""
    if name in IOC_CODES:
        return IOC_CODES[name]
    # Fallback: first 3 chars uppercased
    debug.warning(f"No IOC code mapping for '{name}', using fallback")
    return name[:3].upper()


def fetch():
    """Fetch and parse the medal table from Wikipedia. Stores result in cache."""
    try:
        response = requests.get(
            WIKI_URL,
            headers={"User-Agent": "NHLLEDScoreboard/1.0"},
            timeout=15,
        )
        response.raise_for_status()
    except requests.RequestException as e:
        debug.warning(f"Olympic medals: failed to fetch Wikipedia page: {e}")
        return None

    try:
        soup = BeautifulSoup(response.text, "html.parser")
        table = soup.find("table", class_="wikitable")
        if not table:
            debug.warning("Olympic medals: no wikitable found on page")
            return None

        medals = []
        rows = table.find_all("tr")

        # Skip header row (first row)
        current_rank = 0
        for row in rows[1:]:
            # Extract country name from <a> tag inside <th>
            th = row.find("th")
            if not th:
                continue
            link = th.find("a")
            if not link:
                continue

            country_name = link.get_text(strip=True)

            # Extract numeric values from <td> elements
            tds = row.find_all("td")
            nums = []
            for td in tds:
                text = td.get_text(strip=True)
                if text.isdigit():
                    nums.append(int(text))

            # Handle tied ranks: rows with rank have 5 nums (rank, g, s, b, total),
            # tied rows have 4 nums (g, s, b, total)
            if len(nums) == 5:
                current_rank = nums[0]
                gold, silver, bronze, total = nums[1], nums[2], nums[3], nums[4]
            elif len(nums) == 4:
                gold, silver, bronze, total = nums[0], nums[1], nums[2], nums[3]
            else:
                debug.warning(f"Olympic medals: unexpected row format for {country_name}: {nums}")
                continue

            medals.append({
                "rank": current_rank,
                "code": _country_to_ioc(country_name),
                "name": country_name,
                "gold": gold,
                "silver": silver,
                "bronze": bronze,
                "total": total,
            })

        if not medals:
            debug.warning("Olympic medals: parsed 0 countries from table")
            return None

        debug.info(f"Olympic medals: fetched {len(medals)} countries")
        sb_cache.set(CACHE_KEY, medals, expire=2100)  # 35 min TTL
        return medals

    except Exception as e:
        debug.warning(f"Olympic medals: error parsing medal table: {e}")
        return None


def get_cached():
    """Retrieve cached medal data."""
    return sb_cache.get(CACHE_KEY)

import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import re
import argparse

BASE_URL = "https://www.amazon.de"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/133.0.0.0 Safari/537.36",
    "Accept-Language": "en-US,en;q=0.9"
}

def search_amazon(query, pages=1):
    """Return list of product URLs for a given search query."""
    links = []
    for page in range(1, pages + 1):
        url = f"{BASE_URL}/s?k={requests.utils.quote(query)}&page={page}"
        print(f"[INFO] Searching page {page}: {url}")
        r = requests.get(url, headers=HEADERS)
        soup = BeautifulSoup(r.text, "html.parser")

        # Try multiple selectors as Amazon's HTML structure varies
        selectors = [
            "h2 a.a-link-normal",
            "h2.a-size-mini a",
            "h3.s-size-base a",
            "h2.s-size-base a",
            "[data-component-type='s-search-result'] h2 a",
            ".s-result-item h2 a",
            ".s-search-result a[href*='/dp/']",
            "h3 a[href*='/dp/']",
            ".a-section h3 a",
            "[data-cy='title-recipe-title'] a",
            ".s-product-image-container a",
            "a[href*='/dp/']"
        ]
        
        found_links = False
        for selector in selectors:
            links_found = soup.select(selector)
            if links_found:
                print(f"[INFO] Using selector: {selector}, found {len(links_found)} links")
                for a in links_found:
                    href = a.get("href")
                    print(f"[DEBUG] Found href: {href}")
                    if href:
                        if "/dp/" in href:
                            if href.startswith("http"):
                                product_url = href.split("?")[0]
                            else:
                                product_url = BASE_URL + href.split("?")[0]
                            links.append(product_url)
                            print(f"[DEBUG] Added link: {product_url}")
                        else:
                            print(f"[DEBUG] Skipping link (no /dp/): {href}")
                    else:
                        print(f"[DEBUG] No href found in link element")
                found_links = True
                break
        
        if not found_links:
            print(f"[WARN] No products found on page {page} with any selector")
            # Debug: save the HTML to see what's happening
            with open(f"debug_page_{page}.html", "w", encoding="utf-8") as f:
                f.write(r.text)
            print(f"[DEBUG] Saved page HTML to debug_page_{page}.html")

        time.sleep(2)  # increased delay to avoid being blocked
    return list(set(links))

def normalize_price(price_text):
    """Normalize price format to consistent €X,XXX.XX format."""
    if not price_text or price_text == "N/A":
        return "N/A"
    
    # Remove extra spaces and non-price characters
    price_text = re.sub(r'[^\d.,€]', '', price_text)
    
    # Extract just the numbers, comma, and dot
    numbers = re.findall(r'[\d.,]+', price_text)
    if not numbers:
        return "N/A"
    
    price_num = numbers[0]
    
    # Handle different formats
    if ',' in price_num and '.' in price_num:
        # Format like 1,234.56 or 1.234,56
        if price_num.rfind(',') > price_num.rfind('.'):
            # German format: 1.234,56 -> 1234.56
            price_num = price_num.replace('.', '').replace(',', '.')
        # else: US format 1,234.56 is already correct
    elif ',' in price_num:
        # Could be thousands separator (1,234) or decimal (12,34)
        if len(price_num.split(',')[1]) <= 2:
            # Decimal separator: 12,34 -> 12.34
            price_num = price_num.replace(',', '.')
        # else: thousands separator, keep as is
    
    try:
        # Convert to float and format consistently
        price_float = float(price_num.replace(',', ''))
        return f"€{price_float:,.2f}"
    except:
        return f"€{price_text}"

def extract_specs(url):
    """Extract specs from an Amazon product page."""
    print(f"[INFO] Scraping {url}")
    try:
        r = requests.get(url, headers=HEADERS)
        soup = BeautifulSoup(r.text, "html.parser")

        # Product title
        title_elem = soup.select_one("#productTitle")
        title = title_elem.get_text(strip=True) if title_elem else "N/A"

        # Price
        price_elem = soup.select_one(".a-price .a-offscreen")
        if not price_elem:
            price_elem = soup.select_one(".a-price-symbol + .a-offscreen")
        if not price_elem:
            price_elem = soup.select_one(".a-price-whole")
        raw_price = price_elem.get_text(strip=True) if price_elem else "N/A"
        price = normalize_price(raw_price)

        text_chunks = []

        # Product bullet points
        bullets = soup.select("#feature-bullets li span.a-list-item")
        text_chunks.extend([b.get_text(strip=True) for b in bullets])

        # Tech specs table(s)
        for table in soup.select("table, div#productDetails_techSpec_section_1, div#productDetails_detailBullets_sections1"):
            text_chunks.append(table.get_text(" ", strip=True))

        full_text = " ".join(text_chunks)

        # Extract CPU - more specific patterns, also match 'Prozessor' (German)
        cpu = "N/A"
        cpu_patterns = [
            r"(AMD Ryzen \d+ \w+(?:\s+\w+)?)(?:\s*Prozessor)?\s*(?:\d+x)?(?:\d+\.?\d*\s?GHz)?",  # AMD Ryzen 7 5700X Prozessor
            r"(Intel Core i[3579]-\w+(?:KF?|F)?)(?:\s*Prozessor)?",  # Intel Core i7-12700KF Prozessor
            r"(AMD Ryzen \d+ PRO \w+)(?:\s*Prozessor)?",  # AMD Ryzen 5 PRO 5655G Prozessor
            r"(Intel Core i[3579] \w+)(?:\s*Prozessor)?",  # Intel Core i7 4790 Prozessor
        ]
        for pattern in cpu_patterns:
            match = re.search(pattern, full_text, re.I)
            if match:
                cpu = match.group(1).strip()
                break

        # Extract GPU - focus on RTX 50XX and VRAM
        gpu = "N/A"
        gpu_patterns = [
            r"(RTX 50\d{2}(?:\s?Ti)?)(?:\s+(\d{1,2}\s?GB))?",  # RTX 5060 Ti 8GB, RTX 5070 12GB, RTX 5070 Ti 16GB
            r"GeForce (RTX 50\d{2}(?:\s?Ti)?)(?:\s+(\d{1,2}\s?GB))?",  # GeForce RTX 5070 12GB
        ]
        for pattern in gpu_patterns:
            match = re.search(pattern, full_text, re.I)
            if match:
                gpu_model = match.group(1)
                vram = match.group(2) if len(match.groups()) > 1 and match.group(2) else ""
                gpu = f"{gpu_model} {vram}".strip()
                break

        # Extract RAM - match only system RAM (exclude GDDR, focus on DDR3/DDR4/DDR5, etc.)
        ram_match = re.search(r"((?:DDR[345]\s*\d+\s*GB)|(?:\d+\s*GB\s*DDR[345])|(?:\d+\s*GB\s*RAM))(?!\s*GDDR)", full_text, re.I)
        if ram_match:
            ram = ram_match.group(0)
        else:
            ram = "N/A"

        # Extract Storage
        storage_match = re.search(r"(\d+(?:\.\d+)?)\s?(TB|GB)\s?(SSD|HDD|NVMe|M\.2)", full_text, re.I)
        storage = storage_match.group(0) if storage_match else "N/A"

        # Extract Motherboard - also match 'Mainboard' (German)
        motherboard = "N/A"
        motherboard_patterns = [
            r"((?:ASUS|MSI|Gigabyte|ASRock|EVGA)\s+[A-Z]\d+[A-Z]*(?:-[A-Z0-9]+)*)",  # ASUS B450M-K II
            r"([A-Z]\d+[A-Z]*(?:-[A-Z0-9]+)*)\s+(?:Chipset|Motherboard|Mainboard)",  # B450M-K II Mainboard
            r"(AMD [A-Z]\d+[A-Z]*|Intel [A-Z]\d+[A-Z]*)\s+(?:Chipset|Mainboard)",  # AMD B450 Mainboard
            r"Mainboard\s*:?\s*([\w\- ]+)",  # Mainboard: B450M-K II
        ]
        for pattern in motherboard_patterns:
            match = re.search(pattern, full_text, re.I)
            if match:
                motherboard = match.group(1).strip()
                break

        # Extract Power Supply (Netzteil) wattage and brand
        psu_watt = "N/A"
        psu_brand = "N/A"
        # Look for wattage (e.g. 650W, 850 Watt, 750Watt)
        watt_match = re.search(r"(\d{3,4})\s?(W|Watt)", full_text, re.I)
        if watt_match:
            psu_watt = f"{watt_match.group(1)}W"
        # Look for brand before 'Netzteil' or 'Power Supply'
        brand_match = re.search(r"([A-Za-z0-9\-]+)\s+(?:Netzteil|Power Supply)", full_text, re.I)
        if brand_match:
            psu_brand = brand_match.group(1)

        # Extract star rating
        star_elem = soup.select_one("span.a-icon-alt")
        star_rating = star_elem.get_text(strip=True) if star_elem else "N/A"

        # Extract number of ratings
        ratings_elem = soup.select_one("span#acrCustomerReviewText, span.a-size-base.s-underline-text")
        if ratings_elem:
            ratings_text = ratings_elem.get_text(strip=True)
            ratings_match = re.search(r"([\d,.]+)", ratings_text)
            num_ratings = ratings_match.group(1).replace(",", "") if ratings_match else "N/A"
        else:
            num_ratings = "N/A"

        return {
            "Title": title,
            "Price": price,
            "URL": url,
            "CPU": cpu,
            "GPU": gpu,
            "RAM": ram,
            "Storage": storage,
            "Motherboard": motherboard,
            "PSU_Wattage": psu_watt,
            "PSU_Brand": psu_brand,
            "Star_Rating": star_rating,
            "Num_Ratings": num_ratings
        }
    except Exception as e:
        print(f"[ERROR] Failed to extract specs from {url}: {e}")
        return {
            "Title": "Error",
            "Price": "Error", 
            "URL": url,
            "CPU": "Error",
            "GPU": "Error",
            "RAM": "Error",
            "Storage": "Error",
            "Motherboard": "Error",
            "PSU_Wattage": "Error",
            "PSU_Brand": "Error"
        }

def parse_args():
    """Parse command line arguments for queries and pages."""
    parser = argparse.ArgumentParser(description="Amazon PC Specs Scraper")
    parser.add_argument('--queries', nargs='+', default=["gaming pc 5060", "gaming pc 5070"],
                        help='List of search queries (default: ["gaming pc 5060", "gaming pc 5070"])')
    parser.add_argument('--pages', type=int, default=2,
                        help='Number of pages to scrape per query (default: 2)')
    return parser.parse_args()

def main():
    # Parse command line arguments or use defaults
    args = parse_args()
    queries = args.queries
    pages = args.pages

    print(f"[INFO] Scraping queries: {queries} | Pages per query: {pages}")

    for query in queries:
        print(f"\n[INFO] Starting search for: '{query}'")
        product_links = search_amazon(query, pages=pages)
        print(f"[INFO] Found {len(product_links)} products from {pages} page(s)")

        data = []
        for link in product_links:
            try:
                specs = extract_specs(link)
                data.append(specs)
            except Exception as e:
                print(f"[WARN] Failed to scrape {link}: {e}")
            time.sleep(1)  # avoid being blocked

        df = pd.DataFrame(data)
        print("\n=== Product Table ===")
        print(df.to_string(index=False))

        # Save results to CSV file named after the query
        df.to_csv(f"amazon_pc_specs_{query.replace(' ', '_')}.csv", index=False, encoding="utf-8")
        print(f"\n[INFO] Data saved to amazon_pc_specs_{query.replace(' ', '_')}.csv")

if __name__ == "__main__":
    main()

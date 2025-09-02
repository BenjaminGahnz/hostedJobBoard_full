

import asyncio
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

async def scrape_detail(query: str):
    """
    Launches a single headed browser instance to perform the entire scraping process.
    Returns a list of scraped job dictionaries.
    """
    job_data = []
    url = f"https://www.google.com/search?q={query}+jobs+in+leipzig&udm=8&gl=us"

    async with async_playwright() as p:
        browser = None
        try:
            print("--- Launching browser for full scraping process (headed mode) ---")
            # For local development, we can run in headed mode to see the browser.
            browser = await p.chromium.launch(headless=False, args=["--no-sandbox"])
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/98.0.4758.102 Safari/537.36",
                viewport={'width': 1366, 'height': 768}
            )
            # We will use this single page for all scraping.
            page = await context.new_page()

            # Go to page
            print(f"Navigating to: {url}")
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            except PlaywrightTimeoutError:
                print("Timeout navigating to the page.")
                await page.screenshot(path="debug_goto_timeout.png")
                return []

            # Accept Cookies
            consent_selectors = [
                'button:has-text("Alle akzeptieren")', 'button:has-text("Accept all")',
                'button:has-text("Zustimmen")', 'div[role="button"]:has-text("Ich stimme zu")',
                'form[action^="https://consent.google.com"] button'
            ]
            consent_clicked = False
            for selector in consent_selectors:
                try:
                    consent_button = page.locator(selector).first
                    if await consent_button.is_visible(timeout=7000):
                        print(f"Consent dialog found with selector '{selector}', clicking...")
                        await consent_button.click(timeout=5000)
                        await page.wait_for_timeout(3000)
                        consent_clicked = True
                        print("Consent button clicked.")
                        break
                except: pass
            if not consent_clicked:
                print("Could not find or click any known consent button. Proceeding...")
                await page.screenshot(path="debug_no_consent_clicked.png")

            # Click first Link to activate the sidebar UI
            first_job_link_in_list_selector = "a.MQUd2b"
            print(f"Attempting to click the first job listing ('{first_job_link_in_list_selector}') to activate job UI.")
            try:
                first_job_link_loc = page.locator(first_job_link_in_list_selector).first
                await first_job_link_loc.wait_for(state="visible", timeout=15000)
                await first_job_link_loc.scroll_into_view_if_needed(timeout=5000)
                await page.wait_for_timeout(500)
                print("  Clicking the identified first 'MQUd2b' link...")
                await first_job_link_loc.click(timeout=10000, force=True)
                print("  Clicked the first 'MQUd2b' link. Waiting for details area...")
                await page.wait_for_timeout(4500)
            except Exception as e:
                print(f"  Warning: Could not click first 'MQUd2b' or error: {e}. Will attempt to proceed.")
                await page.screenshot(path="debug_first_link_error.png")

            # Scroll to the bottom of the page to load all job listings
            previous_height = await page.evaluate("document.body.scrollHeight")
            while True:
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(2000)  # Wait for content to load
                current_height = await page.evaluate("document.body.scrollHeight")
                if current_height == previous_height:  # Stop if no new content is loaded
                    break
                previous_height = current_height

            # Extract all Job Link Locators
            job_links_locator = page.locator("a.MQUd2b")
            count = await job_links_locator.count()
            print(f"Found {count} job listings.")
            
            if count == 0:
                print("No job listings found. Aborting detail scraping.")
                return []

            # --- Scraping job details from the sidebar ---
            print(f"--- Scraping details for {count} jobs ---")
            for i in range(count):
                try:
                    job_listing_loc = job_links_locator.nth(i)
                    job_link_url = await job_listing_loc.get_attribute("href")
                    
                    # Click the job listing to load details in the sidebar
                    await job_listing_loc.click(timeout=10000)
                    await page.wait_for_timeout(1500) # Wait for sidebar to load

                    print(f"Scraping details for job {i + 1}/{count}")
                    
                    # --- Extract details from the sidebar using the main page object ---
                    job_title_loc = page.locator("h1.cS4Vcb-pGL6qe-IRrXtf").first
                    job_title = await job_title_loc.text_content(timeout=7000)

                    job_description_loc = page.locator("span.hkXmid").first
                    additional_description_loc = page.locator("span.us2QZb").first
                    
                    # Changed from text_content() to inner_html() to get the markup
                    job_description_html = await job_description_loc.inner_html(timeout=5000)
                    additional_description_html = await additional_description_loc.inner_html(timeout=5000)
                    
                    # Concatenate the HTML strings
                    full_description = f"{job_description_html.strip()} {additional_description_html.strip()}"

                    # --- Extract Apply Links ---
                    div_locator = page.locator("div.yVRmze-s2gQvd.nNzjpf-cS4Vcb-PvZLI-DklQXe").first
                    a_tags_locator = div_locator.locator("a")
                    apply_links = []
                    a_tags_count = await a_tags_locator.count()
                    for j in range(a_tags_count):
                        href = await a_tags_locator.nth(j).get_attribute("href")
                        href_title = await a_tags_locator.nth(j).get_attribute("title")
                        if href:
                            apply_links.append({"href": href, "title": href_title})
                    print(f"  > Extracted {len(apply_links)} apply links.")

                    # --- Extract Company, Location, Source ---
                    extra_infos_loc = page.locator("div.waQ7qe.cS4Vcb-pGL6qe-ysgGef").first
                    extra_infos = await extra_infos_loc.text_content(timeout=5000)
                    parts = extra_infos.split("•")
                    company = parts[0].strip() if len(parts) > 0 else "Unknown Company"
                    location = parts[1].strip() if len(parts) > 1 else "Unknown Location"
                    source = parts[2].strip() if len(parts) > 2 else "Unknown Source"
                    print(f"  > Title: {job_title.strip()}, Company: {company}")
 
                    job_data.append({
                        "title": job_title.strip(),
                        "description": full_description.strip(),
                        "url": job_link_url.strip(),
                        "company": company,
                        "location": location,
                        "source": source,
                        "apply_links": apply_links
                    })
                except Exception as e:
                    print(f"--> Failed to extract details for job {i+1}: {e}")
                    await page.screenshot(path=f"debug_extraction_error_job_{i+1}.png")
                    continue # Move to the next job
        except Exception as e:
            print(f"An error occurred during Playwright execution: {e}")
            return job_data # Return any data scraped before the error
        finally:
            if browser:
                await browser.close()
    
    print(f"--- Scraper finished. Found {len(job_data)} jobs. ---")
    return job_data

if __name__ == '__main__':
    # This block allows you to run the scraper directly for testing.
    print("--- Running scraper directly for testing ---")
    test_jobs = asyncio.run(scrape_detail("Software Engineer"))
    print(f"--- Test finished. Scraped {len(test_jobs)} jobs. ---")
    for job in test_jobs:
        print(f"  - {job['title']} at {job['company']}")

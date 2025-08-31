from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError


async def scrape_detail(query: str):
    """
    Launches a single headed browser instance to perform the entire scraping process.
    The browser window will remain visible while the script scrapes job details from each link.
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
            page = await context.new_page()

            # Go to page
            print(f"Navigating to: {url}")
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            except PlaywrightTimeoutError:
                print("Timeout navigating to the page.")
                await page.screenshot(path="debug_goto_timeout.png")
                return [{"error": "Timeout during initial page load."}]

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

            # Click first Link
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

            # Extract all Job Links
            job_links_locator = page.locator("a.MQUd2b")
            job_links = []
            count = await job_links_locator.count()
            print(f"Found {count} job links.")

            for i in range(count):
                try:
                    job_link_locator = job_links_locator.nth(i)
                    job_link_url = await job_link_locator.get_attribute("href")
                    if job_link_url:
                        job_links.append(job_link_url)
                        print(f"Link {i+1}: {job_link_url}")
                except Exception as e:
                    print(f"Error extracting link {i+1}: {e}")

            print("")

            if not job_links:
                print("No job links found. Aborting detail scraping.")
                return []

            # --- Scraping job details in the same browser ---
            print(f"--- Scraping details for {len(job_links)} jobs ---")
            # Reuse the same page object to navigate to each job link.
            for i, job_link in enumerate(job_links): # Use a new page for each job for better isolation
                detail_page = None
                try:
                    detail_page = await context.new_page()
                    print(f"Scraping details for job {i + 1}/{len(job_links)}: {job_link}")
                    await detail_page.goto(job_link, wait_until="domcontentloaded", timeout=60000)

                    # Since we navigate on the same page, we can always use .first()
                    job_title_loc = detail_page.locator("h1.cS4Vcb-pGL6qe-IRrXtf").first
                    job_title = await job_title_loc.text_content(timeout=7000)

                    job_description_loc = detail_page.locator("span.hkXmid").first
                    additional_description_loc = detail_page.locator("span.us2QZb").first
                    job_description = await job_description_loc.text_content(timeout=5000)
                    additional_description = await additional_description_loc.text_content(timeout=5000)
                    full_description = f"{job_description.strip()} {additional_description.strip()}"

                    # --- Extract Apply Links ---
                    div_locator = detail_page.locator("div.yVRmze-s2gQvd.nNzjpf-cS4Vcb-PvZLI-DklQXe").first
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
                    extra_infos_loc = detail_page.locator("div.waQ7qe.cS4Vcb-pGL6qe-ysgGef").first
                    extra_infos = await extra_infos_loc.text_content(timeout=5000)
                    parts = extra_infos.split("•")
                    company = parts[0].strip() if len(parts) > 0 else "Unknown Company"
                    location = parts[1].strip() if len(parts) > 1 else "Unknown Location"
                    source = parts[2].strip() if len(parts) > 2 else "Unknown Source"
                    print(f"  > Title: {job_title.strip()}, Company: {company}")
 
                    job_data.append({
                        "title": job_title.strip(),
                        "description": full_description.strip(),
                        "url": job_link.strip(),
                        "company": company,
                        "location": location,
                        "source": source,
                        "apply_links": apply_links
                    })
                except Exception as e:
                    print(f"--> Failed to extract details for job {i+1} ({job_link}): {e}")
                    if detail_page:
                        await detail_page.screenshot(path=f"debug_extraction_error_job_{i+1}.png")
                    continue # Move to the next job
                finally:
                    if detail_page:
                        await detail_page.close()
        except Exception as e:
            print(f"An error occurred during Playwright execution: {e}")
        finally:
            if browser:
                await browser.close()
    return job_data

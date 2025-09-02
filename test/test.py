from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
import time

def get_detail(query: str):
    job_data = [] # Changed from results to job_data for clarity
    url = f"https://www.google.com/search?q={query}+jobs+in+leipzig&udm=8&gl=us"

    with sync_playwright() as p:
        browser = None # Initialize browser to None for finally block
        try:
            # browser = p.chromium.launch(headless=False, slow_mo=250) # DEBUGGING
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/98.0.4758.102 Safari/537.36",
                viewport={'width': 1366, 'height': 768}
            )
            page = context.new_page()

            print(f"Navigating to: {url}")
            try:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
            except PlaywrightTimeoutError:
                print("Timeout navigating to the page.")
                page.screenshot(path="debug_goto_timeout.png")
                if browser: browser.close()
                return ["Error: Timeout during initial page load."]

            consent_selectors = [
                'button:has-text("Alle akzeptieren")', 'button:has-text("Accept all")',
                'button:has-text("Zustimmen")', 'div[role="button"]:has-text("Ich stimme zu")',
                'form[action^="https://consent.google.com"] button'
            ]
            consent_clicked = False
            for selector in consent_selectors:
                try:
                    consent_button = page.locator(selector).first
                    if consent_button.is_visible(timeout=7000):
                        print(f"Consent dialog found with selector '{selector}', clicking...")
                        consent_button.click(timeout=5000)
                        page.wait_for_timeout(2000) # Allow time for consent dialog to disappear
                        consent_clicked = True
                        print("Consent button clicked.")
                        break
                except Exception as e_consent:
                    print(f"Error with consent selector '{selector}': {e_consent}") # Log specific error
            if not consent_clicked:
                print("Could not find or click any known consent button. Proceeding...")
                page.screenshot(path="debug_no_consent_clicked.png")

            # Click first Link in the list to activate the job UI details pane
            first_job_link_in_list_selector = "a.MQUd2b" # This is one of the job links in the left panel
            print(f"Attempting to click the first job listing ('{first_job_link_in_list_selector}') to activate job UI.")
            try:
                first_job_link_loc = page.locator(first_job_link_in_list_selector).first
                first_job_link_loc.wait_for(state="visible", timeout=20000) # Increased timeout
                first_job_link_loc.scroll_into_view_if_needed(timeout=5000)
                page.wait_for_timeout(500)
                print("  Clicking the identified first 'MQUd2b' link...")
                first_job_link_loc.click(timeout=10000)
                print("  Clicked the first 'MQUd2b' link. Waiting for details area to initially load...")
                # Wait for the detail pane to show something after the first click
                page.locator("h1.LZAQDf.cS4Vcb-pGL6qe-IRrXtf").first.wait_for(state="visible", timeout=15000)
                page.wait_for_timeout(2500) # Give it a bit more time
            except Exception as e:
                print(f"  Warning: Could not click first 'MQUd2b' or error after click: {e}. Will attempt to proceed.")
                page.screenshot(path="debug_first_link_error.png")

            # Scroll to the bottom of the page to load all job listings in the left pane
            print("Scrolling to load all job listings in the left pane...")
            previous_height = -1
            current_scroll_attempts = 0
            max_scroll_attempts = 15 # Prevent infinite loop

            # It's better to scroll within the job listings container if identifiable
            # For Google, scrolling the main window usually works for the left job list pane.
            while current_scroll_attempts < max_scroll_attempts:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(2500)  # Wait for content to load
                current_height = page.evaluate("document.body.scrollHeight")
                if current_height == previous_height:
                    print("  No more new content loaded by scrolling.")
                    break
                previous_height = current_height
                current_scroll_attempts += 1
                print(f"  Scrolled, new height: {current_height}. Attempt: {current_scroll_attempts}")
            if current_scroll_attempts >= max_scroll_attempts:
                print("  Reached max scroll attempts.")


            # Get all clickable job list items from the left pane AND their corresponding hrefs
            job_list_item_locators = page.locator("a.MQUd2b") # These are the clickable items in the left list
            num_job_items = job_list_item_locators.count()
            print(f"Found {num_job_items} job list items after scrolling.")

            # Store hrefs separately as clicking might change the page state for get_attribute
            job_links_hrefs = []
            for i in range(num_job_items):
                try:
                    href = job_list_item_locators.nth(i).get_attribute("href")
                    if href:
                        job_links_hrefs.append(href)
                    else: # Fallback if href is not directly on 'a.MQUd2b' or it's javascript:void(0)
                        # This might indicate the URL isn't directly useful or needs another approach
                        job_links_hrefs.append(f"placeholder_url_for_job_{i+1}")
                        print(f"Warning: Could not get href for job item {i+1}. Using placeholder.")
                except Exception as e_href:
                    print(f"Error getting href for job item {i+1}: {e_href}")
                    job_links_hrefs.append(f"error_getting_url_for_job_{i+1}")


            # Selectors for the detail pane (right side)
            detail_title_selector = "h1.LZAQDf.cS4Vcb-pGL6qe-IRrXtf"
            detail_desc_selector_1 = "span.hkXmid" # Main description
            detail_desc_selector_2 = "span.us2QZb" # Additional/requirements

            for i in range(num_job_items):
                print(f"\n--- Processing Job {i+1}/{num_job_items} ---")
                current_job_item_locator = job_list_item_locators.nth(i)
                job_url_for_storage = job_links_hrefs[i] if i < len(job_links_hrefs) else "URL not captured"


                try:
                    current_job_item_locator.scroll_into_view_if_needed(timeout=5000)
                    page.wait_for_timeout(300) # Brief pause
                    
                    # Get current title in detail pane to check if it changes
                    old_title_text = ""
                    try:
                        if page.locator(detail_title_selector).first.is_visible(timeout=1000): # Check if visible before getting text
                           old_title_text = page.locator(detail_title_selector).first.text_content(timeout=1000)
                    except: # If title not there or stale, old_title_text remains ""
                        pass

                    print(f"  Clicking job list item {i+1}...")
                    current_job_item_locator.click(timeout=10000)
                    
                    # Wait for the detail pane to update.
                    # Strategy 1: Wait for the title element to be visible and (ideally) different.
                    print(f"  Waiting for detail pane to update for job {i+1}...")
                    try:
                        page.locator(detail_title_selector).first.wait_for(state="visible", timeout=15000)
                        # Add a check to see if title text actually changed, if old_title_text was captured
                        # This is an advanced wait condition, for now, visibility + small timeout might work.
                        # For more robustness:
                        # page.wait_for_function(f"""
                        #     () => {{
                        #         const el = document.querySelector('{detail_title_selector}');
                        #         return el && el.textContent.trim() !== '{old_title_text.strip().replace("'", "\\'")}';
                        #     }}
                        # """, timeout=10000)
                        page.wait_for_timeout(2000) # Give JS time to fully render all details
                    except PlaywrightTimeoutError:
                        print(f"  Timeout waiting for detail pane title to update for job {i+1}.")
                        page.screenshot(path=f"debug_detail_pane_timeout_job_{i+1}.png")
                        continue # Skip this job

                    # Extract job title from the detail pane
                    job_title = page.locator(detail_title_selector).first.text_content(timeout=5000)
                    print(f"  Extracted Title: {job_title.strip()}")

                    # Extract job description
                    job_description_parts = []
                    try:
                        desc1 = page.locator(detail_desc_selector_1).first.text_content(timeout=5000)
                        job_description_parts.append(desc1.strip())
                    except Exception as e_desc1:
                        print(f"  Could not find primary description (span.hkXmid): {e_desc1}")
                        # page.screenshot(path=f"debug_desc1_missing_job_{i+1}.png")


                    try:
                        # Sometimes there are multiple span.us2QZb, concatenate them
                        additional_desc_elements = page.locator(detail_desc_selector_2).all()
                        if additional_desc_elements:
                            for el in additional_desc_elements:
                                job_description_parts.append(el.text_content(timeout=2000).strip())
                        else:
                             print(f"  No additional description (span.us2QZb) found.")
                    except Exception as e_desc2:
                        print(f"  Error extracting additional description (span.us2QZb): {e_desc2}")
                        # page.screenshot(path=f"debug_desc2_missing_job_{i+1}.png")

                    full_description = " ".join(job_description_parts).strip()
                    if not full_description:
                        print(f"  Warning: Full description is empty for job {i+1}.")
                        page.screenshot(path=f"debug_empty_description_job_{i+1}.png")


                    job_data.append({
                        "title": job_title.strip(),
                        "description": full_description,
                        "url": job_url_for_storage # Store the originally extracted URL
                    })
                    # print(f"  Added job: {job_data[-1]}") # Less verbose, already printed title

                except Exception as e_job_item:
                    print(f"  Error processing job item {i+1}: {e_job_item}")
                    page.screenshot(path=f"debug_job_item_error_{i+1}.png")
                    continue # Move to the next job item

            print("\n--- Final Extracted Job Titles ---")
            for i, job in enumerate(job_data):
                print(f"  Job {i+1}: {job['title']}")

        except PlaywrightTimeoutError as pte:
            print(f"A Playwright timeout occurred: {pte}")
            if page: page.screenshot(path="debug_playwright_timeout_overall.png")
        except Exception as e:
            print(f"An unexpected error occurred: {e}")
            if page: page.screenshot(path="debug_unexpected_error_overall.png")
        finally:
            if browser:
                print("Closing browser.")
                browser.close()

        return job_data


if __name__ == "__main__":
    search_query = "geologe"
    print(f"--- Starting job search for '{search_query}' ---")
    job_details_list = get_detail(search_query)
    print(f"\n--- Job Search Finished. Found {len(job_details_list)} jobs. ---")
    # for job in job_details_list:
    # print(f"Title: {job['title']}\nURL: {job['url']}\nDescription: {job['description'][:100]}...\n")
import requests
from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError


def scrape_google_jobs(query):

# Define the target URL
    url = f"https://www.google.com/search?q={query}+jobs+in+leipzig&udm=8&gl=de"

    # Set the headers to mimic a real browser
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/104.0.0.0 Safari/537.36"
    }

    # Send an HTTP GET request
    response = requests.get(url, headers=headers)

    # Parse the HTML response
    soup = BeautifulSoup(response.text, "html.parser")

    # Initialize an empty list for job results
    jobs_results = []

    # Find all job listing elements
    for job_element in soup.select("div.EimVGf"):
        job_data = {
            "title": job_element.select_one("div.tNxQIb.PUpOsf").text if job_element.select_one("div.tNxQIb.PUpOsf") else None,
            "company": job_element.select_one("div.a3jPc").text if job_element.select_one("div.a3jPc") else None,
            "location": job_element.select_one(".FqK3wc").text.split("•")[0] if job_element.select_one(".FqK3wc") else None,
            "source": job_element.select_one(".FqK3wc").text.split("•")[1] if job_element.select_one(".FqK3wc") and "•" in job_element.select_one(".FqK3wc").text else None
        }

        # Check for job extensions (additional info)
        extensions = [ext.text for ext in job_element.select(".K3eUK")] if job_element.select(".K3eUK") else []
        if extensions:
            job_data["extensions"] = extensions

        jobs_results.append(job_data)

    # Print the scraped job results
    #print(jobs_results)
    print (jobs_results)

def scrape_detail(query: str):
    results = []
    url = f"https://www.google.com/search?q={query}+jobs+in+leipzig&udm=8&gl=us"

    with sync_playwright() as p:
        try:   
#Start Browser
                # browser = p.chromium.launch(headless=False, slow_mo=250) # DEBUGGING: headless=False
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/98.0.4758.102 Safari/537.36",
#                    locale="de-DE",
#                    timezone_id="Europe/Berlin",
                    viewport={'width': 1366, 'height': 768}
                )
                page = context.new_page()

        #Go to page
                print(f"Navigating to: {url}")
                try:
                    page.goto(url, wait_until="domcontentloaded", timeout=60000)
                except PlaywrightTimeoutError:
                    print("Timeout navigating to the page.")
                    page.screenshot(path="debug_goto_timeout.png")
                    browser.close()
                    return ["Error: Timeout during initial page load."]
                
        #Accept Cookies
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
                            page.wait_for_timeout(3000) 
                            consent_clicked = True
                            print("Consent button clicked.")
                            break 
                    except: pass
                if not consent_clicked:
                    print("Could not find or click any known consent button. Proceeding...")
                    page.screenshot(path="debug_no_consent_clicked.png")

        #Click first Link
                first_job_link_in_list_selector = "a.MQUd2b"
                print(f"Attempting to click the first job listing ('{first_job_link_in_list_selector}') to activate job UI.")
                try:
                    first_job_link_loc = page.locator(first_job_link_in_list_selector).first
                    first_job_link_loc.wait_for(state="visible", timeout=15000)
                    first_job_link_loc.scroll_into_view_if_needed(timeout=5000)
                    page.wait_for_timeout(500)
                    print("  Clicking the identified first 'MQUd2b' link...")
                    first_job_link_loc.click(timeout=10000, force=True) 
                    print("  Clicked the first 'MQUd2b' link. Waiting for details area...")
                    page.wait_for_timeout(4500) 
                except Exception as e:
                    print(f"  Warning: Could not click first 'MQUd2b' or error: {e}. Will attempt to proceed.")
                    page.screenshot(path="debug_first_link_error.png")

# Scroll to the bottom of the page to load all job listings
                previous_height = page.evaluate("document.body.scrollHeight")
                while True:
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    page.wait_for_timeout(2000)  # Wait for content to load
                    current_height = page.evaluate("document.body.scrollHeight")
                    if current_height == previous_height:  # Stop if no new content is loaded
                        break
                    previous_height = current_height

# Extract all Job Links 
                job_links_locator = page.locator("a.MQUd2b")
                job_links=[]
                job_data = []
                print(f"Found {job_links_locator.count()} job links.")

                for i in range(job_links_locator.count()):
                    try:
                        job_link_locator = job_links_locator.nth(i)
                        job_link_url = job_link_locator.get_attribute("href")  # Extract the href attribute
                        if job_link_url:  # Ensure the URL is not None
                            job_links.append(job_link_url)  # Add the URL to the list
                            print(f"Link {i+1}: {job_link_url}")
                    except Exception as e:
                        print(f"Error extracting link {i+1}: {e}")

                print(f"")

                

# Iterate over each job link and extract details                
                for i, job_link in enumerate(job_links):
                        page.goto(job_link, wait_until="domcontentloaded", timeout=60000)

                        if i ==0:
                            job_title = page.locator("h1.cS4Vcb-pGL6qe-IRrXtf").nth(0).text_content(timeout=5000)
                            print(f"Added job: {job_title.strip()}")
                        
                            # Extract job description from the first <span class="hkXmid">
                            job_description = page.locator("span.hkXmid").nth(0).text_content(timeout=5000)

                            # Extract additional text from another <span> (replace with the correct selector)
                            additional_description = page.locator("span.us2QZb").nth(0).text_content(timeout=5000)

                            # Combine both descriptions
                            full_description = f"{job_description.strip()} {additional_description.strip()}"

                            # Locate the first <div> with the specified class
                            div_locator = page.locator("div.yVRmze-s2gQvd.nNzjpf-cS4Vcb-PvZLI-DklQXe").first

                            # Find all <a> tags inside this <div>
                            a_tags_locator = div_locator.locator("a")

                            # Extract the href attributes from all <a> tags
                            apply_links = []
                            
                            for i in range(a_tags_locator.count()):
                                href = a_tags_locator.nth(i).get_attribute("href")
                                href_title = a_tags_locator.nth(i).get_attribute("title")
                                if href:  # Ensure the href is not None
                                    apply_links.append({"href": href, "title": href_title})  # Add both href and title as a dictionary

                            # Print the extracted links
                            print("Extracted links:", apply_links)                           

                            job_data.append({
                                "title": job_title.strip(),
                                "description": full_description.strip(),
                                "url": job_link.strip(),
                                "apply_links": apply_links  # Add the list of links and titles
                            })

                        else:     
                            # Extract job title
                            job_title = page.locator("h1.cS4Vcb-pGL6qe-IRrXtf").nth(1).text_content(timeout=5000)
                            print(f"Added job: {job_title.strip()}")
                            
                            # Extract job description from the first <span class="hkXmid">
                            job_description = page.locator("span.hkXmid").nth(1).text_content(timeout=5000)
                            # Extract additional text from another <span> (replace with the correct selector)
                            additional_description = page.locator("span.us2QZb").nth(1).text_content(timeout=5000)
                            # Combine both descriptions
                            full_description = f"{job_description.strip()} {additional_description.strip()}"
                            
                            # Locate the first <div> with the specified class
                            div_locator = page.locator("div.yVRmze-s2gQvd.nNzjpf-cS4Vcb-PvZLI-DklQXe").nth(1)
                            # Find all <a> tags inside this <div>
                            a_tags_locator = div_locator.locator("a")
                            # Extract the href attributes from all <a> tags
                            apply_links = []
                            for i in range(a_tags_locator.count()):
                                href = a_tags_locator.nth(i).get_attribute("href")
                                href_title = a_tags_locator.nth(i).get_attribute("title")
                                if href:  # Ensure the href is not None
                                    apply_links.append({"href": href, "title": href_title})  # Add both href and title as a dictionary
                            # Print the extracted links
                            print("Extracted links:", apply_links)                           

                            job_data.append({
                                "title": job_title.strip(),
                                "description": full_description.strip(),
                                "url": job_link.strip(),
                                "apply_links": apply_links 
                            })

        except Exception as e:
                print(f"An error occurred: {e}")
        finally:
                browser.close()

        return results

   
        

if __name__ == "__main__":
    # Example usage
    scrape_google_jobs("Geologe")

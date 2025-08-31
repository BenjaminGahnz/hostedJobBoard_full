import asyncio
from scrapers.google_jobs_scraper import  scrape_detail
from database import Database


async def main():
    """
    The main asynchronous function to run the scraper and database operations.
    """
    db = Database("my_jobs.db")
    search_query = "Geologe"

    # Since scrape_detail is an async function, we must 'await' it.
    google_jobs = await scrape_detail(search_query)

    if google_jobs:
        for job in google_jobs:
            db.insert_job(job)
    else:
        print("No jobs scraped or an error occurred during scraping.")

    print("\n--- All Jobs in DB after scraping ---")
    all_jobs_in_db = db.get_all_jobs()
    for job in all_jobs_in_db:
        print(f"ID: {job['id']}, Title: {job['title']}, Company: {job['company']}, URL: {job['url']}")
        if job['apply_links']:
            print("  Apply Links:")
            for link in job['apply_links']:
                print(f"    - {link['title']}: {link['href']}")
        print("-" * 20)

    db.close()

if __name__ == "__main__":
    # Use asyncio.run() to execute the async main function.
    asyncio.run(main())

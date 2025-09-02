from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError
import asyncio
import os
import sys
from pathlib import Path


sys.path.append(str(Path(__file__).resolve().parent.parent))

# imports from the project root
from Backend.scrapers.google_jobs_scraper import scrape_detail
from Backend.database import Database

async def _scrape_and_save(search_query: str):
    """
    An internal async helper that runs the scraper and saves the results to the DB.
    """
    # Use the database from the Backend for consistency.
    db_path = str(Path(__file__).resolve().parent.parent / "Backend" / "my_jobs.db")
    db = Database(db_path)

    print(f"--- scraper_runner: Starting scraper for query: '{search_query}' ---")
    google_jobs = await scrape_detail(search_query)

    if google_jobs:
        print(f"--- scraper_runner: Scraped {len(google_jobs)} jobs. Inserting into DB. ---")
        for job in google_jobs:
            db.insert_job(job)
    else:
        print("--- scraper_runner: No jobs scraped or an error occurred. ---")

    db.close()
    return google_jobs or []

def scrape(search_query: str):
    """
    This is the synchronous entry point called by local_server.py.
    It runs the asynchronous scraper logic and returns the result.
    """
    try:
        
        scraped_jobs = asyncio.run(_scrape_and_save(search_query))
        return {"status": "success", "data": scraped_jobs}
    except Exception as e:
        print(f"--- scraper_runner: An error occurred during scraping: {e} ---")
        return {"status": "error", "message": str(e)}
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import sqlite3
from pydantic import BaseModel, Field
from typing import List, Optional
from pathlib import Path
import math
from fastapi import Body
from scrapers.google_jobs_scraper import scrape_detail # Or your scraper function
from database import Database # Or your database class

# --- Configuration ---
# This path logic assumes api.py is in Jobs/Backend/ and the db is in the same directory.
API_DIR = Path(__file__).parent
DATABASE_PATH = str(API_DIR / "my_jobs.db")
db = Database("my_jobs.db")

# --- Pydantic Models for Data Validation & Serialization ---
# These models define the structure for API responses, ensuring type safety
# and providing clear contracts for the frontend.

class LocationModel(BaseModel):
    city: str
    country: str

class Job(BaseModel):
    job_id: int = Field(alias="id")
    job_title: str = Field(alias="title")
    company_name: str = Field(alias="company")
    location: LocationModel
    job_description: Optional[str] = Field(alias="description")
    application_url: str = Field(alias="url")
    job_source: Optional[str] = Field(alias="source")
    date_posted: Optional[str] = Field(alias="date_scraped")
    salary_range: Optional[str] = None
    employment_type: Optional[str] = None
    experience_level: Optional[str] = None

    class Config:
        from_attributes = True
        populate_by_name = True

class JobsResponse(BaseModel):
    jobs: List[Job]
    totalPages: int

class FilterOptions(BaseModel):
    locations: List[str]
    company_names: List[str]
    employment_types: List[str]

class ScrapeRequest(BaseModel):
    search_query: str


# --- FastAPI Application Setup ---
app = FastAPI()

@app.on_event("startup")
def startup_event():
    """
    A startup event handler to check the database connection and content.
    This provides immediate feedback in the console when the server starts.
    """
    print("--- API Starting Up ---")
    db_file = Path(DATABASE_PATH)
    print(f"Attempting to connect to database at: {db_file.resolve()}")

    if not db_file.exists():
        print("!!! WARNING: Database file does not exist at the specified path. !!!")
        print("!!! A new empty database will be created by sqlite3. !!!")
        print("!!! This will result in 'No jobs found' until the scraper is run. !!!")
        return

    try:
        # Use a temporary connection to check the content
        conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
        cursor = conn.cursor()
        # Check if the 'jobs' table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'")
        if cursor.fetchone() is None:
            print("!!! ERROR: Database exists, but the 'jobs' table was not found. !!!")
            print("!!! Please ensure the backend scraper has run successfully to create the table. !!!")
        else:
            count = cursor.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            print(f"--> Successfully connected. Found {count} jobs in the 'jobs' table.")
    except sqlite3.Error as e:
        print(f"!!! DATABASE CONNECTION FAILED ON STARTUP: {e} !!!")
    finally:
        if 'conn' in locals() and conn:
            conn.close()


# --- CORS Middleware ---
origins = [
    "http://localhost:5173",  # Default Vite dev server port
    "http://localhost:3000",  # Common alternative
    "http://127.0.0.1:5173",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Database Dependency ---
def get_db():
    """
    Dependency function to get a database connection.
    It uses a 'yield' to ensure the connection is closed after the request.
    """
    conn = sqlite3.connect(DATABASE_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


# --- API Routes ---
@app.get("/")
def read_root():
    return {"message": "Welcome to the Jobs API!"}


@app.get("/api/v1/jobs", response_model=JobsResponse)
def get_jobs(
    search_query: Optional[str] = None,
    location: Optional[str] = None,
    company_name: Optional[str] = None,
    page: int = 1,
    limit: int = 12,
    db: sqlite3.Connection = Depends(get_db)
):
    """
    Fetches jobs from the database 
    """
    try:
        cursor = db.cursor()

        base_query = "FROM jobs"
        count_query = "SELECT COUNT(id) " + base_query
        select_query = "SELECT id, title, company, location, description, url, source, date_scraped " + base_query

        conditions = []
        params = {}

        if search_query:
            conditions.append("(title LIKE :search OR company LIKE :search OR description LIKE :search)")
            params['search'] = f"%{search_query}%"

        if location:
            conditions.append("location = :location")
            params['location'] = location

        if company_name:
            conditions.append("company = :company_name")
            params['company_name'] = company_name

        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)
            count_query += where_clause
            select_query += where_clause

        # Get total count for pagination
        total_jobs = cursor.execute(count_query, params).fetchone()[0]
        total_pages = math.ceil(total_jobs / limit)

        # Get paginated jobs
        offset = (page - 1) * limit
        select_query += " ORDER BY id DESC LIMIT :limit OFFSET :offset"
        params['limit'] = limit
        params['offset'] = offset

        db_jobs = cursor.execute(select_query, params).fetchall()

        # Transform data to match the Job model
        jobs_list = []
        for job_row in db_jobs:
            job_dict = dict(job_row)
            # Safely transform location string to object, handling None/NULL values
            loc_str = job_dict.get("location")
            if loc_str and isinstance(loc_str, str):
                city_country = loc_str.split(',')
                if len(city_country) == 2:
                    location_model = LocationModel(city=city_country[0].strip(), country=city_country[1].strip())
                else:
                    location_model = LocationModel(city=loc_str.strip(), country="")
            else:
                # Provide a default for jobs with no location to prevent errors
                location_model = LocationModel(city="Not specified", country="")
            job_dict["location"] = location_model
            jobs_list.append(Job.model_validate(job_dict))

        return JobsResponse(jobs=jobs_list, totalPages=total_pages)

    except sqlite3.OperationalError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database operational error: {e}"
        )


@app.get("/api/v1/jobs/filters", response_model=FilterOptions)
def get_filters(db: sqlite3.Connection = Depends(get_db)):
    """
    Dynamically fetches available filter options from the database.
    """
    try:
        cursor = db.cursor()

        locations_query = "SELECT DISTINCT location FROM jobs WHERE location IS NOT NULL ORDER BY location"
        locations = [row[0] for row in cursor.execute(locations_query).fetchall()]

        companies_query = "SELECT DISTINCT company FROM jobs WHERE company IS NOT NULL ORDER BY company"
        company_names = [row[0] for row in cursor.execute(companies_query).fetchall()]

        # The database schema does not contain 'employment_type', so we return an empty list
        # as indicated by the frontend service code.
        employment_types = []

        return FilterOptions(
            locations=locations,
            company_names=company_names,
            employment_types=employment_types
        )
    except sqlite3.OperationalError as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database operational error: {e}"
        )


#? R<emoved cause Flask cant run an Playwright GUI which is needed for  captchas
"""
@app.post("/api/v1/jobs/scrape")
async def scrape_new_jobs(request: ScrapeRequest): # Changed to 'def'
    
    if not request.search_query:
        raise HTTPException(status_code=400, detail="A search query is required.")

    print(f"--- Starting scrape for query: '{request.search_query}' ---")
    try:
        # Call the synchronous function directly, without 'await'
        scraped_jobs = await scrape_detail(request.search_query) 

        if not scraped_jobs:
            return {"message": f"Scraping finished. No new jobs found for '{request.search_query}'."}

        
        db_conn = sqlite3.connect(DATABASE_PATH)
        new_jobs_count = 0
        for job in scraped_jobs:
            
            print(f"Adding job '{job['title']}' to database...")
            #This part needs to be implemented correctly with your DB schema
            new_jobs_count += 1
            db.insert_job(job)
        
            
        db.close()

        print(f"--- Scraping complete. Added {new_jobs_count} new job(s). ---")
        return {"message": f"Scraping complete. Added {new_jobs_count} new job(s) for '{request.search_query}'."}

    except Exception as e:
        import traceback
        traceback.print_exc() # Print the full traceback for better debugging
        print(f"!!! An error occurred during scraping: {e} !!!")
        raise HTTPException(status_code=500, detail="An internal server error occurred during the scraping process.")
 """
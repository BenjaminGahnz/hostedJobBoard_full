import math
import os
import mysql.connector
import uvicorn
from mysql.connector import pooling
from datetime import datetime
from typing import List, Optional
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field


DB_HOST = os.environ.get("DB_HOST")
DB_USER = os.environ.get("DB_USER")
DB_PASSWORD = os.environ.get("DB_PASSWORD")
DB_NAME = os.environ.get("DB_NAME")

db_connection_pool = None


class LocationModel(BaseModel):
    city: str
    country: str

class Job(BaseModel):
    job_id: int = Field(alias="id")
    job_title: Optional[str] = Field(alias="title", default=None)
    company_name: Optional[str] = Field(alias="company", default=None)
    location: LocationModel
    job_description: Optional[str] = Field(alias="description")
    application_url: Optional[str] = Field(alias="url", default=None)
    job_source: Optional[str] = Field(alias="source")
    date_posted: Optional[datetime] = Field(alias="date_scraped", default=None)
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


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan manager for the FastAPI application.
    This is the recommended way to handle startup and shutdown logic.
    """
    # --- Startup ---
    global db_connection_pool
    print("--- API Starting Up ---")
    if not all([DB_HOST, DB_USER, DB_PASSWORD, DB_NAME]):
        error_message = "FATAL ERROR: One or more required environment variables are not set (DB_HOST, DB_USER, DB_PASSWORD, DB_NAME)."
        print(error_message)
        # Raising an exception here will prevent the app from starting
        raise ValueError(error_message)

    try:
        print("--> Creating database connection pool...")
        db_connection_pool = pooling.MySQLConnectionPool(
            pool_name="jobs_api_pool",
            pool_size=5,
            host=DB_HOST,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME,
        )
        # Test the connection pool by getting and returning a connection
        conn = db_connection_pool.get_connection()
        print(f"--> Database connection pool created successfully. Connected to {DB_HOST}.")
        conn.close()  # Return the connection to the pool
    except mysql.connector.Error as err:
        print(f"!!! DATABASE CONNECTION POOL FAILED ON STARTUP: {err} !!!")
        db_connection_pool = None  # Ensure pool is None if creation fails

    yield

    # --- Shutdown ---
    print("--- API Shutting Down ---")
    # The mysql-connector-python pooling implementation does not have an explicit
    # pool.close() method. Connections are managed and closed when the application
    # process terminates. This is sufficient for graceful shutdown.


# --- FastAPI Application Setup ---
app = FastAPI(lifespan=lifespan)

# --- CORS Middleware ---
origins = [
    "http://localhost:5173",  # Default Vite dev server port
    "http://localhost:3000",  # Common alternative
    "http://127.0.0.1:5173",
    "https://jobsui.z1.web.core.windows.net" # Removed trailing slash for robustness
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
    conn = None
    if not db_connection_pool:
        raise HTTPException(status_code=503, detail="Database connection pool is not available.")

    try:
        conn = db_connection_pool.get_connection()
        yield conn
    except mysql.connector.Error as err:
        raise HTTPException(status_code=503, detail=f"Database connection error: {err}")
    finally:
        if conn and conn.is_connected():
            conn.close() # This returns the connection to the pool, it doesn't close it


def _parse_location_string(location_string: Optional[str]) -> LocationModel:
    """
    Parses a location string (e.g., "Berlin, Germany") into a structured LocationModel.
    Handles cases with missing parts or no location provided.
    """
    if not location_string or not isinstance(location_string, str):
        return LocationModel(city="Not specified", country="")
    
    parts = [part.strip() for part in location_string.split(',')]
    
    if len(parts) >= 2:
        return LocationModel(city=parts[0], country=parts[1])
    elif len(parts) == 1 and parts[0]:
        return LocationModel(city=parts[0], country="")
    return LocationModel(city="Not specified", country="")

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
    db: mysql.connector.connection.MySQLConnection = Depends(get_db)
):
    """
    Fetches jobs from the database 
    """
    try:
        cursor = db.cursor(dictionary=True)

        base_query = "FROM jobs"
        count_query = "SELECT COUNT(id) as total_jobs " + base_query
        select_query = "SELECT id, title, company, location, description, url, source, date_scraped " + base_query

        conditions = []
        params = []

        if search_query:
            conditions.append("(title LIKE %s OR company LIKE %s OR description LIKE %s)")
            search_term = f"%{search_query}%"
            params.extend([search_term, search_term, search_term])

        if location:
            conditions.append("location = %s")
            params.append(location)

        if company_name:
            conditions.append("company = %s")
            params.append(company_name)

        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)
            count_query += where_clause
            select_query += where_clause

        params_tuple = tuple(params)

        # Get total count for pagination
        cursor.execute(count_query, params_tuple)
        total_jobs = cursor.fetchone()['total_jobs']
        total_pages = math.ceil(total_jobs / limit)

        # Get paginated jobs
        offset = (page - 1) * limit
        select_query += " ORDER BY id DESC LIMIT %s OFFSET %s"
        params.extend([limit, offset])

        cursor.execute(select_query, tuple(params))
        db_jobs = cursor.fetchall()

        # Transform data to match the Job model
        jobs_list = []
        for job_row in db_jobs:
            job_row["location"] = _parse_location_string(job_row.get("location"))
            jobs_list.append(Job.model_validate(job_row))

        return JobsResponse(jobs=jobs_list, totalPages=total_pages)

    except mysql.connector.Error as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database operational error: {e}"
        )


@app.get("/api/v1/jobs/filters", response_model=FilterOptions)
def get_filters(db: mysql.connector.connection.MySQLConnection = Depends(get_db)):
    """
    Dynamically fetches available filter options from the database.
    """
    try:
        cursor = db.cursor(dictionary=True)

        locations_query = "SELECT DISTINCT location FROM jobs WHERE location IS NOT NULL ORDER BY location"
        cursor.execute(locations_query)
        locations = [row['location'] for row in cursor.fetchall()]

        companies_query = "SELECT DISTINCT company FROM jobs WHERE company IS NOT NULL ORDER BY company"
        cursor.execute(companies_query)
        company_names = [row['company'] for row in cursor.fetchall()]

        # The database schema does not contain 'employment_type', so we return an empty list
        # as indicated by the frontend service code.
        employment_types = []

        return FilterOptions(
            locations=locations,
            company_names=company_names,
            employment_types=employment_types
        )
    except mysql.connector.Error as e:
        raise HTTPException(
            status_code=500,
            detail=f"Database operational error: {e}"
        )


#? R<emoved because Flask cant run an Playwright GUI which is needed for  captchas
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

if __name__ == "__main__":
    # Azure App Service and other platforms provide the port through the PORT env var.
    # We default to 8000 for local development if it's not set.
    port = int(os.environ.get("PORT", 8000))
    print(f"--- Starting Uvicorn on 0.0.0.0:{port} ---")
    uvicorn.run(app, host="0.0.0.0", port=port)
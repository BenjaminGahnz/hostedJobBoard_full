import sqlite3
from datetime import datetime

class Database:
    def __init__(self, db_name="job_board.db"):
        """
        Initializes the database connection and creates tables if they don't exist.
        :param db_name: The name of the SQLite database file.
        """
        self.db_name = db_name
        self.conn = None
        self.cursor = None
        self._connect()
        self._create_tables()

    def _connect(self):
        """Establishes a connection to the SQLite database."""
        try:
            self.conn = sqlite3.connect(self.db_name)
            self.cursor = self.conn.cursor()
            print(f"Connected to database: {self.db_name}")
        except sqlite3.Error as e:
            print(f"Error connecting to database: {e}")
            if self.conn:
                self.conn.close()
            raise

    def _create_tables(self):
        """Creates the 'jobs' and 'apply_links' tables if they don't already exist."""
        try:
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS jobs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    description TEXT,
                    url TEXT UNIQUE NOT NULL,
                    company TEXT,
                    location TEXT,
                    source TEXT,
                    date_scraped DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            self.cursor.execute('''
                CREATE TABLE IF NOT EXISTS apply_links (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id INTEGER NOT NULL,
                    link_href TEXT NOT NULL,
                    link_title TEXT,
                    FOREIGN KEY (job_id) REFERENCES jobs(id)
                )
            ''')
            self.conn.commit()
            print("Tables 'jobs' and 'apply_links' ensured to exist.")
        except sqlite3.Error as e:
            print(f"Error creating tables: {e}")
            raise

    def insert_job(self, job_data):
        """
        Inserts a single job posting into the database.
        Handles insertion of main job details and associated apply links.
        :param job_data: A dictionary containing job details, typically from scrape_detail().
        :return: The ID of the newly inserted job, or None if insertion failed.
        """
        try:
            # Check if job already exists by URL
            self.cursor.execute("SELECT id FROM jobs WHERE url = ?", (job_data['url'],))
            existing_job = self.cursor.fetchone()
            if existing_job:
                print(f"Job with URL '{job_data['url']}' already exists (ID: {existing_job[0]}). Skipping insertion.")
                return existing_job[0]

            self.cursor.execute('''
                INSERT INTO jobs (title, description, url, company, location, source)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                job_data.get('title'),
                job_data.get('description'),
                job_data.get('url'),
                job_data.get('company'),
                job_data.get('location'),
                job_data.get('source')
            ))
            job_id = self.cursor.lastrowid
            self.conn.commit()
            print(f"Inserted job: '{job_data.get('title')}' with ID: {job_id}")

            # Insert apply links
            if 'apply_links' in job_data and job_data['apply_links']:
                for link in job_data['apply_links']:
                    self.insert_apply_link(job_id, link.get('href'), link.get('title'))
            return job_id
        except sqlite3.IntegrityError as e:
            print(f"Integrity Error: {e}. Possible duplicate URL: {job_data.get('url')}")
            return None
        except sqlite3.Error as e:
            print(f"Error inserting job: {e}")
            return None

    def insert_apply_link(self, job_id, link_href, link_title=None):
        """
        Inserts an application link for a given job.
        :param job_id: The ID of the job this link belongs to.
        :param link_href: The URL of the application link.
        :param link_title: The title or description of the link.
        """
        try:
            self.cursor.execute('''
                INSERT INTO apply_links (job_id, link_href, link_title)
                VALUES (?, ?, ?)
            ''', (job_id, link_href, link_title))
            self.conn.commit()
            print(f"  Inserted apply link for job ID {job_id}: {link_href}")
        except sqlite3.Error as e:
            print(f"Error inserting apply link for job ID {job_id}: {e}")

    def get_all_jobs(self):
        """
        Retrieves all jobs from the database, including their apply links.
        :return: A list of dictionaries, where each dictionary represents a job.
        """
        try:
            self.cursor.execute("SELECT id, title, description, url, company, location, source, date_scraped FROM jobs")
            jobs = self.cursor.fetchall()
            
            results = []
            for job in jobs:
                job_dict = {
                    "id": job[0],
                    "title": job[1],
                    "description": job[2],
                    "url": job[3],
                    "company": job[4],
                    "location": job[5],
                    "source": job[6],
                    "date_scraped": job[7],
                    "apply_links": []
                }
                
                # Get apply links for the current job
                self.cursor.execute("SELECT link_href, link_title FROM apply_links WHERE job_id = ?", (job[0],))
                apply_links = self.cursor.fetchall()
                for link in apply_links:
                    job_dict["apply_links"].append({"href": link[0], "title": link[1]})
                
                results.append(job_dict)
            return results
        except sqlite3.Error as e:
            print(f"Error retrieving jobs: {e}")
            return []

    def get_job_by_id(self, job_id):
        """
        Retrieves a single job by its ID, including its apply links.
        :param job_id: The ID of the job to retrieve.
        :return: A dictionary representing the job, or None if not found.
        """
        try:
            self.cursor.execute("SELECT id, title, description, url, company, location, source, date_scraped FROM jobs WHERE id = ?", (job_id,))
            job = self.cursor.fetchone()
            
            if job:
                job_dict = {
                    "id": job[0],
                    "title": job[1],
                    "description": job[2],
                    "url": job[3],
                    "company": job[4],
                    "location": job[5],
                    "source": job[6],
                    "date_scraped": job[7],
                    "apply_links": []
                }
                
                self.cursor.execute("SELECT link_href, link_title FROM apply_links WHERE job_id = ?", (job[0],))
                apply_links = self.cursor.fetchall()
                for link in apply_links:
                    job_dict["apply_links"].append({"href": link[0], "title": link[1]})
                
                return job_dict
            return None
        except sqlite3.Error as e:
            print(f"Error retrieving job by ID {job_id}: {e}")
            return None

    def close(self):
        """Closes the database connection."""
        if self.conn:
            self.conn.close()
            print("Database connection closed.")


import type { JobListing, FilterOptions, ActiveFilters } from '../types';

// This is the base URL for your FastAPI backend.
// It must be an absolute URL to the server where your Python API is running.
const API_BASE_URL = 'http://localhost:8000/api/v1';

// Needed for Listner
const SCRAPER_API_URL = 'http://localhost:9000';


/**
 * A robust fetch wrapper to handle JSON parsing and errors gracefully.
 * This prevents the app from crashing on malformed API responses.
 * @param url The URL to fetch.
 * @param options The standard fetch options (method, headers, body, etc.).
 * @returns The parsed JSON data.
 */
const apiFetch = async (url: string, options: RequestInit = {}) => {
  const response = await fetch(url, options);

  if (!response.ok) {
    // The response is an error. We try to get a meaningful message.
    let errorMessage = `Request failed with status: ${response.status}`;
    try {
      // Try to parse the error response as JSON (common in FastAPI)
      const errorJson = await response.json();
      errorMessage = errorJson.detail || JSON.stringify(errorJson);
    } catch (e) {
      // If parsing fails, the error is likely plain text or HTML.
      const errorText = await response.text();
      if (errorText) {
        // Show the actual text from the server, which is great for debugging.
        // Truncate to prevent huge HTML pages from breaking the UI.
        errorMessage = errorText.substring(0, 500);
      }
    }
    console.error("API Error Response:", errorMessage);
    throw new Error(errorMessage);
  }

  try {
    // The response is OK. We expect JSON, but handle cases where the body might be empty.
    const text = await response.text();
    return text ? JSON.parse(text) : {};
  } catch (e) {
    // This can happen if the server sends a 200 OK but the body is not valid JSON.
    console.error("Failed to parse successful response as JSON.", e);
    throw new Error("Received an invalid response from the server.");
  }
};

export const fetchJobs = async (
  filters: ActiveFilters,
  page: number,
  favoritesFilter: { showOnly: boolean; favoriteIds: Set<number> }
): Promise<{ jobs: JobListing[]; totalPages: number }> => {
  // Construct query parameters from the filters and pagination state.
  const params = new URLSearchParams();
  params.append('page', page.toString());
  params.append('limit', '12'); // The number of jobs per page.

  if (filters.search_query) {
    params.append('search_query', filters.search_query);
  }
  if (filters.location) {
    params.append('location', filters.location);
  }
  if (filters.company_name) {
    params.append('company_name', filters.company_name);
  }

  const url = `${API_BASE_URL}/jobs?${params.toString()}`;
  let { jobs, totalPages } = await apiFetch(url);

  // This filtering is done on the client-side after fetching.
  if (favoritesFilter.showOnly) {
    jobs = jobs.filter(job => favoritesFilter.favoriteIds.has(job.id));
  }

  return { jobs, totalPages };
};

export const fetchFilters = async (): Promise<FilterOptions> => {
  const url = `${API_BASE_URL}/jobs/filters`;
  return apiFetch(url);
};

/**
 * Triggers the local Python listener script to start the scraping process.
 * @param query The term to search for new jobs.
 * @returns A confirmation message from the server.
 */
export const startScraping = async (query: string): Promise<{ message: string }> => {
  // This now points to your new local_server.py script.
  const url = `${SCRAPER_API_URL}/scrape`;
  return apiFetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({ search_query: query }),
  });
};

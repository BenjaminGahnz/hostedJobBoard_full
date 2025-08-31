import React from 'react';
import SearchIcon from './icons/SearchIcon';

interface ScraperControlProps {
  query: string;
  onQueryChange: (value: string) => void;
  onStart: () => void;
  isScraping: boolean;
  status: { type: 'success' | 'error'; message: string } | null;
}

const ScraperControl: React.FC<ScraperControlProps> = ({
  query,
  onQueryChange,
  onStart,
  isScraping,
  status,
}) => {
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    onStart();
  };

  return (
    <div className="mb-6 bg-white p-6 rounded-lg shadow-sm border border-slate-200">
      <h2 className="text-lg font-bold text-slate-800 mb-3">Search for New Job Postings</h2>
      <p className="text-sm text-slate-500 mb-4">
        Enter a query to start a new search. This will scrape for new jobs and add them to the database.
      </p>
      <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-3">
        <input
          type="text"
          value={query}
          onChange={(e) => onQueryChange(e.target.value)}
          placeholder="e.g., Python Developer in Berlin"
          className="flex-grow w-full px-3 py-2 border border-slate-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 transition disabled:bg-slate-50"
          disabled={isScraping}
          aria-label="Search query for new postings"
        />
        <button
          type="submit"
          className="inline-flex items-center justify-center px-6 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:bg-blue-300 disabled:cursor-not-allowed transition"
          disabled={isScraping}
        >
          {isScraping ? (
            <>
              <svg className="animate-spin -ml-1 mr-3 h-5 w-5 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              Searching...
            </>
          ) : (
            <>
              <SearchIcon className="w-5 h-5 mr-2 -ml-1" />
              Start Search
            </>
          )}
        </button>
      </form>
      {status && (
        <div
          className={`mt-4 p-3 rounded-md text-sm ${
            status.type === 'success'
              ? 'bg-green-50 text-green-800 border border-green-200'
              : 'bg-red-50 text-red-800 border border-red-200'
          }`}
        >
          {status.message}
        </div>
      )}
    </div>
  );
};

export default ScraperControl;

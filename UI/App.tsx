
import React from 'react';
import JobBoard from './components/JobBoard';

const App: React.FC = () => {
  return (
    <div className="min-h-screen bg-slate-100 text-slate-800 font-sans">
      <header className="bg-white shadow-sm sticky top-0 z-20">
        <div className="container mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <h1 className="text-2xl sm:text-3xl font-bold text-slate-900 tracking-tight">
            Job Board
          </h1>
          <p className="text-slate-500 mt-1">Find your next career opportunity.</p>
        </div>
      </header>
      <main className="container mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <JobBoard />
      </main>
      <footer className="text-center py-6 text-slate-500 text-sm">
        <p>&copy; 2024 Minimalist Job Board. All rights reserved.</p>
      </footer>
    </div>
  );
};

export default App;

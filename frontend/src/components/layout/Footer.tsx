import React from 'react';
import { Sparkles, GraduationCap, Cpu, Layers } from 'lucide-react';

export const Footer: React.FC = () => {
  return (
    <footer className="bg-slate-200/80 dark:bg-black text-slate-700 dark:text-neutral-400 border-t border-slate-300/80 dark:border-neutral-800 transition-colors">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8 mb-8">
          {/* Brand & Project Info */}
          <div className="md:col-span-2 space-y-3">
            <div className="flex items-center space-x-2 text-slate-900 dark:text-white font-bold text-lg">
              <div className="w-8 h-8 rounded-lg bg-emerald-600 dark:bg-emerald-500 flex items-center justify-center text-white dark:text-black font-extrabold shadow-sm">
                <Sparkles className="w-4 h-4" />
              </div>
              <span>Travel Genie</span>
            </div>
            <p className="text-sm text-slate-600 dark:text-neutral-400 max-w-md">
              An AI-Driven System for Optimized Travel Itinerary Generation. Final-Year Academic Major Project for Artificial Intelligence & Data Science.
            </p>
            <div className="flex items-center gap-2 text-xs text-emerald-800 dark:text-emerald-400 font-mono font-semibold">
              <GraduationCap className="w-4 h-4" />
              <span>Bachelor of Engineering — AI & Data Science</span>
            </div>
          </div>

          {/* Academic Algorithms */}
          <div className="space-y-3">
            <h4 className="text-slate-900 dark:text-neutral-200 text-sm font-semibold uppercase tracking-wider flex items-center gap-1.5">
              <Cpu className="w-4 h-4 text-emerald-700 dark:text-emerald-400" />
              Algorithms
            </h4>
            <ul className="space-y-2 text-xs text-slate-600 dark:text-neutral-400 font-medium">
              <li className="hover:text-emerald-800 dark:hover:text-emerald-300 transition-colors">MCDM Recommender Scoring</li>
              <li className="hover:text-emerald-800 dark:hover:text-emerald-300 transition-colors">Geographic K-Means Spatial Clustering</li>
              <li className="hover:text-emerald-800 dark:hover:text-emerald-300 transition-colors">Google OR-Tools TSP Optimization</li>
              <li className="hover:text-emerald-800 dark:hover:text-emerald-300 transition-colors">Heuristic Temporal & Budget Pruner</li>
            </ul>
          </div>

          {/* Curated Scope */}
          <div className="space-y-3">
            <h4 className="text-slate-900 dark:text-neutral-200 text-sm font-semibold uppercase tracking-wider flex items-center gap-1.5">
              <Layers className="w-4 h-4 text-amber-700 dark:text-amber-400" />
              Curated Scope
            </h4>
            <ul className="space-y-2 text-xs text-slate-600 dark:text-neutral-400 font-medium">
              <li className="hover:text-amber-800 dark:hover:text-amber-300 transition-colors">36 Indian Destinations</li>
              <li className="hover:text-amber-800 dark:hover:text-amber-300 transition-colors">Metros, Heritage &amp; Spiritual Hubs</li>
              <li className="hover:text-amber-800 dark:hover:text-amber-300 transition-colors">Himalayas, Hill Stations &amp; Wildlife</li>
              <li className="hover:text-amber-800 dark:hover:text-amber-300 transition-colors">Coastal Retreats &amp; Andaman Islands</li>
            </ul>
          </div>
        </div>

        <div className="pt-8 border-t border-slate-300 dark:border-neutral-900 flex flex-col sm:flex-row items-center justify-between text-xs text-slate-600 dark:text-neutral-500">
          <p>© 2026 Travel Genie Academic Project. Deterministic Algorithms & Neuro-Symbolic AI.</p>
          <p className="mt-2 sm:mt-0 font-mono">Leaflet & OpenStreetMap Powered</p>
        </div>
      </div>
    </footer>
  );
};

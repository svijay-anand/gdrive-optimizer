import { useState, useEffect } from 'react';
import {
  CloudIcon,
  TrashIcon,
  DocumentDuplicateIcon,
  ClockIcon,
  ArrowPathIcon,
  CircleStackIcon
} from '@heroicons/react/24/outline';
import Dashboard from './components/Dashboard';
import FileList from './components/FileList';
import CacheStats from './components/CacheStats';

function App() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [isAuthenticated, setIsAuthenticated] = useState(false);
  const [loading, setLoading] = useState(true);

  // Check auth status on load
  useEffect(() => {
    checkAuth();
  }, []);

  const checkAuth = async () => {
    try {
      const res = await fetch('http://localhost:8000/api/auth/status');
      const data = await res.json();
      setIsAuthenticated(data.authenticated);
      setLoading(false);
    } catch (err) {
      console.error("Failed to check auth", err);
      setLoading(false);
    }
  };

  const handleConnect = async () => {
    try {
      setLoading(true);
      const res = await fetch('http://localhost:8000/api/auth/connect', { method: 'POST' });
      const data = await res.json();
      if (data.status === 'success') {
        setIsAuthenticated(true);
      }
    } catch (err) {
      alert("Failed to connect: " + err.message);
    } finally {
      setLoading(false);
    }
  };

  if (loading) {
    return <div className="min-h-screen bg-gray-900 text-white flex items-center justify-center">Loading...</div>;
  }

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-gray-900 text-white flex flex-col items-center justify-center space-y-8">
        <h1 className="text-5xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-purple-600">
          GDrive Optimizer
        </h1>
        <p className="text-gray-400 text-xl">Optimize your Google Drive storage with ease.</p>
        <button
          onClick={handleConnect}
          className="px-8 py-4 bg-blue-600 hover:bg-blue-500 rounded-lg text-xl font-semibold transition-all shadow-lg shadow-blue-500/30 flex items-center gap-2"
        >
          <CloudIcon className="w-6 h-6" />
          Connect Google Drive
        </button>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-900 text-white flex">
      {/* Sidebar */}
      <aside className="w-64 bg-gray-800 border-r border-gray-700 flex flex-col">
        <div className="p-6">
          <h1 className="text-2xl font-bold bg-clip-text text-transparent bg-gradient-to-r from-blue-400 to-purple-600">
            Optimizer
          </h1>
        </div>
        <nav className="flex-1 px-4 space-y-2">
          <NavButton
            active={activeTab === 'dashboard'}
            onClick={() => setActiveTab('dashboard')}
            icon={<ArrowPathIcon className="w-5 h-5" />}
            label="Dashboard"
          />
          <NavButton
            active={activeTab === 'large'}
            onClick={() => setActiveTab('large')}
            icon={<CloudIcon className="w-5 h-5" />}
            label="Large Files"
          />
          <NavButton
            active={activeTab === 'duplicates'}
            onClick={() => setActiveTab('duplicates')}
            icon={<DocumentDuplicateIcon className="w-5 h-5" />}
            label="Duplicates"
          />
          <NavButton
            active={activeTab === 'old'}
            onClick={() => setActiveTab('old')}
            icon={<ClockIcon className="w-5 h-5" />}
            label="Old Files"
          />
          <NavButton
            active={activeTab === 'trash'}
            onClick={() => setActiveTab('trash')}
            icon={<TrashIcon className="w-5 h-5" />}
            label="Trash Manager"
          />
          <NavButton
            active={activeTab === 'cache'}
            onClick={() => setActiveTab('cache')}
            icon={<CircleStackIcon className="w-5 h-5" />}
            label="Cache Stats"
          />
        </nav>
      </aside>

      {/* Main Content */}
      <main className="flex-1 p-8 overflow-y-auto">
        {activeTab === 'dashboard' && <Dashboard />}
        {activeTab === 'large' && <FileList type="large" />}
        {activeTab === 'duplicates' && <FileList type="duplicates" />}
        {activeTab === 'old' && <FileList type="old" />}
        {activeTab === 'trash' && <FileList type="trash" />}
        {activeTab === 'cache' && <CacheStats />}
      </main>
    </div>
  );
}

function NavButton({ active, onClick, icon, label }) {
  return (
    <button
      onClick={onClick}
      className={`w-full flex items-center gap-3 px-4 py-3 rounded-lg transition-colors ${active ? 'bg-blue-600 text-white shadow-lg shadow-blue-500/20' : 'text-gray-400 hover:bg-gray-700 hover:text-white'
        }`}
    >
      {icon}
      <span className="font-medium">{label}</span>
    </button>
  );
}

export default App;

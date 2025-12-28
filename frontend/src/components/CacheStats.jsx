import { useState, useEffect } from 'react';
import {
  CircleStackIcon,
  ArrowPathIcon,
  ClockIcon,
  DocumentTextIcon,
  CloudIcon
} from '@heroicons/react/24/outline';

export default function CacheStats() {
    const [stats, setStats] = useState(null);
    const [loading, setLoading] = useState(true);
    const [syncing, setSyncing] = useState(false);

    useEffect(() => {
        loadStats();
        // Refresh stats every 10 seconds
        const interval = setInterval(loadStats, 10000);
        return () => clearInterval(interval);
    }, []);

    const loadStats = async () => {
        try {
            const res = await fetch('http://localhost:8000/api/cache/status');
            const data = await res.json();
            setStats(data);
            setLoading(false);
        } catch (e) {
            console.error("Failed to load cache stats", e);
            setLoading(false);
        }
    };

    const triggerSync = async () => {
        setSyncing(true);
        try {
            await fetch('http://localhost:8000/api/cache/sync', { method: 'POST' });
            // Wait a bit then reload stats
            setTimeout(loadStats, 2000);
        } catch (e) {
            alert("Error triggering sync");
        } finally {
            setSyncing(false);
        }
    };

    const formatAge = (minutes) => {
        if (!minutes) return 'N/A';
        if (minutes < 1) return 'Just now';
        if (minutes < 60) return `${Math.round(minutes)} min ago`;
        const hours = Math.floor(minutes / 60);
        if (hours < 24) return `${hours} hour${hours > 1 ? 's' : ''} ago`;
        const days = Math.floor(hours / 24);
        return `${days} day${days > 1 ? 's' : ''} ago`;
    };

    if (loading) {
        return (
            <div className="text-gray-400 text-center mt-10">
                <div className="animate-pulse">Loading cache stats...</div>
            </div>
        );
    }

    const { cache, sync } = stats || {};

    return (
        <div className="space-y-6">
            <div className="flex justify-between items-center">
                <h2 className="text-2xl font-bold">Local Cache Statistics</h2>
                <button
                    onClick={triggerSync}
                    disabled={syncing || sync?.sync_in_progress}
                    className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed px-4 py-2 rounded text-white text-sm font-semibold flex items-center gap-2"
                >
                    <ArrowPathIcon className={`w-4 h-4 ${(syncing || sync?.sync_in_progress) ? 'animate-spin' : ''}`} />
                    {sync?.sync_in_progress ? 'Syncing...' : 'Sync Now'}
                </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                {/* Files in Cache */}
                <StatCard
                    icon={<CircleStackIcon className="w-8 h-8 text-blue-400" />}
                    title="Files in Cache"
                    value={(cache?.total_files || 0).toLocaleString()}
                    subtitle={`${cache?.cache_size_mb?.toFixed(2) || 0} MB`}
                />

                {/* Files in Google Drive */}
                <StatCard
                    icon={<CloudIcon className="w-8 h-8 text-purple-400" />}
                    title="Files in Google Drive"
                    value={(sync?.total_files_in_drive || 0).toLocaleString()}
                    subtitle={sync?.total_files_in_drive === cache?.total_files ? '✓ In sync' : '⚠ Out of sync'}
                />

                {/* Last Sync */}
                <StatCard
                    icon={<ClockIcon className="w-8 h-8 text-green-400" />}
                    title="Last Sync"
                    value={formatAge(sync?.last_sync_age_minutes)}
                    subtitle={sync?.background_sync_active ? '🟢 Auto-sync active' : '🔴 Auto-sync inactive'}
                />

                {/* Cache Age */}
                <StatCard
                    icon={<DocumentTextIcon className="w-8 h-8 text-amber-400" />}
                    title="Cache Age"
                    value={formatAge(cache?.oldest_cache_age_minutes)}
                    subtitle={`Newest: ${formatAge(cache?.newest_cache_age_minutes)}`}
                />
            </div>

            {/* Sync Settings */}
            <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
                <h3 className="text-xl font-semibold mb-4 flex items-center gap-2">
                    <ArrowPathIcon className="w-5 h-5 text-blue-400" />
                    Background Sync Settings
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <InfoRow
                        label="Incremental Sync Interval"
                        value={`${sync?.sync_interval_minutes || 10} minutes`}
                    />
                    <InfoRow
                        label="Full Sync Interval"
                        value={`${sync?.full_sync_interval_hours || 24} hours`}
                    />
                    <InfoRow
                        label="Status"
                        value={sync?.sync_in_progress ? 'Syncing now...' : 'Idle'}
                    />
                    <InfoRow
                        label="Background Thread"
                        value={sync?.background_sync_active ? 'Running' : 'Stopped'}
                    />
                    <InfoRow
                        label="Last Incremental Sync"
                        value={sync?.last_sync_time ? new Date(sync.last_sync_time * 1000).toLocaleString() : 'Never'}
                    />
                    <InfoRow
                        label="Last Full Sync"
                        value={sync?.last_full_sync_time ? new Date(sync.last_full_sync_time * 1000).toLocaleString() : 'Never'}
                    />
                    <InfoRow
                        label="Incremental Syncs Count"
                        value={sync?.incremental_syncs_count || 0}
                    />
                </div>
            </div>

            {/* Database Info */}
            <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
                <h3 className="text-xl font-semibold mb-4 flex items-center gap-2">
                    <CircleStackIcon className="w-5 h-5 text-purple-400" />
                    SQLite Database Details
                </h3>
                <div className="space-y-2 text-sm text-gray-300">
                    <InfoRow label="Location" value="/tmp/gdrive-optimizer-cache/metadata.db" />
                    <InfoRow label="Type" value="SQLite with WAL mode" />
                    <InfoRow label="Features" value="Concurrent reads/writes, automatic indexing" />
                    <InfoRow label="TTL" value="Refreshed every 10 minutes" />
                </div>
            </div>

            {/* Performance Notice */}
            <div className="bg-blue-900/20 border border-blue-700/50 rounded-lg p-4 space-y-2">
                <p className="text-sm text-blue-200">
                    <strong>💡 Performance:</strong> All file queries (Large Files, Duplicates, Old Files)
                    read from the local SQLite cache, providing instant results without calling
                    Google Drive API.
                </p>
                <p className="text-sm text-green-200">
                    <strong>⚡ Differential Sync:</strong> After the initial full sync, only modified files
                    are fetched every 10 minutes. Full sync runs every 24 hours. This dramatically reduces
                    API calls and sync time!
                </p>
            </div>
        </div>
    );
}

function StatCard({ icon, title, value, subtitle }) {
    return (
        <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <div className="flex items-start gap-4">
                <div className="p-3 bg-gray-700 rounded-lg">
                    {icon}
                </div>
                <div className="flex-1">
                    <p className="text-sm text-gray-400 mb-1">{title}</p>
                    <p className="text-2xl font-bold text-white mb-1">{value}</p>
                    <p className="text-xs text-gray-500">{subtitle}</p>
                </div>
            </div>
        </div>
    );
}

function InfoRow({ label, value }) {
    return (
        <div className="flex justify-between items-center py-2 border-b border-gray-700 last:border-0">
            <span className="text-gray-400 text-sm">{label}</span>
            <span className="text-white font-medium text-sm">{value}</span>
        </div>
    );
}

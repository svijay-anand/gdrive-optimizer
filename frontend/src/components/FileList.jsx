import { useState, useEffect } from 'react';
import { TrashIcon, EyeIcon } from '@heroicons/react/24/outline';

export default function FileList({ type }) {
    const [files, setFiles] = useState([]);
    const [loading, setLoading] = useState(true);
    const [loadingMore, setLoadingMore] = useState(false);
    const [selected, setSelected] = useState(new Set());

    // Pagination state
    const [currentPage, setCurrentPage] = useState(1);
    const [hasMore, setHasMore] = useState(false);
    const [totalCount, setTotalCount] = useState(0);
    const [filesScanned, setFilesScanned] = useState(0);

    // Old files filter
    const [oldFilesMonths, setOldFilesMonths] = useState(6);

    useEffect(() => {
        loadFiles(1, true);
        setSelected(new Set()); // clear selection on tab change
    }, [type, oldFilesMonths]);

    const loadFiles = async (page = 1, reset = false) => {
        if (reset) {
            setLoading(true);
            setFiles([]);
            setCurrentPage(1);
        } else {
            setLoadingMore(true);
        }

        let endpoint = "";
        if (type === 'large') endpoint = "/api/files/large";
        if (type === 'duplicates') endpoint = `/api/files/duplicates?page=${page}&page_size=50`;
        if (type === 'old') endpoint = `/api/files/old?months=${oldFilesMonths}`;
        if (type === 'trash') endpoint = "/api/files/large?limit_mb=1";

        try {
            const res = await fetch(`http://localhost:8000${endpoint}`);
            const data = await res.json();

            // Handle paginated duplicates response
            if (type === 'duplicates' && data.duplicates) {
                if (reset) {
                    setFiles(data.duplicates);
                } else {
                    setFiles(prev => [...prev, ...data.duplicates]);
                }
                setHasMore(data.has_more);
                setTotalCount(data.total);
                setFilesScanned(data.files_scanned);
                setCurrentPage(page);
            } else {
                setFiles(data);
            }
        } catch (e) {
            console.error(e);
        } finally {
            setLoading(false);
            setLoadingMore(false);
        }
    };

    const loadMore = () => {
        loadFiles(currentPage + 1, false);
    };

    const toggleSelect = (id) => {
        const newSelected = new Set(selected);
        if (newSelected.has(id)) newSelected.delete(id);
        else newSelected.add(id);
        setSelected(newSelected);
    };

    const toggleGroupSelect = (groupFiles) => {
        const newSelected = new Set(selected);
        const groupFileIds = groupFiles.map(f => f.id);

        // Check if all files in group are already selected
        const allSelected = groupFileIds.every(id => newSelected.has(id));

        if (allSelected) {
            // Deselect all files in group
            groupFileIds.forEach(id => newSelected.delete(id));
        } else {
            // Select all files in group
            groupFileIds.forEach(id => newSelected.add(id));
        }

        setSelected(newSelected);
    };

    const handleTrash = async () => {
        if (selected.size === 0) return;
        if (!confirm(`Move ${selected.size} items to trash?`)) return;

        try {
            const res = await fetch('http://localhost:8000/api/files/trash', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(Array.from(selected))
            });
            const results = await res.json();

            // Check for errors
            const errors = results.filter(r => r.status === 'error');
            const succeeded = results.filter(r => r.status === 'trashed');

            if (errors.length > 0) {
                const errorMsg = errors.map(e =>
                    `File ID ${e.id.substring(0, 8)}...: ${e.error?.includes('permission') ? 'Permission denied' : 'Error'}`
                ).join('\n');
                alert(`⚠️ ${succeeded.length} file(s) moved to trash.\n\n${errors.length} file(s) failed:\n${errorMsg}\n\nYou may not have permission to delete shared files.`);
            } else {
                alert(`✓ Successfully moved ${succeeded.length} file(s) to trash`);
            }

            await loadFiles(1, true); // Force reset and reload from cache
            setSelected(new Set());
        } catch (e) {
            alert("Error moving to trash: " + e.message);
        }
    };

    const handleEmptyTrash = async () => {
        if (!confirm("Permanently delete everything in trash? This cannot be undone.")) return;
        try {
            await fetch('http://localhost:8000/api/trash/empty', { method: 'POST' });
            alert("Trash emptied!");
        } catch (e) {
            alert("Error emptying trash");
        }
    }

    if (loading) return (
        <div className="text-gray-400 text-center mt-10">
            <div className="animate-pulse">Scanning Drive...</div>
            {type === 'duplicates' && <div className="text-sm text-gray-500 mt-2">This may take a moment for large drives</div>}
        </div>
    );

    // Handle Duplicates (nested structure) vs Flat List
    const isDuplicates = type === 'duplicates';

    const FileCard = ({ file }) => (
        <div
            className={`bg-gray-800 rounded-lg p-3 border cursor-pointer transition-all hover:shadow-lg ${selected.has(file.id) ? 'border-blue-500 ring-1 ring-blue-500' : 'border-gray-700 hover:border-gray-600'}`}
            onClick={() => toggleSelect(file.id)}
        >
            <div className="aspect-video bg-gray-900 rounded mb-3 flex items-center justify-center overflow-hidden">
                {file.hasThumbnail ? (
                    <img src={file.thumbnailLink} alt={file.name} className="object-cover w-full h-full" referrerPolicy="no-referrer" />
                ) : (
                    <span className="text-gray-600 text-4xl uppercase">{file.mimeType?.split('/').pop() || 'FILE'}</span>
                )}
            </div>
            <div className="flex justify-between items-start">
                <div className="min-w-0">
                    <p className="font-medium truncate text-white text-sm" title={file.name}>{file.name}</p>
                    <p className="text-xs text-gray-400">{(parseInt(file.size) / 1024 / 1024).toFixed(1)} MB</p>
                </div>
                {file.webViewLink && (
                    <a href={file.webViewLink} target="_blank" rel="noreferrer" className="text-blue-400 hover:text-blue-300" onClick={e => e.stopPropagation()}>
                        <EyeIcon className="w-4 h-4" />
                    </a>
                )}
            </div>
        </div>
    );

    return (
        <div className="space-y-4">
            <div className="flex justify-between items-center">
                <div className="flex items-center gap-4">
                    <div>
                        <h2 className="text-2xl font-bold capitalize">{type} Files</h2>
                        {isDuplicates && filesScanned > 0 && (
                            <p className="text-sm text-gray-400 mt-1">
                                Scanned {filesScanned.toLocaleString()} files · Found {totalCount} duplicate groups
                                {files.length < totalCount && ` · Showing ${files.length} of ${totalCount}`}
                            </p>
                        )}
                    </div>
                    {type === 'old' && (
                        <div className="flex items-center gap-2">
                            <label className="text-sm text-gray-400">Not viewed in:</label>
                            <select
                                value={oldFilesMonths}
                                onChange={(e) => setOldFilesMonths(parseInt(e.target.value))}
                                className="bg-gray-700 border border-gray-600 text-white px-3 py-1.5 rounded text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
                            >
                                <option value="1">1 month</option>
                                <option value="3">3 months</option>
                                <option value="6">6 months</option>
                                <option value="12">12 months</option>
                                <option value="24">24 months</option>
                            </select>
                        </div>
                    )}
                </div>
                <div className="space-x-2">
                    {type === 'trash' ? (
                        <button
                            onClick={handleEmptyTrash}
                            className="bg-red-600 hover:bg-red-700 px-4 py-2 rounded text-white text-sm font-semibold"
                        >
                            Empty Trash Now
                        </button>
                    ) : (
                        <button
                            onClick={handleTrash}
                            disabled={selected.size === 0}
                            className="bg-red-600 hover:bg-red-700 disabled:opacity-50 disabled:cursor-not-allowed px-4 py-2 rounded text-white text-sm font-semibold"
                        >
                            Move Selected to Trash ({selected.size})
                        </button>
                    )}
                </div>
            </div>

            {/* Render duplicates as grouped sections */}
            {isDuplicates ? (
                <div className="space-y-6">
                    {files.map((group, index) => {
                        const groupFileIds = group.files.map(f => f.id);
                        const allSelected = groupFileIds.every(id => selected.has(id));
                        const someSelected = groupFileIds.some(id => selected.has(id)) && !allSelected;

                        return (
                            <div key={group.checksum || index} className="bg-gray-850 rounded-lg p-4 border border-gray-700">
                                <div className="flex items-center justify-between mb-3">
                                    <div className="flex items-center gap-3">
                                        <h3 className="text-lg font-semibold text-blue-400">
                                            Duplicate Group {index + 1} · {group.count} copies
                                        </h3>
                                        <button
                                            onClick={() => toggleGroupSelect(group.files)}
                                            className={`px-3 py-1 rounded text-xs font-semibold transition-colors ${
                                                allSelected
                                                    ? 'bg-blue-600 hover:bg-blue-700 text-white'
                                                    : someSelected
                                                        ? 'bg-blue-600/50 hover:bg-blue-600 text-white'
                                                        : 'bg-gray-700 hover:bg-gray-600 text-gray-300'
                                            }`}
                                        >
                                            {allSelected ? '✓ All Selected' : someSelected ? `${groupFileIds.filter(id => selected.has(id)).length} Selected` : 'Select All'}
                                        </button>
                                    </div>
                                    <span className="text-xs text-gray-500 font-mono">{group.checksum?.substring(0, 12)}...</span>
                                </div>
                                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                                    {group.files.map(file => <FileCard key={file.id} file={file} />)}
                                </div>
                            </div>
                        );
                    })}
                </div>
            ) : (
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
                    {files.map(file => <FileCard key={file.id} file={file} />)}
                </div>
            )}

            {files.length === 0 && <div className="text-gray-500 text-center py-20">No files found.</div>}

            {/* Load More Button */}
            {hasMore && (
                <div className="flex justify-center pt-6">
                    <button
                        onClick={loadMore}
                        disabled={loadingMore}
                        className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 px-6 py-3 rounded-lg text-white font-semibold transition-all"
                    >
                        {loadingMore ? (
                            <span className="flex items-center gap-2">
                                <div className="w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin"></div>
                                Loading...
                            </span>
                        ) : (
                            `Load More (${totalCount - files.length} remaining)`
                        )}
                    </button>
                </div>
            )}
        </div>
    );
}

import { useState, useEffect } from 'react';

export default function Dashboard() {
    const [userInfo, setUserInfo] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        fetch('http://localhost:8000/api/auth/status')
            .then(res => res.json())
            .then(data => {
                if (data.user) setUserInfo(data.user);
                setLoading(false);
            })
            .catch(err => setLoading(false));
    }, []);

    if (loading) return <div className="text-gray-400">Loading stats...</div>;

    const storage = userInfo?.storageQuota || { limit: 1, usage: 0 };
    const usageGB = (storage.usage / 1024 / 1024 / 1024).toFixed(2);
    const limitGB = (storage.limit / 1024 / 1024 / 1024).toFixed(0);
    const percent = Math.round((storage.usage / storage.limit) * 100) || 0;

    return (
        <div className="space-y-6">
            <h2 className="text-3xl font-bold">Dashboard</h2>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                {/* Storage Card */}
                <div className="bg-gray-800 p-6 rounded-xl border border-gray-700 shadow-lg">
                    <h3 className="text-gray-400 font-medium mb-2">Storage Used</h3>
                    <div className="text-4xl font-bold text-white mb-4">{usageGB} <span className="text-xl text-gray-500">/ {limitGB} GB</span></div>
                    <div className="w-full bg-gray-700 rounded-full h-3">
                        <div
                            className="bg-blue-500 h-3 rounded-full transition-all duration-1000"
                            style={{ width: `${percent}%` }}
                        ></div>
                    </div>
                    <div className="mt-2 text-right text-gray-400 text-sm">{percent}% used</div>
                </div>

                {/* Quick Actions (Mockups for now) */}
                <div className="bg-gray-800 p-6 rounded-xl border border-gray-700 shadow-lg">
                    <h3 className="text-gray-400 font-medium mb-2">Trash</h3>
                    <div className="text-4xl font-bold text-white mb-2">Action</div>
                    <p className="text-gray-400 text-sm">Review your trash before emptying it.</p>
                </div>
            </div>
        </div>
    );
}

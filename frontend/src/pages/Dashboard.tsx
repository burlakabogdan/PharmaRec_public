import { useState, useEffect } from 'react'
import { Database, FileText, CheckCircle, AlertTriangle, Zap, Activity, Clock, DollarSign } from 'lucide-react'
import { api, type DashboardStats, type ExecutionLog } from '../api/client'
import { RecommendationResultView } from '../components/RecommendationResultView'
import { Eye } from 'lucide-react'

export function Dashboard() {
    const [stats, setStats] = useState<DashboardStats | null>(null);
    const [selectedLog, setSelectedLog] = useState<ExecutionLog | null>(null);
    const [isModalOpen, setIsModalOpen] = useState(false);

    useEffect(() => {
        api.getDashboardStats().then(setStats).catch(console.error);
    }, []);

    const handleViewResult = (log: ExecutionLog) => {
        setSelectedLog(log);
        setIsModalOpen(true);
    };

    const formatValue = (val: number | undefined) => val !== undefined ? val.toLocaleString() : "...";

    return (
        <div className="space-y-6">
            <header className="mb-8">
                <h1 className="text-3xl font-bold text-gray-900">Dashboard</h1>
                <p className="text-gray-500 mt-2">Overview of knowledge graph status.</p>
            </header>

            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
                <StatCard title="Total Drugs" value={formatValue(stats?.total_drugs)} icon={Database} color="bg-blue-500" />
                <StatCard title="Total Labs" value={formatValue(stats?.total_labs)} icon={CheckCircle} color="bg-green-500" />
                <StatCard title="Pending Reviews" value={formatValue(stats?.pending_reviews)} icon={AlertTriangle} color="bg-orange-500" />
                <StatCard title="Documents Ingested" value={formatValue(stats?.documents_ingested)} icon={FileText} color="bg-purple-500" />
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mt-8">
                <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100 lg:col-span-2">
                    <div className="flex items-center justify-between mb-6">
                        <h3 className="font-semibold text-gray-800 flex items-center gap-2">
                            <Activity size={18} className="text-blue-500" />
                            Recent Activity
                        </h3>
                        <span className="text-xs text-gray-400">Latest 5 operations</span>
                    </div>

                    <div className="space-y-4">
                        {stats?.recent_activity && stats.recent_activity.length > 0 ? (
                            stats.recent_activity.map((log) => (
                                <ActivityItem
                                    key={log.id}
                                    log={log}
                                    onView={() => handleViewResult(log)}
                                />
                            ))
                        ) : (
                            <p className="text-sm text-gray-400 text-center py-8 italic">No recent activity found</p>
                        )}
                    </div>
                </div>
            </div>

            <RecommendationResultView
                isOpen={isModalOpen}
                onClose={() => setIsModalOpen(false)}
                results={selectedLog?.response_data}
                title={selectedLog?.operation || "Recommendation Result"}
            />
        </div>
    )
}

function ActivityItem({ log, onView }: { log: ExecutionLog, onView: () => void }) {
    const hasResult = !!log.response_data;

    return (
        <div className="flex items-center justify-between p-3 rounded-lg hover:bg-gray-50 transition-colors border border-transparent hover:border-gray-100 group">
            <div className="flex items-center space-x-4">
                <div className={`p-2 rounded-full ${log.endpoint?.includes('recommend') ? 'bg-purple-100 text-purple-600' : 'bg-blue-100 text-blue-600'}`}>
                    <Zap size={16} />
                </div>
                <div>
                    <div className="flex items-center gap-2">
                        <p className="text-sm font-medium text-gray-900 capitalize">
                            {log.operation || log.endpoint?.replace('/api/v1', '') || 'Operation'}
                        </p>
                        {hasResult && (
                            <button
                                onClick={(e) => {
                                    e.stopPropagation();
                                    onView();
                                }}
                                className="bg-blue-100 text-blue-700 p-1 rounded-md hover:bg-blue-200 flex items-center gap-1 text-[10px] font-bold uppercase tracking-wider px-1.5"
                                title="View Result"
                            >
                                <Eye size={10} />
                                View Result
                            </button>
                        )}
                    </div>
                    <div className="flex items-center gap-3 mt-1">
                        <span className="text-xs text-gray-400 flex items-center gap-1">
                            <Clock size={12} />
                            {new Date(log.created_at).toLocaleString()}
                        </span>
                        <span className="text-xs text-gray-500 font-mono bg-gray-100 px-1.5 py-0.5 rounded">
                            {log.model_used}
                        </span>
                    </div>
                </div>
            </div>
            <div className="text-right">
                <p className="text-xs font-semibold text-gray-700">{log.execution_time_ms}ms</p>
                {log.cost_usd && (
                    <p className="text-[10px] text-green-600 flex items-center justify-end gap-0.5">
                        <DollarSign size={10} />
                        {log.cost_usd.toFixed(4)}
                    </p>
                )}
            </div>
        </div>
    )
}

function StatCard({ title, value, icon: Icon, color }: any) {
    return (
        <div className="bg-white p-6 rounded-xl shadow-sm border border-gray-100 flex items-center space-x-4 transition-transform hover:-translate-y-1 duration-200">
            <div className={`${color} p-4 rounded-lg text-white shadow-lg shadow-opacity-20`}>
                <Icon size={24} />
            </div>
            <div>
                <p className="text-sm text-gray-500 font-medium">{title}</p>
                <p className="text-2xl font-bold text-gray-900">{value}</p>
            </div>
        </div>
    )
}

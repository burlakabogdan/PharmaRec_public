import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api, type ClearDataResponse } from '../api/client'
import { ShieldAlert, RefreshCw, Database, AlertCircle, CheckCircle2, Info } from 'lucide-react'

export function AdminClearData() {
    const [confirmMode, setConfirmMode] = useState<'graph' | 'full' | null>(null)
    const [lastResponse, setLastResponse] = useState<ClearDataResponse | null>(null)

    const clearMutation = useMutation({
        mutationFn: (mode: 'graph' | 'full') => api.clearData(mode),
        onSuccess: (data) => {
            setLastResponse(data)
            setConfirmMode(null)
        },
        onError: (error: any) => {
            console.error('Failed to clear data:', error)
            setConfirmMode(null)
            // Error handling could be improved with a toast or similar
        }
    })

    const handleClearRequest = (mode: 'graph' | 'full') => {
        setConfirmMode(mode)
        setLastResponse(null)
    }

    const confirmClear = () => {
        if (confirmMode) {
            clearMutation.mutate(confirmMode)
        }
    }

    return (
        <div className="space-y-6">
            <header>
                <h1 className="text-3xl font-bold text-gray-900">Admin: Clear Data</h1>
                <p className="text-gray-500 mt-2">Manage system data and reset knowledge graph or full database.</p>
            </header>

            {/* Warning Banner */}
            <div className="bg-amber-50 border border-amber-200 rounded-xl p-4 flex gap-4">
                <div className="bg-amber-100 p-2 rounded-lg text-amber-600 h-fit">
                    <ShieldAlert size={24} />
                </div>
                <div className="text-sm text-amber-800">
                    <p className="font-semibold mb-1">Destructive Actions</p>
                    <p>These actions will permanently delete data from the database. This cannot be undone. Always ensure you have a backup if necessary.</p>
                </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Knowledge Graph Card */}
                <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 flex flex-col hover:shadow-md transition-shadow group">
                    <div className="bg-indigo-50 w-12 h-12 rounded-xl flex items-center justify-center text-indigo-600 mb-4 group-hover:scale-110 transition-transform">
                        <Database size={24} />
                    </div>
                    <h3 className="text-xl font-bold text-gray-900 mb-2">Clear Knowledge Graph</h3>
                    <p className="text-gray-500 text-sm mb-6 flex-grow">
                        Deletes extracted facts, relations, and the entire Knowledge Graph.
                        Keeps source articles and raw texts intact, allowing for re-ingestion.
                    </p>
                    <button
                        onClick={() => handleClearRequest('graph')}
                        className="bg-indigo-600 hover:bg-indigo-700 text-white font-medium py-2 px-4 rounded-lg transition-colors flex items-center gap-2 justify-center"
                    >
                        <RefreshCw size={18} />
                        Clear Graph Data
                    </button>
                    <div className="mt-4 text-[10px] text-gray-400 uppercase tracking-widest font-semibold">
                        Impacts: medical_facts, graph_structure
                    </div>
                </div>

                {/* Full Reset Card */}
                <div className="bg-white rounded-2xl shadow-sm border border-gray-100 p-6 flex flex-col hover:shadow-md transition-shadow group">
                    <div className="bg-red-50 w-12 h-12 rounded-xl flex items-center justify-center text-red-600 mb-4 group-hover:scale-110 transition-transform">
                        <ShieldAlert size={24} />
                    </div>
                    <h3 className="text-xl font-bold text-gray-900 mb-2">Full Database Reset</h3>
                    <p className="text-gray-500 text-sm mb-6 flex-grow">
                        Wipes everything including source articles, raw texts, drug catalogs, lab indicators, and the Knowledge Graph.
                        The system will return to an empty state.
                    </p>
                    <button
                        onClick={() => handleClearRequest('full')}
                        className="bg-red-600 hover:bg-red-700 text-white font-medium py-2 px-4 rounded-lg transition-colors flex items-center gap-2 justify-center"
                    >
                        <ShieldAlert size={18} />
                        Full Reset
                    </button>
                    <div className="mt-4 text-[10px] text-gray-400 uppercase tracking-widest font-semibold">
                        Impacts: all tables
                    </div>
                </div>
            </div>

            {/* Results Display */}
            {lastResponse && (
                <div className="bg-white rounded-2xl shadow-sm border border-gray-100 overflow-hidden animate-fade-in">
                    <div className="bg-emerald-50 px-6 py-4 flex items-center gap-3 text-emerald-800 border-b border-emerald-100">
                        <CheckCircle2 size={20} />
                        <span className="font-semibold">{lastResponse.message}</span>
                    </div>
                    <div className="p-6">
                        <h4 className="text-sm font-semibold text-gray-900 mb-4 flex items-center gap-2">
                            <Info size={16} /> Row Counts Before/After
                        </h4>
                        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-4">
                            {Object.entries(lastResponse.counts_before).map(([table, before]) => {
                                const after = lastResponse.counts_after[table]
                                const deleted = (before || 0) - (after || 0)
                                if (before === 0 && after === 0) return null
                                return (
                                    <div key={table} className="bg-gray-50 rounded-xl p-3 border border-gray-100">
                                        <div className="text-[10px] text-gray-400 uppercase font-bold mb-1 truncate" title={table}>{table}</div>
                                        <div className="flex items-center justify-between">
                                            <span className="text-lg font-bold text-gray-900">{after}</span>
                                            {deleted > 0 && <span className="text-[10px] bg-red-100 text-red-600 px-1.5 py-0.5 rounded">-{deleted}</span>}
                                        </div>
                                        <div className="text-[10px] text-gray-500 mt-1">Initially: {before}</div>
                                    </div>
                                )
                            })}
                        </div>
                    </div>
                </div>
            )}

            {/* Confirmation Modal */}
            {confirmMode && (
                <div className="fixed inset-0 bg-slate-900/60 backdrop-blur-sm flex items-center justify-center z-50 p-4">
                    <div className="bg-white p-8 rounded-2xl shadow-2xl max-w-md w-full animate-scale-in">
                        <div className="bg-red-50 w-16 h-16 rounded-2xl flex items-center justify-center text-red-600 mx-auto mb-6">
                            <AlertCircle size={32} />
                        </div>
                        <h3 className="text-2xl font-bold text-gray-900 text-center mb-2">Are you sure?</h3>
                        <p className="text-gray-500 text-center mb-8">
                            You are about to perform a <span className="font-bold text-red-600">{confirmMode.toUpperCase()}</span> clear operations.
                            This will permanently delete records from the database.
                        </p>

                        <div className="flex gap-4">
                            <button
                                onClick={() => setConfirmMode(null)}
                                className="flex-1 py-3 px-4 text-gray-600 font-medium hover:bg-gray-50 rounded-xl transition-colors border border-gray-200"
                            >
                                Cancel
                            </button>
                            <button
                                onClick={confirmClear}
                                disabled={clearMutation.isPending}
                                className="flex-1 py-3 px-4 bg-red-600 hover:bg-red-700 text-white font-bold rounded-xl shadow-lg shadow-red-500/30 transition-all disabled:opacity-50"
                            >
                                {clearMutation.isPending ? 'Processing...' : 'Yes, Clear Data'}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}

import { X, FileText, Beaker, AlertTriangle } from 'lucide-react'

interface RecommendationResultViewProps {
    isOpen: boolean;
    onClose: () => void;
    results: any;
    title?: string;
}

export function RecommendationResultView({ isOpen, onClose, results, title = "Recommendation Result" }: RecommendationResultViewProps) {
    if (!isOpen) return null;

    return (
        <div className="fixed inset-0 z-50 overflow-y-auto" aria-labelledby="modal-title" role="dialog" aria-modal="true">
            <div className="flex items-end justify-center min-h-screen pt-4 px-4 pb-20 text-center sm:block sm:p-0">
                <div className="fixed inset-0 bg-gray-500 bg-opacity-75 transition-opacity" aria-hidden="true" onClick={onClose}></div>

                <span className="hidden sm:inline-block sm:align-middle sm:h-screen" aria-hidden="true">&#8203;</span>

                <div className="relative z-10 inline-block align-bottom bg-white rounded-lg text-left overflow-hidden shadow-xl transform transition-all sm:my-8 sm:align-middle sm:max-w-4xl sm:w-full border border-gray-200">
                    <div className="bg-white px-6 py-4 border-b border-gray-100 flex items-center justify-between sticky top-0 z-10">
                        <h3 className="text-xl font-bold text-gray-900">{title}</h3>
                        <button onClick={onClose} className="text-gray-400 hover:text-gray-500 p-2">
                            <X size={20} />
                        </button>
                    </div>

                    <div className="bg-white px-6 py-6 max-h-[70vh] overflow-y-auto" style={{ backgroundColor: 'white' }}>
                        {!results ? (
                            <div className="text-center py-12 text-gray-400">
                                <Beaker size={48} className="mx-auto mb-4 opacity-20" />
                                <p>No result data available</p>
                            </div>
                        ) : (
                            <div className="space-y-8">
                                {/* Candidates */}
                                <div>
                                    <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
                                        <span className="bg-green-100 text-green-700 p-1 rounded px-2">Recommended Candidates</span>
                                    </h2>
                                    {results.candidate_drugs?.length > 0 ? (
                                        <div className="space-y-4">
                                            {results.candidate_drugs.map((drug: any, i: number) => (
                                                <div key={i} className="bg-white p-6 rounded-xl shadow-sm border border-l-4 border-l-green-500 border-gray-100">
                                                    <div className="flex items-start justify-between mb-4">
                                                        <div>
                                                            <h3 className="text-xl font-bold text-gray-900">{drug.drug || drug}</h3>
                                                            <p className="text-sm text-gray-500 mt-1">Recommendation Score: {(drug.score || 0).toFixed(2)}</p>
                                                        </div>
                                                    </div>

                                                    <div className="space-y-4 mt-4">
                                                        {drug.supporting_facts?.length > 0 && (
                                                            <div>
                                                                <h4 className="text-sm font-semibold text-gray-700 mb-2 px-2 py-0.5 rounded text-xs bg-blue-100 text-blue-700 inline-block">
                                                                    Why recommended
                                                                </h4>
                                                                <div className="space-y-2">
                                                                    {drug.supporting_facts.map((fact: any, idx: number) => (
                                                                        <div key={idx} className="bg-blue-50 p-3 rounded-lg border border-blue-100 text-sm">
                                                                            <div className="flex gap-2 items-start">
                                                                                <FileText size={14} className="text-blue-500 mt-0.5 shrink-0" />
                                                                                <div className="flex-1">
                                                                                    <p className="text-gray-800 font-medium">
                                                                                        {fact.source} <span className="text-slate-400">→</span> {fact.target}
                                                                                    </p>
                                                                                    <p className="text-xs text-slate-500 uppercase font-semibold mt-1 bg-slate-100 inline-block px-1.5 py-0.5 rounded">
                                                                                        {fact.relation}
                                                                                    </p>
                                                                                    {fact.quote && (
                                                                                        <blockquote className="text-gray-600 italic border-l-2 border-blue-200 pl-3 my-2 text-xs">
                                                                                            "{fact.quote}"
                                                                                        </blockquote>
                                                                                    )}
                                                                                </div>
                                                                            </div>
                                                                        </div>
                                                                    ))}
                                                                </div>
                                                            </div>
                                                        )}

                                                        {drug.lab_gating?.evidence?.length > 0 && (
                                                            <div>
                                                                <h4 className="text-sm font-semibold text-gray-700 mb-2 px-2 py-0.5 rounded text-xs bg-purple-100 text-purple-700 inline-block">
                                                                    Lab-based evidence (Δ: {drug.lab_gating.delta.toFixed(2)})
                                                                </h4>
                                                                <div className="space-y-2">
                                                                    {drug.lab_gating.evidence.map((ev: any, idx: number) => (
                                                                        <div key={idx} className={`p-3 rounded-lg border text-sm ${ev.delta > 0 ? 'bg-green-50 border-green-100' : 'bg-orange-50 border-orange-100'}`}>
                                                                            <div className="flex gap-2 items-start">
                                                                                <Beaker size={14} className={ev.delta > 0 ? 'text-green-500' : 'text-orange-500'} />
                                                                                <div className="flex-1">
                                                                                    <p className="text-gray-800 font-medium">
                                                                                        {ev.source} <span className="text-slate-400">→</span> {ev.target}
                                                                                    </p>
                                                                                    <p className="text-xs text-gray-600 mt-1">
                                                                                        Lab: {ev.lab_key} ({ev.lab_classification})
                                                                                        {ev.is_critical && <span className="ml-1 text-red-600 font-semibold">CRITICAL</span>}
                                                                                    </p>
                                                                                    <p className="text-xs text-slate-500 uppercase font-semibold mt-1 bg-slate-100 inline-block px-1.5 py-0.5 rounded">
                                                                                        {ev.relation} (Impact: {ev.delta > 0 ? '+' : ''}{ev.delta.toFixed(2)})
                                                                                    </p>
                                                                                </div>
                                                                            </div>
                                                                        </div>
                                                                    ))}
                                                                </div>
                                                            </div>
                                                        )}

                                                        {drug.contraindications?.length > 0 && (
                                                            <div>
                                                                <h4 className="text-sm font-semibold text-gray-700 mb-2 px-2 py-0.5 rounded text-xs bg-red-100 text-red-700 inline-flex items-center gap-1">
                                                                    <AlertTriangle size={12} /> Contraindications
                                                                </h4>
                                                                <div className="space-y-2">
                                                                    {drug.contraindications.map((contra: any, idx: number) => (
                                                                        <div key={idx} className="bg-red-50 p-3 rounded-lg border border-red-100 text-sm">
                                                                            <div className="flex gap-2 items-start">
                                                                                <AlertTriangle size={14} className="text-red-500 mt-0.5 shrink-0" />
                                                                                <div className="flex-1">
                                                                                    <p className="text-red-900 font-medium">
                                                                                        {contra.source} <span className="text-red-300">→</span> {contra.target}
                                                                                    </p>
                                                                                    <p className="text-xs text-red-500 uppercase font-semibold mt-1 bg-red-100 inline-block px-1.5 py-0.5 rounded">
                                                                                        {contra.relation}
                                                                                    </p>
                                                                                    {contra.quote && (
                                                                                        <blockquote className="text-red-800 italic border-l-2 border-red-200 pl-3 my-2 text-xs">
                                                                                            "{contra.quote}"
                                                                                        </blockquote>
                                                                                    )}
                                                                                </div>
                                                                            </div>
                                                                        </div>
                                                                    ))}
                                                                </div>
                                                            </div>
                                                        )}
                                                    </div>
                                                </div>
                                            ))}
                                        </div>
                                    ) : (
                                        <div className="p-4 bg-yellow-50 text-yellow-800 rounded-lg">No candidates found based on current evidence.</div>
                                    )}
                                </div>

                                {/* Summary sections from root results if present */}
                                {(results.supporting_facts?.length > 0 || results.contraindications?.length > 0) && (
                                    <div className="pt-6 border-t border-gray-100">
                                        <h3 className="text-lg font-bold text-gray-900 mb-4">Supporting Evidence Summary</h3>
                                        <div className="grid grid-cols-1 gap-4">
                                            {results.supporting_facts?.map((fact: any, i: number) => (
                                                <div key={i} className="bg-white p-4 rounded-lg border border-gray-100 shadow-sm text-sm">
                                                    <div className="flex gap-2 items-start">
                                                        <FileText size={16} className="text-blue-500 mt-0.5 shrink-0" />
                                                        <div>
                                                            <p className="text-gray-800 font-medium">
                                                                {fact.source} <span className="text-slate-400">→</span> {fact.target}
                                                            </p>
                                                            <p className="text-xs text-slate-500 uppercase font-semibold mt-1 mb-2 bg-slate-100 inline-block px-1.5 py-0.5 rounded">
                                                                {fact.relation}
                                                            </p>
                                                            <blockquote className="text-gray-600 italic border-l-2 border-gray-200 pl-3 my-2">
                                                                "{fact.original_quote || fact.quote}"
                                                            </blockquote>
                                                        </div>
                                                    </div>
                                                </div>
                                            ))}
                                        </div>
                                    </div>
                                )}
                            </div>
                        )}
                    </div>

                    <div className="bg-gray-50 px-6 py-4 flex justify-end">
                        <button
                            type="button"
                            className="bg-white border border-gray-300 rounded-lg px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                            onClick={onClose}
                        >
                            Close
                        </button>
                    </div>
                </div>
            </div>
        </div>
    );
}

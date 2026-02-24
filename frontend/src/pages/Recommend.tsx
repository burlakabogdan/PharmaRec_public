import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Beaker, Plus, X, Search, FileText, AlertTriangle } from 'lucide-react'
import { SearchableSelect } from '../components/SearchableSelect'
import { DocumentSelectionModal } from '../components/DocumentSelectionModal'

export function RecommendPage() {
    const [conditions, setConditions] = useState<string[]>([''])
    const [labs, setLabs] = useState<{ indicatorId: number | null; value: string; unitId: number | null }[]>([])
    const [results, setResults] = useState<any>(null)
    const [selectedDocIds, setSelectedDocIds] = useState<string[]>([])
    const [isDocModalOpen, setIsDocModalOpen] = useState(false)

    // Validation state
    const [conditionErrors, setConditionErrors] = useState<Set<number>>(new Set())
    const [labErrors, setLabErrors] = useState<Map<number, Set<'indicator' | 'value' | 'unit'>>>(new Map())

    // Fetch lab indicators and units
    const { data: labIndicators = [] } = useQuery({
        queryKey: ['lab_indicators'],
        queryFn: () => api.getLabIndicators(1000, 0)
    })

    const { data: labUnits = [] } = useQuery({
        queryKey: ['lab_units'],
        queryFn: () => api.getLabUnits(1000, 0)
    })

    const recommendMutation = useMutation({
        mutationFn: api.recommendStructured,
        onSuccess: (data) => {
            setResults(data)
        }
    })

    const handleAddCondition = () => setConditions([...conditions, ''])
    const handleConditionChange = (index: number, value: string) => {
        const newConditions = [...conditions]
        newConditions[index] = value
        setConditions(newConditions)

        // Clear error when user types
        if (value.trim() && conditionErrors.has(index)) {
            const newErrors = new Set(conditionErrors)
            newErrors.delete(index)
            setConditionErrors(newErrors)
        }
    }
    const handleRemoveCondition = (index: number) => {
        const newConditions = conditions.filter((_, i) => i !== index)
        setConditions(newConditions.length ? newConditions : [''])
    }

    const handleAddLab = () => setLabs([...labs, { indicatorId: null, value: '', unitId: null }])

    const handleLabIndicatorChange = (index: number, indicatorId: number | null) => {
        const newLabs = [...labs]
        const indicator = labIndicators.find(ind => ind.id === indicatorId)
        newLabs[index] = {
            ...newLabs[index],
            indicatorId,
            // Auto-select default unit if available
            unitId: indicator?.default_unit_id || null
        }
        setLabs(newLabs)

        // Clear indicator error
        if (indicatorId && labErrors.has(index)) {
            const errors = new Set(labErrors.get(index))
            errors.delete('indicator')
            if (errors.size === 0) {
                const newLabErrors = new Map(labErrors)
                newLabErrors.delete(index)
                setLabErrors(newLabErrors)
            } else {
                const newLabErrors = new Map(labErrors)
                newLabErrors.set(index, errors)
                setLabErrors(newLabErrors)
            }
        }
    }

    const handleLabValueChange = (index: number, value: string) => {
        const newLabs = [...labs]
        newLabs[index] = { ...newLabs[index], value }
        setLabs(newLabs)

        // Clear value error
        if (value.trim() && labErrors.has(index)) {
            const errors = new Set(labErrors.get(index))
            errors.delete('value')
            if (errors.size === 0) {
                const newLabErrors = new Map(labErrors)
                newLabErrors.delete(index)
                setLabErrors(newLabErrors)
            } else {
                const newLabErrors = new Map(labErrors)
                newLabErrors.set(index, errors)
                setLabErrors(newLabErrors)
            }
        }
    }

    const handleLabUnitChange = (index: number, unitId: number | null) => {
        const newLabs = [...labs]
        newLabs[index] = { ...newLabs[index], unitId }
        setLabs(newLabs)

        // Clear unit error
        if (unitId && labErrors.has(index)) {
            const errors = new Set(labErrors.get(index))
            errors.delete('unit')
            if (errors.size === 0) {
                const newLabErrors = new Map(labErrors)
                newLabErrors.delete(index)
                setLabErrors(newLabErrors)
            } else {
                const newLabErrors = new Map(labErrors)
                newLabErrors.set(index, errors)
                setLabErrors(newLabErrors)
            }
        }
    }

    const handleRemoveLab = (index: number) => {
        const newLabs = labs.filter((_, i) => i !== index)
        setLabs(newLabs)
    }

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault()

        // Clear previous results
        setResults(null)

        // Validate conditions
        const newConditionErrors = new Set<number>()
        conditions.forEach((condition, idx) => {
            if (!condition.trim()) {
                newConditionErrors.add(idx)
            }
        })

        // Validate labs
        const newLabErrors = new Map<number, Set<'indicator' | 'value' | 'unit'>>()
        labs.forEach((lab, idx) => {
            const errors = new Set<'indicator' | 'value' | 'unit'>()
            if (!lab.indicatorId) errors.add('indicator')
            if (!lab.value || !lab.value.trim()) errors.add('value')
            if (!lab.unitId) errors.add('unit')

            if (errors.size > 0) {
                newLabErrors.set(idx, errors)
            }
        })

        // Check if there are any errors
        const hasConditionErrors = newConditionErrors.size > 0
        const hasLabErrors = newLabErrors.size > 0

        if (hasConditionErrors || hasLabErrors) {
            setConditionErrors(newConditionErrors)
            setLabErrors(newLabErrors)
            return
        }

        // Prepare payload
        const validConditions = conditions.filter(c => c.trim())
        if (!validConditions.length) return

        const labsPayload: Record<string, { value: number; unit: string }> = {}
        labs.forEach(l => {
            if (l.indicatorId && l.value && l.unitId) {
                const indicator = labIndicators.find(ind => ind.id === l.indicatorId)
                const unit = labUnits.find(u => u.id === l.unitId)

                if (indicator && unit) {
                    // Use LOINC code if available, otherwise use code
                    const key = indicator.loinc_code ? `LOINC:${indicator.loinc_code}` : indicator.code
                    labsPayload[key] = { value: parseFloat(l.value), unit: unit.symbol }
                }
            }
        })

        // Clear validation state on successful submit
        setConditionErrors(new Set())
        setLabErrors(new Map())

        recommendMutation.mutate({
            conditions: validConditions,
            labs: Object.keys(labsPayload).length ? labsPayload : undefined,
            doc_ids: selectedDocIds.length > 0 ? selectedDocIds : undefined
        })
    }

    return (
        <div className="max-w-6xl mx-auto space-y-8">
            <header>
                <h1 className="text-3xl font-bold text-gray-900">Clinical Recommendation</h1>
                <p className="text-gray-500 mt-2">Get drug recommendations based on patient conditions and lab results.</p>
            </header>

            <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
                {/* Input Form */}
                <div className="lg:col-span-1 space-y-6">
                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                        <form onSubmit={handleSubmit} className="space-y-6">
                            {/* Conditions */}
                            <div>
                                <div className="flex items-center justify-between mb-2">
                                    <label className="text-sm font-semibold text-gray-700">Conditions</label>
                                    <button type="button" onClick={handleAddCondition} className="text-blue-600 hover:text-blue-700 text-xs font-medium flex items-center gap-1">
                                        <Plus size={14} /> Add
                                    </button>
                                </div>
                                <div className="space-y-2">
                                    {conditions.map((condition, idx) => (
                                        <div key={idx} className="flex gap-2">
                                            <div className="flex-1">
                                                <input
                                                    type="text"
                                                    placeholder="e.g. Type 2 Diabetes"
                                                    className={`w-full rounded-lg border text-sm p-2.5 focus:ring-blue-500 transition-colors ${conditionErrors.has(idx)
                                                        ? 'border-red-500 bg-red-50 focus:border-red-500'
                                                        : 'border-gray-200 focus:border-blue-500'
                                                        }`}
                                                    value={condition}
                                                    onChange={(e) => handleConditionChange(idx, e.target.value)}
                                                />
                                                {conditionErrors.has(idx) && (
                                                    <p className="text-xs text-red-600 mt-1">Condition is required</p>
                                                )}
                                            </div>
                                            {conditions.length > 1 && (
                                                <button type="button" onClick={() => handleRemoveCondition(idx)} className="text-gray-400 hover:text-red-500 p-2">
                                                    <X size={16} />
                                                </button>
                                            )}
                                        </div>
                                    ))}
                                </div>
                            </div>

                            {/* Source Documents */}
                            <div>
                                <label className="text-sm font-semibold text-gray-700 mb-2 block">Source Documents (Optional)</label>
                                <button
                                    type="button"
                                    onClick={() => setIsDocModalOpen(true)}
                                    className="w-full px-4 py-2.5 border border-gray-200 rounded-lg text-sm text-left hover:bg-gray-50 transition-colors flex items-center justify-between"
                                >
                                    <span className="text-gray-700">
                                        {selectedDocIds.length === 0 ? (
                                            'All documents (click to select specific)'
                                        ) : (
                                            `${selectedDocIds.length} document${selectedDocIds.length !== 1 ? 's' : ''} selected`
                                        )}
                                    </span>
                                    <FileText size={16} className="text-gray-400" />
                                </button>
                                <p className="text-xs text-gray-500 mt-1">
                                    Leave unselected to use all available documents
                                </p>
                            </div>

                            {/* Labs */}
                            <div>
                                <div className="flex items-center justify-between mb-2">
                                    <label className="text-sm font-semibold text-gray-700">Labs (Optional)</label>
                                    <button type="button" onClick={handleAddLab} className="text-blue-600 hover:text-blue-700 text-xs font-medium flex items-center gap-1">
                                        <Plus size={14} /> Add
                                    </button>
                                </div>
                                <div className="space-y-3">
                                    {labs.map((lab, idx) => (
                                        <div key={idx} className="bg-slate-50 p-3 rounded-lg border border-slate-100 relative group">
                                            <button type="button" onClick={() => handleRemoveLab(idx)} className="absolute top-2 right-2 text-gray-300 hover:text-red-500 opacity-0 group-hover:opacity-100 transition-opacity">
                                                <X size={14} />
                                            </button>
                                            <div className="space-y-2">
                                                <div>
                                                    <label className="block text-xs font-medium text-gray-600 mb-1">Lab Indicator</label>
                                                    <div className={labErrors.get(idx)?.has('indicator') ? 'ring-2 ring-red-500 rounded-lg' : ''}>
                                                        <SearchableSelect
                                                            value={lab.indicatorId}
                                                            onChange={(value) => handleLabIndicatorChange(idx, value as number)}
                                                            options={labIndicators.map(ind => ({
                                                                value: ind.id,
                                                                label: `${ind.code} | ${ind.name}${ind.loinc_code ? ` (LOINC: ${ind.loinc_code})` : ''}`,
                                                                searchText: `${ind.code} ${ind.name} ${ind.loinc_code || ''}`
                                                            }))}
                                                            placeholder="Select lab indicator..."
                                                            className="text-xs"
                                                        />
                                                    </div>
                                                    {labErrors.get(idx)?.has('indicator') && (
                                                        <p className="text-xs text-red-600 mt-1">Lab indicator is required</p>
                                                    )}
                                                </div>
                                                <div className="flex gap-2">
                                                    <div className="w-1/2">
                                                        <label className="block text-xs font-medium text-gray-600 mb-1">Value</label>
                                                        <input
                                                            type="number"
                                                            step="0.01"
                                                            placeholder="Value"
                                                            className={`w-full rounded bg-white border text-xs p-2 transition-colors ${labErrors.get(idx)?.has('value')
                                                                ? 'border-red-500 bg-red-50 focus:border-red-500 focus:ring-red-500'
                                                                : 'border-gray-200 focus:border-blue-500 focus:ring-blue-500'
                                                                }`}
                                                            value={lab.value}
                                                            onChange={(e) => handleLabValueChange(idx, e.target.value)}
                                                        />
                                                        {labErrors.get(idx)?.has('value') && (
                                                            <p className="text-xs text-red-600 mt-1">Value is required</p>
                                                        )}
                                                    </div>
                                                    <div className="w-1/2">
                                                        <label className="block text-xs font-medium text-gray-600 mb-1">Unit</label>
                                                        <div className={labErrors.get(idx)?.has('unit') ? 'ring-2 ring-red-500 rounded-lg' : ''}>
                                                            <SearchableSelect
                                                                value={lab.unitId}
                                                                onChange={(value) => handleLabUnitChange(idx, value as number)}
                                                                options={labUnits.map(unit => ({
                                                                    value: unit.id,
                                                                    label: `${unit.symbol} - ${unit.name}`,
                                                                    searchText: `${unit.symbol} ${unit.name}`
                                                                }))}
                                                                placeholder="Select unit..."
                                                                className="text-xs"
                                                                disabled={!lab.indicatorId}
                                                            />
                                                        </div>
                                                        {labErrors.get(idx)?.has('unit') && (
                                                            <p className="text-xs text-red-600 mt-1">Unit is required</p>
                                                        )}
                                                    </div>
                                                </div>
                                            </div>
                                        </div>
                                    ))}
                                    {labs.length === 0 && (
                                        <div className="text-xs text-center text-gray-400 py-4 border border-dashed rounded-lg">
                                            No labs added
                                        </div>
                                    )}
                                </div>
                            </div>

                            <button
                                type="submit"
                                disabled={recommendMutation.isPending}
                                className="w-full bg-blue-600 hover:bg-blue-700 text-white rounded-lg py-2.5 font-medium flex items-center justify-center gap-2 transition-colors disabled:bg-slate-300"
                            >
                                {recommendMutation.isPending ? 'Analyzing...' : <><Search size={18} /> Get Recommendations</>}
                            </button>
                        </form>
                    </div>
                </div>

                {/* Results */}
                <div className="lg:col-span-2">
                    {recommendMutation.isPending && (
                        <div className="h-64 flex items-center justify-center text-gray-400 flex-col gap-4">
                            <div className="w-8 h-8 border-4 border-blue-500 border-t-transparent rounded-full animate-spin" />
                            <p>Retrieving evidence from graph...</p>
                        </div>
                    )}

                    {!results && !recommendMutation.isPending && (
                        <div className="h-64 flex items-center justify-center text-gray-300 flex-col gap-4 border-2 border-dashed border-gray-100 rounded-xl">
                            <Beaker size={48} />
                            <p>Enter conditions to view recommendations</p>
                        </div>
                    )}

                    {results && (
                        <div className="space-y-6 animate-in fade-in slide-in-from-bottom-4">
                            {/* Candidates */}
                            <div>
                                <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
                                    <span className="bg-green-100 text-green-700 p-1 rounded">Recommended Candidates</span>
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

                                                {/* Explanation Section */}
                                                <div className="space-y-4 mt-4">
                                                    {/* Supporting Facts */}
                                                    {drug.supporting_facts?.length > 0 && (
                                                        <div>
                                                            <h4 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-2">
                                                                <span className="bg-blue-100 text-blue-700 px-2 py-0.5 rounded text-xs">
                                                                    Why recommended
                                                                </span>
                                                            </h4>
                                                            <div className="space-y-2">
                                                                {drug.supporting_facts.slice(0, 3).map((fact: any, idx: number) => (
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
                                                                {drug.supporting_facts.length > 3 && (
                                                                    <p className="text-xs text-gray-500 text-center">
                                                                        +{drug.supporting_facts.length - 3} more supporting facts
                                                                    </p>
                                                                )}
                                                            </div>
                                                        </div>
                                                    )}

                                                    {/* Lab Gating Evidence */}
                                                    {drug.lab_gating?.evidence?.length > 0 && (
                                                        <div>
                                                            <h4 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-2">
                                                                <span className="bg-purple-100 text-purple-700 px-2 py-0.5 rounded text-xs">
                                                                    Lab-based evidence (Δ: {drug.lab_gating.delta.toFixed(2)})
                                                                </span>
                                                            </h4>
                                                            <div className="space-y-2">
                                                                {drug.lab_gating.evidence.slice(0, 2).map((ev: any, idx: number) => (
                                                                    <div key={idx} className={`p-3 rounded-lg border text-sm ${ev.delta > 0 ? 'bg-green-50 border-green-100' : 'bg-orange-50 border-orange-100'
                                                                        }`}>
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

                                                    {/* Contraindications */}
                                                    {drug.contraindications?.length > 0 && (
                                                        <div>
                                                            <h4 className="text-sm font-semibold text-gray-700 mb-2 flex items-center gap-2">
                                                                <span className="bg-red-100 text-red-700 px-2 py-0.5 rounded text-xs flex items-center gap-1">
                                                                    <AlertTriangle size={12} /> Contraindications
                                                                </span>
                                                            </h4>
                                                            <div className="space-y-2">
                                                                {drug.contraindications.slice(0, 2).map((contra: any, idx: number) => (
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
                                                                {drug.contraindications.length > 2 && (
                                                                    <p className="text-xs text-gray-500 text-center">
                                                                        +{drug.contraindications.length - 2} more contraindications
                                                                    </p>
                                                                )}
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

                            {/* Supporting Facts */}
                            {results.supporting_facts?.length > 0 && (
                                <div>
                                    <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
                                        <span className="bg-blue-100 text-blue-700 p-1 rounded">Supporting Evidence</span>
                                    </h2>
                                    <div className="grid gap-4">
                                        {results.supporting_facts.map((fact: any, i: number) => (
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
                                                        <div className="text-xs text-gray-400 mt-2">
                                                            Doc ID: {fact.source_doc_id} • Confidence: {fact.confidence_score}
                                                        </div>
                                                    </div>
                                                </div>
                                            </div>
                                        ))}
                                    </div>
                                </div>
                            )}

                            {/* Contraindications */}
                            {results.contraindications?.length > 0 && (
                                <div>
                                    <h2 className="text-lg font-bold text-gray-900 mb-4 flex items-center gap-2">
                                        <span className="bg-red-100 text-red-700 p-1 rounded"><AlertTriangle size={16} className="inline mr-1" /> Contraindications</span>
                                    </h2>
                                    <div className="grid gap-4">
                                        {results.contraindications.map((fact: any, i: number) => (
                                            <div key={i} className="bg-red-50 p-4 rounded-lg border border-red-100 text-sm">
                                                <div className="flex gap-2 items-start">
                                                    <AlertTriangle size={16} className="text-red-500 mt-0.5 shrink-0" />
                                                    <div>
                                                        <p className="text-red-900 font-medium">
                                                            {fact.source} <span className="text-red-300">→</span> {fact.target}
                                                        </p>
                                                        <p className="text-xs text-red-500 uppercase font-semibold mt-1 mb-2 bg-red-100 inline-block px-1.5 py-0.5 rounded">
                                                            {fact.relation}
                                                        </p>
                                                        <blockquote className="text-red-800 italic border-l-2 border-red-200 pl-3 my-2">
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
            </div>

            {/* Document Selection Modal */}
            <DocumentSelectionModal
                isOpen={isDocModalOpen}
                onClose={() => setIsDocModalOpen(false)}
                selectedDocIds={selectedDocIds}
                onSelectionChange={setSelectedDocIds}
            />
        </div>
    )
}

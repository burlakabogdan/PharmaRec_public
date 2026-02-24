import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type ManualFactCreate } from '../api/client'
import { Send, X, AlertCircle, CheckCircle2 } from 'lucide-react'

// Ontology RelationTypes grouped by category
const RELATION_TYPES = {
    Therapy: ['TREATS', 'DOES_NOT_TREAT', 'INDICATED_FOR', 'NOT_INDICATED_FOR', 'PREVENTS'],
    'Biomarker Impact': ['INCREASES', 'DECREASES', 'WORSENS', 'ASSOCIATED_WITH', 'INCREASES_RISK_OF', 'DECREASES_RISK_OF'],
    Safety: ['CONTRAINDICATED_WITH', 'REQUIRES_DOSE_ADJUSTMENT', 'REQUIRES_MONITORING'],
    'Side Effects': ['CAUSES', 'HAS_SIDE_EFFECT'],
    Metabolism: ['INHIBITS', 'METABOLIZED_BY', 'INTERACTS_WITH'],
}

const INTENSITY_LEVELS = ['MILD', 'MODERATE', 'SEVERE', 'UNKNOWN']
const FREQUENCY_LEVELS = ['VERY_COMMON', 'COMMON', 'UNCOMMON', 'RARE', 'UNKNOWN']
const EVIDENCE_TYPES = ['GUIDELINE', 'TRIAL', 'CASE_STUDY', 'TEXTBOOK', 'UNKNOWN']

export function ManualEntry() {
    const queryClient = useQueryClient()

    // Fetch catalogs
    const { data: drugs } = useQuery({
        queryKey: ['drugs'],
        queryFn: () => api.getDrugs(1000, 0)
    })

    const { data: diseases } = useQuery({
        queryKey: ['diseases'],
        queryFn: () => api.getDiseases(1000, 0)
    })

    const { data: labIndicators } = useQuery({
        queryKey: ['lab_indicators'],
        queryFn: () => api.getLabIndicators(1000, 0)
    })

    const { data: rawTexts } = useQuery({
        queryKey: ['raw_texts'],
        queryFn: () => api.getRawTexts(1000, 0)
    })

    // Form state
    const [formData, setFormData] = useState<Partial<ManualFactCreate>>({
        source_type: 'Drug',
        target_type: 'Biomarker',
        relation: 'INCREASES',
        confidence_score: 0.8,
        intensity: 'UNKNOWN',
        frequency: 'UNKNOWN',
        evidence_level: 'UNKNOWN',
    })

    const [showSuccess, setShowSuccess] = useState(false)
    const [errorMessage, setErrorMessage] = useState<string | null>(null)

    // Mutation for creating manual fact
    const createFactMutation = useMutation({
        mutationFn: (data: ManualFactCreate) => api.createManualFact(data),
        onSuccess: () => {
            setShowSuccess(true)
            setFormData({
                source_type: 'Drug',
                target_type: 'Biomarker',
                relation: 'INCREASES',
                confidence_score: 0.8,
                intensity: 'UNKNOWN',
                frequency: 'UNKNOWN',
                evidence_level: 'UNKNOWN',
            })
            setErrorMessage(null)
            setTimeout(() => setShowSuccess(false), 5000)
            queryClient.invalidateQueries({ queryKey: ['quarantine'] })
        },
        onError: (error: any) => {
            setErrorMessage(error.response?.data?.detail || error.message || 'Failed to create fact')
            setShowSuccess(false)
        }
    })

    const handleSubmit = () => {
        // Validation
        if (!formData.source_name || !formData.target_name || !formData.relation ||
            formData.confidence_score === undefined || !formData.source_doc_id || !formData.original_quote) {
            setErrorMessage('Please fill all required fields (marked with *)')
            return
        }

        if (formData.confidence_score < 0 || formData.confidence_score > 1) {
            setErrorMessage('Confidence score must be between 0.0 and 1.0')
            return
        }

        createFactMutation.mutate(formData as ManualFactCreate)
    }

    const handleClear = () => {
        setFormData({
            source_type: 'Drug',
            target_type: 'Biomarker',
            relation: 'INCREASES',
            confidence_score: 0.8,
            intensity: 'UNKNOWN',
            frequency: 'UNKNOWN',
            evidence_level: 'UNKNOWN',
        })
        setErrorMessage(null)
        setShowSuccess(false)
    }

    // Get entities based on type
    const getEntitiesForType = (entityType: string) => {
        switch (entityType) {
            case 'Drug':
                return drugs || []
            case 'Biomarker':
                return labIndicators || []
            case 'Condition':
                return diseases || []
            default:
                return []
        }
    }

    return (
        <div className="space-y-6">
            <header className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900">Manual Graph Entry</h1>
                    <p className="text-gray-500 mt-2">Manually add facts to the knowledge graph through quarantine review</p>
                </div>
            </header>

            {/* Success Message */}
            {showSuccess && (
                <div className="bg-green-50 border border-green-200 rounded-xl p-4 flex items-center gap-3 animate-in fade-in slide-in-from-top-2">
                    <CheckCircle2 className="text-green-600" size={24} />
                    <div className="flex-1">
                        <p className="font-medium text-green-900">Fact added to quarantine successfully!</p>
                        <p className="text-sm text-green-600">The fact will be reviewed before being added to the graph.</p>
                    </div>
                    <button onClick={() => setShowSuccess(false)} className="text-green-600 hover:bg-green-100 p-1 rounded">
                        <X size={18} />
                    </button>
                </div>
            )}

            {/* Error Message */}
            {errorMessage && (
                <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-center gap-3">
                    <AlertCircle className="text-red-600" size={24} />
                    <div className="flex-1">
                        <p className="font-medium text-red-900">Error</p>
                        <p className="text-sm text-red-600">{errorMessage}</p>
                    </div>
                    <button onClick={() => setErrorMessage(null)} className="text-red-600 hover:bg-red-100 p-1 rounded">
                        <X size={18} />
                    </button>
                </div>
            )}

            {/* Main Form */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                <div className="space-y-6">
                    {/* Document Reference */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">
                            Source Document <span className="text-red-500">*</span>
                        </label>
                        <p className="text-xs text-gray-500 mb-2">Select the raw text document this fact is extracted from</p>
                        <select
                            className="w-full rounded-lg border-gray-200"
                            value={formData.source_doc_id || ''}
                            onChange={e => setFormData({ ...formData, source_doc_id: e.target.value })}
                        >
                            <option value="">-- Select Document --</option>
                            {rawTexts?.map(text => (
                                <option key={text.source.id} value={text.source.id}>
                                    #{text.source.id} - {text.title}
                                </option>
                            ))}
                        </select>
                        {(!rawTexts || rawTexts.length === 0) && (
                            <p className="text-xs text-orange-600 mt-1">
                                No raw texts found. <a href="/catalog/raw_texts" className="underline">Create one first</a>
                            </p>
                        )}
                    </div>

                    <hr className="border-gray-200" />

                    {/* Source Entity */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Source Entity Type <span className="text-red-500">*</span>
                            </label>
                            <select
                                className="w-full rounded-lg border-gray-200"
                                value={formData.source_type}
                                onChange={e => setFormData({ ...formData, source_type: e.target.value as any, source_name: '' })}
                            >
                                <option value="Drug">Drug</option>
                                <option value="Biomarker">Biomarker (Lab Indicator)</option>
                                <option value="Condition">Condition (Disease)</option>
                            </select>
                        </div>
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Source Entity Name <span className="text-red-500">*</span>
                            </label>
                            <input
                                type="text"
                                className="w-full rounded-lg border-gray-200"
                                placeholder="Enter or select entity name"
                                value={formData.source_name || ''}
                                onChange={e => setFormData({ ...formData, source_name: e.target.value })}
                                list="source-entities"
                            />
                            <datalist id="source-entities">
                                {getEntitiesForType(formData.source_type || 'Drug').map((entity: any) => (
                                    <option key={entity.id} value={entity.name} />
                                ))}
                            </datalist>
                        </div>
                    </div>

                    {/* Relation */}
                    <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">
                            Relation <span className="text-red-500">*</span>
                        </label>
                        <select
                            className="w-full rounded-lg border-gray-200"
                            value={formData.relation}
                            onChange={e => setFormData({ ...formData, relation: e.target.value })}
                        >
                            {Object.entries(RELATION_TYPES).map(([category, relations]) => (
                                <optgroup key={category} label={category}>
                                    {relations.map(rel => (
                                        <option key={rel} value={rel}>{rel}</option>
                                    ))}
                                </optgroup>
                            ))}
                        </select>
                    </div>

                    {/* Target Entity */}
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Target Entity Type <span className="text-red-500">*</span>
                            </label>
                            <select
                                className="w-full rounded-lg border-gray-200"
                                value={formData.target_type}
                                onChange={e => setFormData({ ...formData, target_type: e.target.value as any, target_name: '' })}
                            >
                                <option value="Drug">Drug</option>
                                <option value="Biomarker">Biomarker (Lab Indicator)</option>
                                <option value="Condition">Condition (Disease)</option>
                            </select>
                        </div>
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Target Entity Name <span className="text-red-500">*</span>
                            </label>
                            <input
                                type="text"
                                className="w-full rounded-lg border-gray-200"
                                placeholder="Enter or select entity name"
                                value={formData.target_name || ''}
                                onChange={e => setFormData({ ...formData, target_name: e.target.value })}
                                list="target-entities"
                            />
                            <datalist id="target-entities">
                                {getEntitiesForType(formData.target_type || 'Biomarker').map((entity: any) => (
                                    <option key={entity.id} value={entity.name} />
                                ))}
                            </datalist>
                        </div>
                    </div>

                    <hr className="border-gray-200" />

                    {/* Fact Details */}
                    <div className="space-y-4">
                        <h3 className="font-semibold text-gray-900">Fact Details</h3>

                        {/* Original Quote */}
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Original Quote <span className="text-red-500">*</span>
                            </label>
                            <p className="text-xs text-gray-500 mb-2">Exact text chunk from the document proving this fact</p>
                            <textarea
                                rows={3}
                                className="w-full rounded-lg border-gray-200"
                                placeholder="Enter the exact quote from the document..."
                                value={formData.original_quote || ''}
                                onChange={e => setFormData({ ...formData, original_quote: e.target.value })}
                            />
                        </div>

                        {/* Confidence Score */}
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">
                                Confidence Score <span className="text-red-500">*</span>: {formData.confidence_score?.toFixed(2)}
                            </label>
                            <input
                                type="range"
                                min="0"
                                max="1"
                                step="0.01"
                                className="w-full"
                                value={formData.confidence_score || 0.8}
                                onChange={e => setFormData({ ...formData, confidence_score: parseFloat(e.target.value) })}
                            />
                            <div className="flex justify-between text-xs text-gray-500 mt-1">
                                <span>Low (0.0)</span>
                                <span>Medium (0.5)</span>
                                <span>High (1.0)</span>
                            </div>
                        </div>

                        {/* Optional Fields */}
                        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-2">Intensity</label>
                                <select
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.intensity || 'UNKNOWN'}
                                    onChange={e => setFormData({ ...formData, intensity: e.target.value })}
                                >
                                    {INTENSITY_LEVELS.map(level => (
                                        <option key={level} value={level}>{level}</option>
                                    ))}
                                </select>
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-2">Frequency</label>
                                <select
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.frequency || 'UNKNOWN'}
                                    onChange={e => setFormData({ ...formData, frequency: e.target.value })}
                                >
                                    {FREQUENCY_LEVELS.map(level => (
                                        <option key={level} value={level}>{level}</option>
                                    ))}
                                </select>
                            </div>
                            <div>
                                <label className="block text-sm font-medium text-gray-700 mb-2">Evidence Level</label>
                                <select
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.evidence_level || 'UNKNOWN'}
                                    onChange={e => setFormData({ ...formData, evidence_level: e.target.value })}
                                >
                                    {EVIDENCE_TYPES.map(type => (
                                        <option key={type} value={type}>{type}</option>
                                    ))}
                                </select>
                            </div>
                        </div>

                        {/* Context */}
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">Context (Optional)</label>
                            <input
                                type="text"
                                className="w-full rounded-lg border-gray-200"
                                placeholder="e.g., 'GFR < 30 mL/min'"
                                value={formData.context || ''}
                                onChange={e => setFormData({ ...formData, context: e.target.value })}
                            />
                        </div>

                        {/* Quantitative Value */}
                        <div>
                            <label className="block text-sm font-medium text-gray-700 mb-2">Quantitative Value (Optional)</label>
                            <input
                                type="text"
                                className="w-full rounded-lg border-gray-200"
                                placeholder="e.g., 'eGFR < 25 mL/min/1.73 m2'"
                                value={formData.quantitative_value || ''}
                                onChange={e => setFormData({ ...formData, quantitative_value: e.target.value })}
                            />
                        </div>
                    </div>

                    {/* Action Buttons */}
                    <div className="flex justify-end gap-3 pt-4 border-t border-gray-200">
                        <button
                            onClick={handleClear}
                            className="px-6 py-2 text-gray-600 hover:bg-gray-100 rounded-lg transition-colors"
                        >
                            Clear Form
                        </button>
                        <button
                            onClick={handleSubmit}
                            disabled={createFactMutation.isPending}
                            className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 disabled:opacity-50 flex items-center gap-2 transition-colors"
                        >
                            <Send size={18} />
                            {createFactMutation.isPending ? 'Submitting...' : 'Submit to Quarantine'}
                        </button>
                    </div>

                    <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-sm text-blue-800">
                        <strong>Note:</strong> This fact will be added to quarantine for review before being added to the knowledge graph.
                    </div>
                </div>
            </div>
        </div>
    )
}

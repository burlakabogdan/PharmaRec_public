import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type LabIndicatorReferenceRangeCreate, type LabIndicatorReferenceRangeUpdate } from '../api/client'
import { Trash2, Plus, Edit2, X } from 'lucide-react'

export function CatalogReferenceRanges() {
    const queryClient = useQueryClient()
    const [selectedIndicatorId, setSelectedIndicatorId] = useState<number | null>(null)
    const [isCreating, setIsCreating] = useState(false)
    const [editingId, setEditingId] = useState<number | null>(null)
    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
    const [deleteConfirmInfo, setDeleteConfirmInfo] = useState<string>('')

    const { data: indicators } = useQuery({
        queryKey: ['lab_indicators'],
        queryFn: () => api.getLabIndicators(1000, 0)
    })

    const { data: ranges, isLoading: rangesLoading } = useQuery({
        queryKey: ['reference_ranges', selectedIndicatorId],
        queryFn: () => selectedIndicatorId ? api.getLabIndicatorReferenceRanges(selectedIndicatorId, 100, 0) : Promise.resolve([]),
        enabled: selectedIndicatorId !== null
    })

    const [formData, setFormData] = useState<LabIndicatorReferenceRangeCreate>({
        category: '',
        sex: 'BOTH',
        age_min_years: null,
        age_max_years: null,
        min: null,
        max: null,
        source: null
    })

    const [editFormData, setEditFormData] = useState<LabIndicatorReferenceRangeUpdate>({})

    const createMutation = useMutation({
        mutationFn: () => {
            if (!selectedIndicatorId) throw new Error('No indicator selected')
            return api.createLabIndicatorReferenceRange(selectedIndicatorId, formData)
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['reference_ranges', selectedIndicatorId] })
            setIsCreating(false)
            resetForm()
        }
    })

    const updateMutation = useMutation({
        mutationFn: ({ rangeId, data }: { rangeId: number; data: LabIndicatorReferenceRangeUpdate }) => {
            if (!selectedIndicatorId) throw new Error('No indicator selected')
            return api.updateLabIndicatorReferenceRange(selectedIndicatorId, rangeId, data)
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['reference_ranges', selectedIndicatorId] })
            setEditingId(null)
            setEditFormData({})
        }
    })

    const deleteMutation = useMutation({
        mutationFn: (rangeId: number) => {
            if (!selectedIndicatorId) throw new Error('No indicator selected')
            return api.deleteLabIndicatorReferenceRange(selectedIndicatorId, rangeId)
        },
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['reference_ranges', selectedIndicatorId] })
            setDeleteConfirmId(null)
            setDeleteConfirmInfo('')
        }
    })

    const handleDeleteClick = (range: any) => {
        setDeleteConfirmId(range.id)
        const info = `${range.category} (${range.sex}, ${range.age_min_years ?? '0'}-${range.age_max_years ?? '∞'} years)`
        setDeleteConfirmInfo(info)
    }

    const confirmDelete = () => {
        if (deleteConfirmId !== null) {
            deleteMutation.mutate(deleteConfirmId)
        }
    }

    const resetForm = () => {
        setFormData({
            category: '',
            sex: 'BOTH',
            age_min_years: null,
            age_max_years: null,
            min: null,
            max: null,
            source: null
        })
    }

    const startEdit = (range: any) => {
        setEditingId(range.id)
        setEditFormData({
            category: range.category,
            sex: range.sex,
            age_min_years: range.age_min_years,
            age_max_years: range.age_max_years,
            min: range.min,
            max: range.max,
            source: range.source
        })
    }

    const cancelEdit = () => {
        setEditingId(null)
        setEditFormData({})
    }

    const handleUpdate = () => {
        if (editingId !== null) {
            updateMutation.mutate({ rangeId: editingId, data: editFormData })
        }
    }

    const selectedIndicator = indicators?.find(ind => ind.id === selectedIndicatorId)

    return (
        <div className="space-y-6">
            <header>
                <h1 className="text-3xl font-bold text-gray-900">Reference Ranges Catalog</h1>
                <p className="text-gray-500 mt-2">Manage reference ranges for laboratory indicators.</p>
            </header>

            {/* Delete Confirmation Modal */}
            {deleteConfirmId !== null && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-md w-full">
                        <h3 className="font-semibold text-xl text-gray-900 mb-4">Confirm Delete</h3>
                        <p className="text-gray-600 mb-6">
                            Are you sure you want to delete reference range <strong>{deleteConfirmInfo}</strong>?
                            <br />
                            This action cannot be undone.
                        </p>
                        <div className="flex justify-end gap-2">
                            <button
                                onClick={() => {
                                    setDeleteConfirmId(null)
                                    setDeleteConfirmInfo('')
                                }}
                                className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg"
                            >
                                Cancel
                            </button>
                            <button
                                onClick={confirmDelete}
                                disabled={deleteMutation.isPending}
                                className="bg-red-600 text-white px-4 py-2 rounded-lg disabled:opacity-50 hover:bg-red-700"
                            >
                                {deleteMutation.isPending ? 'Deleting...' : 'Delete'}
                            </button>
                        </div>
                    </div>
                </div>
            )}

            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-6">
                <label className="block text-sm font-medium text-gray-700 mb-2">
                    Select Lab Indicator *
                </label>
                <select
                    className="w-full max-w-2xl rounded-lg border-gray-200 text-base"
                    value={selectedIndicatorId || ''}
                    onChange={e => setSelectedIndicatorId(e.target.value ? parseInt(e.target.value) : null)}
                >
                    <option value="">-- Select a Lab Indicator --</option>
                    {indicators?.map(indicator => (
                        <option key={indicator.id} value={indicator.id}>
                            {indicator.code} - {indicator.name}
                        </option>
                    ))}
                </select>
            </div>

            {selectedIndicatorId && (
                <div className="space-y-4">
                    <div className="flex items-center justify-between">
                        <h2 className="text-xl font-semibold text-gray-900">
                            Reference Ranges for {selectedIndicator?.name}
                        </h2>
                        <button
                            onClick={() => setIsCreating(true)}
                            className="bg-green-600 hover:bg-green-700 text-white px-4 py-2 rounded-lg font-medium flex items-center gap-2 transition-colors"
                        >
                            <Plus size={18} /> Add Range
                        </button>
                    </div>

                    {isCreating && (
                        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                            <div className="bg-white p-6 rounded-xl shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                                <h3 className="font-semibold text-xl text-gray-900 mb-4">Add Reference Range</h3>
                                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                                    <div>
                                        <label className="block text-sm font-medium mb-1">Category *</label>
                                        <input
                                            type="text"
                                            placeholder="e.g., Normal, Adult"
                                            className="w-full rounded-lg border-gray-200"
                                            value={formData.category}
                                            onChange={e => setFormData({ ...formData, category: e.target.value })}
                                        />
                                    </div>
                                    <div>
                                        <label className="block text-sm font-medium mb-1">Sex *</label>
                                        <select
                                            className="w-full rounded-lg border-gray-200"
                                            value={formData.sex}
                                            onChange={e => setFormData({ ...formData, sex: e.target.value as 'MALE' | 'FEMALE' | 'BOTH' })}
                                        >
                                            <option value="BOTH">Both</option>
                                            <option value="MALE">Male</option>
                                            <option value="FEMALE">Female</option>
                                        </select>
                                    </div>
                                    <div>
                                        <label className="block text-sm font-medium mb-1">Age Min (years)</label>
                                        <input
                                            type="number"
                                            step="0.1"
                                            placeholder="e.g., 18"
                                            className="w-full rounded-lg border-gray-200"
                                            value={formData.age_min_years ?? ''}
                                            onChange={e => setFormData({ ...formData, age_min_years: e.target.value ? parseFloat(e.target.value) : null })}
                                        />
                                    </div>
                                    <div>
                                        <label className="block text-sm font-medium mb-1">Age Max (years)</label>
                                        <input
                                            type="number"
                                            step="0.1"
                                            placeholder="e.g., 65"
                                            className="w-full rounded-lg border-gray-200"
                                            value={formData.age_max_years ?? ''}
                                            onChange={e => setFormData({ ...formData, age_max_years: e.target.value ? parseFloat(e.target.value) : null })}
                                        />
                                    </div>
                                    <div>
                                        <label className="block text-sm font-medium mb-1">Min Value</label>
                                        <input
                                            type="number"
                                            step="0.01"
                                            placeholder="e.g., 3.5"
                                            className="w-full rounded-lg border-gray-200"
                                            value={formData.min ?? ''}
                                            onChange={e => setFormData({ ...formData, min: e.target.value ? parseFloat(e.target.value) : null })}
                                        />
                                    </div>
                                    <div>
                                        <label className="block text-sm font-medium mb-1">Max Value</label>
                                        <input
                                            type="number"
                                            step="0.01"
                                            placeholder="e.g., 5.5"
                                            className="w-full rounded-lg border-gray-200"
                                            value={formData.max ?? ''}
                                            onChange={e => setFormData({ ...formData, max: e.target.value ? parseFloat(e.target.value) : null })}
                                        />
                                    </div>
                                    <div className="col-span-2">
                                        <label className="block text-sm font-medium mb-1">Source</label>
                                        <input
                                            type="text"
                                            placeholder="e.g., WHO Guidelines 2023"
                                            className="w-full rounded-lg border-gray-200"
                                            value={formData.source ?? ''}
                                            onChange={e => setFormData({ ...formData, source: e.target.value || null })}
                                        />
                                    </div>
                                </div>
                                <div className="flex justify-end gap-2">
                                    <button
                                        onClick={() => {
                                            setIsCreating(false)
                                            resetForm()
                                        }}
                                        className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg"
                                    >
                                        Cancel
                                    </button>
                                    <button
                                        onClick={() => createMutation.mutate()}
                                        disabled={!formData.category || createMutation.isPending}
                                        className="bg-green-600 text-white px-4 py-2 rounded-lg disabled:opacity-50 hover:bg-green-700"
                                    >
                                        {createMutation.isPending ? 'Saving...' : 'Save Range'}
                                    </button>
                                </div>
                            </div>
                        </div>
                    )}

                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                        <div className="overflow-x-auto">
                            <table className="w-full text-left text-sm text-gray-600">
                                <thead className="bg-gray-50 border-b border-gray-200 font-medium text-gray-900">
                                    <tr>
                                        <th className="px-6 py-4">Category</th>
                                        <th className="px-6 py-4">Sex</th>
                                        <th className="px-6 py-4">Age Range</th>
                                        <th className="px-6 py-4">Reference Range</th>
                                        <th className="px-6 py-4">Source</th>
                                        <th className="px-6 py-4 text-right">Actions</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-gray-100">
                                    {rangesLoading ? (
                                        <tr>
                                            <td colSpan={6} className="px-6 py-8 text-center text-gray-400">
                                                Loading ranges...
                                            </td>
                                        </tr>
                                    ) : ranges?.length === 0 ? (
                                        <tr>
                                            <td colSpan={6} className="px-6 py-8 text-center text-gray-400">
                                                No reference ranges defined for this indicator.
                                            </td>
                                        </tr>
                                    ) : (
                                        ranges?.map((range) => (
                                            <tr key={range.id} className="hover:bg-gray-50 transition-colors">
                                                {editingId === range.id ? (
                                                    <>
                                                        <td className="px-6 py-3">
                                                            <input
                                                                type="text"
                                                                className="w-full rounded border-gray-200 text-sm"
                                                                value={editFormData.category ?? range.category}
                                                                onChange={e => setEditFormData({ ...editFormData, category: e.target.value })}
                                                            />
                                                        </td>
                                                        <td className="px-6 py-3">
                                                            <select
                                                                className="w-full rounded border-gray-200 text-sm"
                                                                value={editFormData.sex ?? range.sex}
                                                                onChange={e => setEditFormData({ ...editFormData, sex: e.target.value as 'MALE' | 'FEMALE' | 'BOTH' })}
                                                            >
                                                                <option value="BOTH">Both</option>
                                                                <option value="MALE">Male</option>
                                                                <option value="FEMALE">Female</option>
                                                            </select>
                                                        </td>
                                                        <td className="px-6 py-3">
                                                            <div className="flex gap-1 items-center">
                                                                <input
                                                                    type="number"
                                                                    step="0.1"
                                                                    placeholder="Min"
                                                                    className="w-16 rounded border-gray-200 text-sm"
                                                                    value={editFormData.age_min_years ?? range.age_min_years ?? ''}
                                                                    onChange={e => setEditFormData({ ...editFormData, age_min_years: e.target.value ? parseFloat(e.target.value) : null })}
                                                                />
                                                                <span>-</span>
                                                                <input
                                                                    type="number"
                                                                    step="0.1"
                                                                    placeholder="Max"
                                                                    className="w-16 rounded border-gray-200 text-sm"
                                                                    value={editFormData.age_max_years ?? range.age_max_years ?? ''}
                                                                    onChange={e => setEditFormData({ ...editFormData, age_max_years: e.target.value ? parseFloat(e.target.value) : null })}
                                                                />
                                                            </div>
                                                        </td>
                                                        <td className="px-6 py-3">
                                                            <div className="flex gap-1 items-center">
                                                                <input
                                                                    type="number"
                                                                    step="0.01"
                                                                    placeholder="Min"
                                                                    className="w-20 rounded border-gray-200 text-sm"
                                                                    value={editFormData.min ?? range.min ?? ''}
                                                                    onChange={e => setEditFormData({ ...editFormData, min: e.target.value ? parseFloat(e.target.value) : null })}
                                                                />
                                                                <span>-</span>
                                                                <input
                                                                    type="number"
                                                                    step="0.01"
                                                                    placeholder="Max"
                                                                    className="w-20 rounded border-gray-200 text-sm"
                                                                    value={editFormData.max ?? range.max ?? ''}
                                                                    onChange={e => setEditFormData({ ...editFormData, max: e.target.value ? parseFloat(e.target.value) : null })}
                                                                />
                                                            </div>
                                                        </td>
                                                        <td className="px-6 py-3">
                                                            <input
                                                                type="text"
                                                                className="w-full rounded border-gray-200 text-sm"
                                                                value={editFormData.source ?? range.source ?? ''}
                                                                onChange={e => setEditFormData({ ...editFormData, source: e.target.value || null })}
                                                            />
                                                        </td>
                                                        <td className="px-6 py-3 text-right">
                                                            <div className="flex gap-1 justify-end">
                                                                <button
                                                                    onClick={handleUpdate}
                                                                    disabled={updateMutation.isPending}
                                                                    className="text-green-600 hover:bg-green-50 p-1 rounded text-lg"
                                                                    title="Save"
                                                                >
                                                                    ✓
                                                                </button>
                                                                <button
                                                                    onClick={cancelEdit}
                                                                    className="text-gray-400 hover:bg-gray-50 p-1 rounded"
                                                                    title="Cancel"
                                                                >
                                                                    <X size={16} />
                                                                </button>
                                                            </div>
                                                        </td>
                                                    </>
                                                ) : (
                                                    <>
                                                        <td className="px-6 py-4 font-medium text-gray-900">{range.category}</td>
                                                        <td className="px-6 py-4">
                                                            <span className={`px-2 py-1 rounded text-xs font-medium ${
                                                                range.sex === 'MALE' ? 'bg-blue-100 text-blue-700' :
                                                                range.sex === 'FEMALE' ? 'bg-pink-100 text-pink-700' :
                                                                'bg-gray-100 text-gray-700'
                                                            }`}>
                                                                {range.sex}
                                                            </span>
                                                        </td>
                                                        <td className="px-6 py-4 text-sm">
                                                            {range.age_min_years !== null || range.age_max_years !== null ? (
                                                                <>
                                                                    {range.age_min_years ?? '—'} - {range.age_max_years ?? '—'} years
                                                                </>
                                                            ) : '—'}
                                                        </td>
                                                        <td className="px-6 py-4 font-medium text-green-700">
                                                            {range.min !== null || range.max !== null ? (
                                                                <>
                                                                    {range.min ?? '—'} - {range.max ?? '—'}
                                                                </>
                                                            ) : '—'}
                                                        </td>
                                                        <td className="px-6 py-4 text-sm text-gray-500">{range.source || '—'}</td>
                                                        <td className="px-6 py-4 text-right">
                                                            <div className="flex gap-1 justify-end">
                                                                <button
                                                                    onClick={() => startEdit(range)}
                                                                    className="text-gray-400 hover:text-blue-600 transition-colors bg-transparent hover:bg-blue-50 p-1 rounded"
                                                                    title="Edit"
                                                                >
                                                                    <Edit2 size={16} />
                                                                </button>
                                                                <button
                                                                    onClick={() => handleDeleteClick(range)}
                                                                    className="text-gray-400 hover:text-red-600 transition-colors bg-transparent hover:bg-red-50 p-1 rounded"
                                                                    title="Delete"
                                                                >
                                                                    <Trash2 size={16} />
                                                                </button>
                                                            </div>
                                                        </td>
                                                    </>
                                                )}
                                            </tr>
                                        ))
                                    )}
                                </tbody>
                            </table>
                        </div>
                    </div>
                </div>
            )}
        </div>
    )
}

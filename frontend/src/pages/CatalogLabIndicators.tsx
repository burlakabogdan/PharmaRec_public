import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type LabIndicatorCreate, type LabIndicatorUpdate } from '../api/client'
import { Trash2, Plus, Edit2, X } from 'lucide-react'

export function CatalogLabIndicators() {
    const queryClient = useQueryClient()
    const [page, setPage] = useState(0)
    const LIMIT = 20

    const { data: indicators, isLoading } = useQuery({
        queryKey: ['lab_indicators', page],
        queryFn: () => api.getLabIndicators(LIMIT, page * LIMIT)
    })

    // Fetch lab units for dropdown
    const { data: labUnits } = useQuery({
        queryKey: ['lab_units'],
        queryFn: () => api.getLabUnits(1000, 0)
    })

    // Create State
    const [isCreating, setIsCreating] = useState(false)
    const [formData, setFormData] = useState<LabIndicatorCreate>({
        code: '',
        name: '',
        loinc_code: '',
        synonyms: [],
        description: '',
        default_unit_id: null,
        critical_low: null,
        critical_high: null
    })

    const createMutation = useMutation({
        mutationFn: () => api.createLabIndicator(formData),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['lab_indicators'] })
            setIsCreating(false)
            setFormData({
                code: '',
                name: '',
                loinc_code: '',
                synonyms: [],
                description: '',
                default_unit_id: null,
                critical_low: null,
                critical_high: null
            })
        }
    })

    const [editingId, setEditingId] = useState<number | null>(null)
    const [editFormData, setEditFormData] = useState<LabIndicatorUpdate>({})

    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
    const [deleteConfirmName, setDeleteConfirmName] = useState<string>('')

    const updateMutation = useMutation({
        mutationFn: ({ id, data }: { id: number; data: LabIndicatorUpdate }) =>
            fetch(`/api/v1/catalog/lab_indicators/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            }).then(r => r.json()),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['lab_indicators'] })
            setEditingId(null)
            setEditFormData({})
        }
    })

    const deleteMutation = useMutation({
        mutationFn: api.deleteLabIndicator,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['lab_indicators'] })
            setDeleteConfirmId(null)
            setDeleteConfirmName('')
        }
    })

    const handleDeleteClick = (indicator: any) => {
        setDeleteConfirmId(indicator.id)
        setDeleteConfirmName(indicator.name)
    }

    const confirmDelete = () => {
        if (deleteConfirmId !== null) {
            deleteMutation.mutate(deleteConfirmId)
        }
    }

    const startEdit = (indicator: any) => {
        setEditingId(indicator.id)
        setEditFormData({
            code: indicator.code,
            name: indicator.name,
            loinc_code: indicator.loinc_code,
            default_unit_id: indicator.default_unit_id,
            critical_low: indicator.critical_low,
            critical_high: indicator.critical_high
        })
    }

    const cancelEdit = () => {
        setEditingId(null)
        setEditFormData({})
    }

    const handleUpdate = () => {
        if (editingId !== null) {
            updateMutation.mutate({ id: editingId, data: editFormData })
        }
    }

    // Lab Unit creation state
    const [isCreatingUnit, setIsCreatingUnit] = useState(false)
    const [newUnitSymbol, setNewUnitSymbol] = useState('')
    const [newUnitName, setNewUnitName] = useState('')

    const createUnitMutation = useMutation({
        mutationFn: () => api.createLabUnit({ symbol: newUnitSymbol, name: newUnitName }),
        onSuccess: (newUnit) => {
            queryClient.invalidateQueries({ queryKey: ['lab_units'] })
            setFormData({ ...formData, default_unit_id: newUnit.id })
            setIsCreatingUnit(false)
            setNewUnitSymbol('')
            setNewUnitName('')
        }
    })

    return (
        <div className="space-y-6">
            <header className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900">Lab Indicators Catalog</h1>
                    <p className="text-gray-500 mt-2">Manage laboratory test indicators and biomarkers.</p>
                </div>
                <button
                    onClick={() => setIsCreating(true)}
                    className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium flex items-center gap-2 transition-colors"
                >
                    <Plus size={18} /> Add Indicator
                </button>
            </header>

            {/* Delete Confirmation Modal */}
            {deleteConfirmId !== null && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-md w-full">
                        <h3 className="font-semibold text-xl text-gray-900 mb-4">Confirm Delete</h3>
                        <p className="text-gray-600 mb-6">
                            Are you sure you want to delete <strong>{deleteConfirmName}</strong>?
                            <br />
                            This action cannot be undone.
                        </p>
                        <div className="flex justify-end gap-2">
                            <button
                                onClick={() => {
                                    setDeleteConfirmId(null)
                                    setDeleteConfirmName('')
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

            {/* Create Modal */}
            {isCreating && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                        <h3 className="font-semibold text-xl text-gray-900 mb-4">Add New Lab Indicator</h3>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                            <div>
                                <label className="block text-sm font-medium mb-1">Code *</label>
                                <input
                                    type="text"
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.code}
                                    onChange={e => setFormData({ ...formData, code: e.target.value })}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">Name *</label>
                                <input
                                    type="text"
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.name}
                                    onChange={e => setFormData({ ...formData, name: e.target.value })}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">LOINC Code</label>
                                <input
                                    type="text"
                                    placeholder="e.g., 2823-3"
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.loinc_code || ''}
                                    onChange={e => setFormData({ ...formData, loinc_code: e.target.value })}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">Default Unit</label>
                                <div className="flex gap-2">
                                    <select
                                        className="flex-1 rounded-lg border-gray-200"
                                        value={formData.default_unit_id || ''}
                                        onChange={e => setFormData({ ...formData, default_unit_id: parseInt(e.target.value) || null })}
                                    >
                                        <option value="">-- Select Unit --</option>
                                        {labUnits?.map(unit => (
                                            <option key={unit.id} value={unit.id}>
                                                {unit.symbol} ({unit.name})
                                            </option>
                                        ))}
                                    </select>
                                    <button
                                        type="button"
                                        onClick={() => setIsCreatingUnit(true)}
                                        className="px-3 py-2 bg-green-600 hover:bg-green-700 text-white rounded-lg text-sm font-medium flex items-center"
                                        title="Add new unit"
                                    >
                                        <Plus size={16} />
                                    </button>
                                </div>
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">Critical Low</label>
                                <input
                                    type="number"
                                    step="0.01"
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.critical_low || ''}
                                    onChange={e => setFormData({ ...formData, critical_low: parseFloat(e.target.value) || null })}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">Critical High</label>
                                <input
                                    type="number"
                                    step="0.01"
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.critical_high || ''}
                                    onChange={e => setFormData({ ...formData, critical_high: parseFloat(e.target.value) || null })}
                                />
                            </div>
                            <div className="col-span-2">
                                <label className="block text-sm font-medium mb-1">Description</label>
                                <textarea
                                    rows={3}
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.description || ''}
                                    onChange={e => setFormData({ ...formData, description: e.target.value })}
                                />
                            </div>
                        </div>
                        <div className="flex justify-end gap-2">
                            <button onClick={() => setIsCreating(false)} className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg">Cancel</button>
                            <button
                                onClick={() => createMutation.mutate()}
                                disabled={!formData.code || !formData.name || createMutation.isPending}
                                className="bg-blue-600 text-white px-4 py-2 rounded-lg disabled:opacity-50"
                            >
                                {createMutation.isPending ? 'Saving...' : 'Save Indicator'}
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Quick Lab Unit Creation Modal */}
            {isCreatingUnit && (
                <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-[60] p-4">
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-md w-full">
                        <h3 className="font-semibold text-lg text-gray-900 mb-4">Add New Lab Unit</h3>
                        <div className="space-y-3 mb-4">
                            <div>
                                <label className="block text-sm font-medium mb-1">Symbol *</label>
                                <input
                                    type="text"
                                    placeholder="e.g., mmol/L"
                                    className="w-full rounded-lg border-gray-200"
                                    value={newUnitSymbol}
                                    onChange={e => setNewUnitSymbol(e.target.value)}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">Name *</label>
                                <input
                                    type="text"
                                    placeholder="e.g., Millimoles per Liter"
                                    className="w-full rounded-lg border-gray-200"
                                    value={newUnitName}
                                    onChange={e => setNewUnitName(e.target.value)}
                                />
                            </div>
                        </div>
                        <div className="flex justify-end gap-2">
                            <button onClick={() => setIsCreatingUnit(false)} className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg">Cancel</button>
                            <button
                                onClick={() => createUnitMutation.mutate()}
                                disabled={!newUnitSymbol || !newUnitName || createUnitMutation.isPending}
                                className="bg-green-600 text-white px-4 py-2 rounded-lg disabled:opacity-50 hover:bg-green-700"
                            >
                                {createUnitMutation.isPending ? 'Creating...' : 'Create Unit'}
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* List */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm text-gray-600">
                        <thead className="bg-gray-50 border-b border-gray-200 font-medium text-gray-900">
                            <tr>
                                <th className="px-6 py-4">ID</th>
                                <th className="px-6 py-4">Code</th>
                                <th className="px-6 py-4">Name</th>
                                <th className="px-6 py-4">LOINC</th>
                                <th className="px-6 py-4">Critical Range</th>
                                <th className="px-6 py-4 text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                            {isLoading ? (
                                <tr><td colSpan={6} className="px-6 py-8 text-center text-gray-400">Loading indicators...</td></tr>
                            ) : indicators?.length === 0 ? (
                                <tr><td colSpan={6} className="px-6 py-8 text-center text-gray-400">No indicators found.</td></tr>
                            ) : (
                                indicators?.map((indicator) => (
                                    <tr key={indicator.id} className="hover:bg-gray-50 transition-colors">
                                        {editingId === indicator.id ? (
                                            <>
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{indicator.id}</td>
                                                <td className="px-6 py-3">
                                                    <input
                                                        type="text"
                                                        className="w-full rounded border-gray-200 text-sm"
                                                        value={editFormData.code ?? indicator.code}
                                                        onChange={e => setEditFormData({ ...editFormData, code: e.target.value })}
                                                    />
                                                </td>
                                                <td className="px-6 py-3">
                                                    <input
                                                        type="text"
                                                        className="w-full rounded border-gray-200 text-sm"
                                                        value={editFormData.name ?? indicator.name}
                                                        onChange={e => setEditFormData({ ...editFormData, name: e.target.value })}
                                                    />
                                                </td>
                                                <td className="px-6 py-3">
                                                    <input
                                                        type="text"
                                                        className="w-full rounded border-gray-200 text-sm"
                                                        value={editFormData.loinc_code ?? indicator.loinc_code ?? ''}
                                                        onChange={e => setEditFormData({ ...editFormData, loinc_code: e.target.value || null })}
                                                    />
                                                </td>
                                                <td className="px-6 py-3">
                                                    <div className="flex gap-1">
                                                        <input
                                                            type="number"
                                                            step="0.01"
                                                            placeholder="Low"
                                                            className="w-16 rounded border-gray-200 text-xs"
                                                            value={editFormData.critical_low ?? indicator.critical_low ?? ''}
                                                            onChange={e => setEditFormData({ ...editFormData, critical_low: e.target.value ? parseFloat(e.target.value) : null })}
                                                        />
                                                        <input
                                                            type="number"
                                                            step="0.01"
                                                            placeholder="High"
                                                            className="w-16 rounded border-gray-200 text-xs"
                                                            value={editFormData.critical_high ?? indicator.critical_high ?? ''}
                                                            onChange={e => setEditFormData({ ...editFormData, critical_high: e.target.value ? parseFloat(e.target.value) : null })}
                                                        />
                                                    </div>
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
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{indicator.id}</td>
                                                <td className="px-6 py-3 font-medium text-gray-900">{indicator.code}</td>
                                                <td className="px-6 py-3">{indicator.name}</td>
                                                <td className="px-6 py-3 text-xs font-mono text-blue-600">{indicator.loinc_code || '—'}</td>
                                                <td className="px-6 py-3 text-xs">
                                                    {indicator.critical_low !== null || indicator.critical_high !== null ? (
                                                        <span className="text-red-600">
                                                            {indicator.critical_low !== null ? `< ${indicator.critical_low}` : ''}
                                                            {indicator.critical_low !== null && indicator.critical_high !== null ? ' | ' : ''}
                                                            {indicator.critical_high !== null ? `> ${indicator.critical_high}` : ''}
                                                        </span>
                                                    ) : '—'}
                                                </td>
                                                <td className="px-6 py-3 text-right">
                                                    <div className="flex gap-1 justify-end">
                                                        <button
                                                            onClick={() => startEdit(indicator)}
                                                            className="text-gray-400 hover:text-blue-600 transition-colors bg-transparent hover:bg-blue-50 p-1 rounded"
                                                            title="Edit"
                                                        >
                                                            <Edit2 size={16} />
                                                        </button>
                                                        <button
                                                            onClick={() => handleDeleteClick(indicator)}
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
                {/* Pagination */}
                <div className="p-4 border-t border-gray-100 flex justify-between items-center text-sm text-gray-500">
                    <button
                        disabled={page === 0}
                        onClick={() => setPage(p => p - 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Previous</button>
                    <span>Page {page + 1}</span>
                    <button
                        disabled={!indicators || indicators.length < LIMIT}
                        onClick={() => setPage(p => p + 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Next</button>
                </div>
            </div>
        </div>
    )
}

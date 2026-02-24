import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type LabUnitUpdate } from '../api/client'
import { Trash2, Plus, Edit2, X } from 'lucide-react'

export function CatalogLabUnits() {
    const queryClient = useQueryClient()
    const [page, setPage] = useState(0)
    const LIMIT = 20

    const { data: units, isLoading } = useQuery({
        queryKey: ['lab_units', page],
        queryFn: () => api.getLabUnits(LIMIT, page * LIMIT)
    })

    // Create State
    const [isCreating, setIsCreating] = useState(false)
    const [symbol, setSymbol] = useState('')
    const [name, setName] = useState('')

    const createMutation = useMutation({
        mutationFn: () => api.createLabUnit({ symbol, name }),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['lab_units'] })
            setIsCreating(false)
            setSymbol('')
            setName('')
        }
    })

    const [editingId, setEditingId] = useState<number | null>(null)
    const [editFormData, setEditFormData] = useState<LabUnitUpdate>({})

    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
    const [deleteConfirmName, setDeleteConfirmName] = useState<string>('')

    const updateMutation = useMutation({
        mutationFn: ({ id, data }: { id: number; data: LabUnitUpdate }) =>
            fetch(`/api/v1/catalog/lab_units/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            }).then(r => r.json()),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['lab_units'] })
            setEditingId(null)
            setEditFormData({})
        }
    })

    const deleteMutation = useMutation({
        mutationFn: api.deleteLabUnit,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['lab_units'] })
            setDeleteConfirmId(null)
            setDeleteConfirmName('')
        }
    })

    const handleDeleteClick = (unit: any) => {
        setDeleteConfirmId(unit.id)
        setDeleteConfirmName(unit.name)
    }

    const confirmDelete = () => {
        if (deleteConfirmId !== null) {
            deleteMutation.mutate(deleteConfirmId)
        }
    }

    const startEdit = (unit: any) => {
        setEditingId(unit.id)
        setEditFormData({
            symbol: unit.symbol,
            name: unit.name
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

    // Fetch lab indicators to show which ones use each unit
    const { data: allIndicators } = useQuery({
        queryKey: ['lab_indicators_all'],
        queryFn: () => api.getLabIndicators(1000, 0)
    })

    // Helper to get indicators using a specific unit
    const getIndicatorsForUnit = (unitId: number) => {
        return allIndicators?.filter(ind => ind.default_unit_id === unitId) || []
    }

    return (
        <div className="space-y-6">
            <header className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900">Lab Units Catalog</h1>
                    <p className="text-gray-500 mt-2">Manage measurement units for laboratory tests.</p>
                </div>
                <button
                    onClick={() => setIsCreating(true)}
                    className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium flex items-center gap-2 transition-colors"
                >
                    <Plus size={18} /> Add Unit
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
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-md w-full">
                        <h3 className="font-semibold text-xl text-gray-900 mb-4">Add New Lab Unit</h3>
                        <div className="space-y-4 mb-4">
                            <div>
                                <label className="block text-sm font-medium mb-1">Symbol *</label>
                                <input
                                    type="text"
                                    placeholder="e.g., mmol/L"
                                    className="w-full rounded-lg border-gray-200"
                                    value={symbol}
                                    onChange={e => setSymbol(e.target.value)}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">Name *</label>
                                <input
                                    type="text"
                                    placeholder="e.g., Millimoles per Liter"
                                    className="w-full rounded-lg border-gray-200"
                                    value={name}
                                    onChange={e => setName(e.target.value)}
                                />
                            </div>
                        </div>
                        <div className="flex justify-end gap-2">
                            <button onClick={() => setIsCreating(false)} className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg">Cancel</button>
                            <button
                                onClick={() => createMutation.mutate()}
                                disabled={!symbol || !name || createMutation.isPending}
                                className="bg-blue-600 text-white px-4 py-2 rounded-lg disabled:opacity-50"
                            >
                                {createMutation.isPending ? 'Saving...' : 'Save Unit'}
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
                                <th className="px-6 py-4">Symbol</th>
                                <th className="px-6 py-4">Name</th>
                                <th className="px-6 py-4">Used by Indicators</th>
                                <th className="px-6 py-4 text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                            {isLoading ? (
                                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-400">Loading units...</td></tr>
                            ) : units?.length === 0 ? (
                                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-400">No units found.</td></tr>
                            ) : (
                                units?.map((unit) => {
                                    const indicators = getIndicatorsForUnit(unit.id)
                                    return (
                                        <tr key={unit.id} className="hover:bg-gray-50 transition-colors">
                                            {editingId === unit.id ? (
                                                <>
                                                    <td className="px-6 py-3 font-mono text-xs text-gray-400">#{unit.id}</td>
                                                    <td className="px-6 py-3">
                                                        <input
                                                            type="text"
                                                            className="w-full rounded border-gray-200 text-sm font-mono"
                                                            value={editFormData.symbol ?? unit.symbol}
                                                            onChange={e => setEditFormData({ ...editFormData, symbol: e.target.value })}
                                                        />
                                                    </td>
                                                    <td className="px-6 py-3">
                                                        <input
                                                            type="text"
                                                            className="w-full rounded border-gray-200 text-sm"
                                                            value={editFormData.name ?? unit.name}
                                                            onChange={e => setEditFormData({ ...editFormData, name: e.target.value })}
                                                        />
                                                    </td>
                                                    <td className="px-6 py-3">
                                                        {indicators.length > 0 ? (
                                                            <div className="flex flex-wrap gap-1">
                                                                {indicators.map(ind => (
                                                                    <span key={ind.id} className="inline-block px-2 py-0.5 bg-blue-50 text-blue-700 rounded text-xs">
                                                                        {ind.name}
                                                                    </span>
                                                                ))}
                                                            </div>
                                                        ) : (
                                                            <span className="text-gray-400 text-xs">—</span>
                                                        )}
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
                                                    <td className="px-6 py-3 font-mono text-xs text-gray-400">#{unit.id}</td>
                                                    <td className="px-6 py-3 font-medium text-gray-900 font-mono">{unit.symbol}</td>
                                                    <td className="px-6 py-3">{unit.name}</td>
                                                    <td className="px-6 py-3">
                                                        {indicators.length > 0 ? (
                                                            <div className="flex flex-wrap gap-1">
                                                                {indicators.map(ind => (
                                                                    <span key={ind.id} className="inline-block px-2 py-0.5 bg-blue-50 text-blue-700 rounded text-xs">
                                                                        {ind.name}
                                                                    </span>
                                                                ))}
                                                            </div>
                                                        ) : (
                                                            <span className="text-gray-400 text-xs">—</span>
                                                        )}
                                                    </td>
                                                    <td className="px-6 py-3 text-right">
                                                        <div className="flex gap-1 justify-end">
                                                            <button
                                                                onClick={() => startEdit(unit)}
                                                                className="text-gray-400 hover:text-blue-600 transition-colors bg-transparent hover:bg-blue-50 p-1 rounded"
                                                                title="Edit"
                                                            >
                                                                <Edit2 size={16} />
                                                            </button>
                                                            <button
                                                                onClick={() => handleDeleteClick(unit)}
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
                                    )
                                })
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
                        disabled={!units || units.length < LIMIT}
                        onClick={() => setPage(p => p + 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Next</button>
                </div>
            </div>
        </div>
    )
}

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type DrugUpdate } from '../api/client'
import { Trash2, Plus, Edit2, X } from 'lucide-react'

export function CatalogDrugs() {
    const queryClient = useQueryClient()
    const [page, setPage] = useState(0)
    const LIMIT = 50

    const { data: drugs, isLoading } = useQuery({
        queryKey: ['drugs', page],
        queryFn: () => api.getDrugs(LIMIT, page * LIMIT)
    })

    // Create Drug State
    const [isCreating, setIsCreating] = useState(false)
    const [newName, setNewName] = useState('')
    const [newSynonyms, setNewSynonyms] = useState('')

    // Edit State
    const [editingId, setEditingId] = useState<number | null>(null)
    const [editFormData, setEditFormData] = useState<{ name: string; synonyms: string }>({
        name: '',
        synonyms: ''
    })

    // Delete confirmation state
    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
    const [deleteConfirmName, setDeleteConfirmName] = useState<string>('')

    const createMutation = useMutation({
        mutationFn: () => api.createDrug(newName, newSynonyms.split(',').map(s => s.trim()).filter(Boolean)),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['drugs'] })
            setIsCreating(false)
            setNewName('')
            setNewSynonyms('')
        }
    })

    const updateMutation = useMutation({
        mutationFn: ({ id, data }: { id: number; data: DrugUpdate }) =>
            fetch(`/api/v1/catalog/drugs/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            }).then(r => r.json()),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['drugs'] })
            setEditingId(null)
            setEditFormData({ name: '', synonyms: '' })
        }
    })

    const deleteMutation = useMutation({
        mutationFn: api.deleteDrug,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['drugs'] })
            setDeleteConfirmId(null)
            setDeleteConfirmName('')
        }
    })

    const handleDeleteClick = (drug: any) => {
        setDeleteConfirmId(drug.id)
        setDeleteConfirmName(drug.name)
    }

    const confirmDelete = () => {
        if (deleteConfirmId !== null) {
            deleteMutation.mutate(deleteConfirmId)
        }
    }

    const startEdit = (drug: any) => {
        setEditingId(drug.id)
        setEditFormData({
            name: drug.name,
            synonyms: drug.synonyms?.join(', ') || ''
        })
    }

    const cancelEdit = () => {
        setEditingId(null)
        setEditFormData({ name: '', synonyms: '' })
    }

    const handleUpdate = () => {
        if (editingId !== null) {
            const synonymsArray = editFormData.synonyms
                .split(',')
                .map(s => s.trim())
                .filter(Boolean)
            updateMutation.mutate({
                id: editingId,
                data: {
                    name: editFormData.name || undefined,
                    synonyms: synonymsArray.length > 0 ? synonymsArray : undefined
                }
            })
        }
    }

    return (
        <div className="space-y-6">
            <header className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900">Drugs Catalog</h1>
                    <p className="text-gray-500 mt-2">Manage pharmaceutical entities and synonyms.</p>
                </div>
                <button
                    onClick={() => setIsCreating(true)}
                    className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium flex items-center gap-2 transition-colors"
                >
                    <Plus size={18} /> Add Drug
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

            {/* Create Modal/Inline Form */}
            {isCreating && (
                <div className="bg-white p-6 rounded-xl border border-blue-100 shadow-sm animate-in fade-in slide-in-from-top-2">
                    <h3 className="font-semibold text-gray-900 mb-4">Add New Drug</h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                        <input
                            type="text"
                            placeholder="Drug Name (e.g. Metformin)"
                            className="rounded-lg border-gray-200"
                            value={newName}
                            onChange={e => setNewName(e.target.value)}
                        />
                        <input
                            type="text"
                            placeholder="Synonyms (comma separated)"
                            className="rounded-lg border-gray-200"
                            value={newSynonyms}
                            onChange={e => setNewSynonyms(e.target.value)}
                        />
                    </div>
                    <div className="flex justify-end gap-2">
                        <button onClick={() => setIsCreating(false)} className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg">Cancel</button>
                        <button
                            onClick={() => createMutation.mutate()}
                            disabled={!newName || createMutation.isPending}
                            className="bg-blue-600 text-white px-4 py-2 rounded-lg disabled:opacity-50"
                        >
                            {createMutation.isPending ? 'Saving...' : 'Save Drug'}
                        </button>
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
                                <th className="px-6 py-4">Name</th>
                                <th className="px-6 py-4">Synonyms</th>
                                <th className="px-6 py-4 text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                            {isLoading ? (
                                <tr><td colSpan={4} className="px-6 py-8 text-center text-gray-400">Loading catalog...</td></tr>
                            ) : drugs?.length === 0 ? (
                                <tr><td colSpan={4} className="px-6 py-8 text-center text-gray-400">No drugs found.</td></tr>
                            ) : (
                                drugs?.map((drug) => (
                                    <tr key={drug.id} className="hover:bg-gray-50 transition-colors">
                                        {editingId === drug.id ? (
                                            <>
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{drug.id}</td>
                                                <td className="px-6 py-3">
                                                    <input
                                                        type="text"
                                                        className="w-full rounded border-gray-200 text-sm"
                                                        value={editFormData.name}
                                                        onChange={e => setEditFormData({ ...editFormData, name: e.target.value })}
                                                    />
                                                </td>
                                                <td className="px-6 py-3">
                                                    <input
                                                        type="text"
                                                        className="w-full rounded border-gray-200 text-sm"
                                                        placeholder="Comma separated"
                                                        value={editFormData.synonyms}
                                                        onChange={e => setEditFormData({ ...editFormData, synonyms: e.target.value })}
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
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{drug.id}</td>
                                                <td className="px-6 py-3 font-medium text-gray-900">{drug.name}</td>
                                                <td className="px-6 py-3">
                                                    {drug.synonyms?.map(s => (
                                                        <span key={s} className="inline-block bg-slate-100 text-slate-600 text-xs px-2 py-0.5 rounded mr-1">
                                                            {s}
                                                        </span>
                                                    ))}
                                                </td>
                                                <td className="px-6 py-3 text-right">
                                                    <div className="flex gap-1 justify-end">
                                                        <button
                                                            onClick={() => startEdit(drug)}
                                                            className="text-gray-400 hover:text-blue-600 transition-colors bg-transparent hover:bg-blue-50 p-1 rounded"
                                                            title="Edit"
                                                        >
                                                            <Edit2 size={16} />
                                                        </button>
                                                        <button
                                                            onClick={() => handleDeleteClick(drug)}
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
                {/* Pagination (Simple) */}
                <div className="p-4 border-t border-gray-100 flex justify-between items-center text-sm text-gray-500">
                    <button
                        disabled={page === 0}
                        onClick={() => setPage(p => p - 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Previous</button>
                    <span>Page {page + 1}</span>
                    <button
                        disabled={!drugs || drugs.length < LIMIT}
                        onClick={() => setPage(p => p + 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Next</button>
                </div>
            </div>
        </div>
    )
}

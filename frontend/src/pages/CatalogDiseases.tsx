import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type DiseaseUpdate } from '../api/client'
import { Plus, Edit2, Trash2, X } from 'lucide-react'

export function CatalogDiseases() {
    const queryClient = useQueryClient()
    const [page, setPage] = useState(0)
    const LIMIT = 50

    const { data: diseases, isLoading } = useQuery({
        queryKey: ['diseases', page],
        queryFn: () => api.getDiseases(LIMIT, page * LIMIT)
    })

    const [isCreating, setIsCreating] = useState(false)
    const [newName, setNewName] = useState('')
    const [newCode, setNewCode] = useState('')

    const [editingId, setEditingId] = useState<number | null>(null)
    const [editFormData, setEditFormData] = useState<{ name: string; icd10_code: string }>({
        name: '',
        icd10_code: ''
    })

    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
    const [deleteConfirmName, setDeleteConfirmName] = useState<string>('')

    const createMutation = useMutation({
        mutationFn: () => api.createDisease(newName, newCode || undefined),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['diseases'] })
            setIsCreating(false)
            setNewName('')
            setNewCode('')
        }
    })

    const updateMutation = useMutation({
        mutationFn: ({ id, data }: { id: number; data: DiseaseUpdate }) => api.updateDisease(id, data),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['diseases'] })
            setEditingId(null)
            setEditFormData({ name: '', icd10_code: '' })
        }
    })

    const deleteMutation = useMutation({
        mutationFn: api.deleteDisease,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['diseases'] })
            setDeleteConfirmId(null)
            setDeleteConfirmName('')
        }
    })

    const startEdit = (disease: any) => {
        setEditingId(disease.id)
        setEditFormData({
            name: disease.name,
            icd10_code: disease.icd10_code || ''
        })
    }

    const cancelEdit = () => {
        setEditingId(null)
        setEditFormData({ name: '', icd10_code: '' })
    }

    const handleUpdate = () => {
        if (editingId !== null) {
            updateMutation.mutate({
                id: editingId,
                data: {
                    name: editFormData.name || undefined,
                    icd10_code: editFormData.icd10_code || undefined
                }
            })
        }
    }

    const confirmDelete = () => {
        if (deleteConfirmId !== null) {
            deleteMutation.mutate(deleteConfirmId)
        }
    }

    return (
        <div className="space-y-6">
            <header className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900">Diseases Catalog</h1>
                    <p className="text-gray-500 mt-2">Manage diseases with ICD-10 codes.</p>
                </div>
                <button
                    onClick={() => setIsCreating(true)}
                    className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium flex items-center gap-2 transition-colors"
                >
                    <Plus size={18} /> Add Disease
                </button>
            </header>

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

            {isCreating && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-xl w-full">
                        <div className="flex items-start justify-between mb-4">
                            <div>
                                <h3 className="font-semibold text-gray-900 text-xl">Add New Disease</h3>
                                <p className="text-sm text-gray-500">Provide a name and optional ICD-10 code.</p>
                            </div>
                            <button
                                onClick={() => setIsCreating(false)}
                                className="text-gray-400 hover:text-gray-600"
                                aria-label="Close"
                            >
                                <X size={18} />
                            </button>
                        </div>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-gray-500">Name</label>
                                <input
                                    type="text"
                                    placeholder="Disease Name (e.g. Hypertension)"
                                    className="rounded-lg border-gray-200"
                                    value={newName}
                                    onChange={e => setNewName(e.target.value)}
                                />
                            </div>
                            <div className="space-y-1">
                                <label className="text-xs font-medium text-gray-500">ICD-10 Code</label>
                                <input
                                    type="text"
                                    placeholder="ICD-10 Code (e.g. I10)"
                                    className="rounded-lg border-gray-200"
                                    value={newCode}
                                    onChange={e => setNewCode(e.target.value)}
                                />
                            </div>
                        </div>
                        <div className="flex justify-end gap-2">
                            <button onClick={() => setIsCreating(false)} className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg">Cancel</button>
                            <button
                                onClick={() => createMutation.mutate()}
                                disabled={!newName || createMutation.isPending}
                                className="bg-blue-600 text-white px-4 py-2 rounded-lg disabled:opacity-50"
                            >
                                {createMutation.isPending ? 'Saving...' : 'Save Disease'}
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
                                <th className="px-6 py-4">ID</th>
                                <th className="px-6 py-4">Name</th>
                                <th className="px-6 py-4">ICD-10 Code</th>
                                <th className="px-6 py-4 text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                            {isLoading ? (
                                <tr><td colSpan={4} className="px-6 py-8 text-center text-gray-400">Loading catalog...</td></tr>
                            ) : diseases?.length === 0 ? (
                                <tr><td colSpan={4} className="px-6 py-8 text-center text-gray-400">No diseases found.</td></tr>
                            ) : (
                                diseases?.map((disease) => (
                                    <tr key={disease.id} className="hover:bg-gray-50 transition-colors">
                                        {editingId === disease.id ? (
                                            <>
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{disease.id}</td>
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
                                                        placeholder="ICD-10 Code"
                                                        value={editFormData.icd10_code}
                                                        onChange={e => setEditFormData({ ...editFormData, icd10_code: e.target.value })}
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
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{disease.id}</td>
                                                <td className="px-6 py-3 font-medium text-gray-900">{disease.name}</td>
                                                <td className="px-6 py-3">
                                                    {disease.icd10_code ? (
                                                        <span className="inline-block bg-slate-100 text-slate-600 text-xs px-2 py-0.5 rounded">
                                                            {disease.icd10_code}
                                                        </span>
                                                    ) : (
                                                        <span className="text-gray-400 text-xs">—</span>
                                                    )}
                                                </td>
                                                <td className="px-6 py-3 text-right">
                                                    <div className="flex gap-1 justify-end">
                                                        <button
                                                            onClick={() => startEdit(disease)}
                                                            className="text-gray-400 hover:text-blue-600 transition-colors bg-transparent hover:bg-blue-50 p-1 rounded"
                                                            title="Edit"
                                                        >
                                                            <Edit2 size={16} />
                                                        </button>
                                                        <button
                                                            onClick={() => {
                                                                setDeleteConfirmId(disease.id)
                                                                setDeleteConfirmName(disease.name)
                                                            }}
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
                <div className="p-4 border-t border-gray-100 flex justify-between items-center text-sm text-gray-500">
                    <button
                        disabled={page === 0}
                        onClick={() => setPage(p => p - 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Previous</button>
                    <span>Page {page + 1}</span>
                    <button
                        disabled={!diseases || diseases.length < LIMIT}
                        onClick={() => setPage(p => p + 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Next</button>
                </div>
            </div>
        </div>
    )
}

import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type SourceRawTextUpdate } from '../api/client'
import { Trash2, Plus, Edit2, X } from 'lucide-react'

export function CatalogRawTexts() {
    const queryClient = useQueryClient()
    const [page, setPage] = useState(0)
    const LIMIT = 20

    const { data: texts, isLoading } = useQuery({
        queryKey: ['raw_texts', page],
        queryFn: () => api.getRawTexts(LIMIT, page * LIMIT)
    })

    // Create State
    const [isCreating, setIsCreating] = useState(false)
    const [title, setTitle] = useState('')
    const [content, setContent] = useState('')

    const createMutation = useMutation({
        mutationFn: () => api.createRawText({ title, text: content }),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['raw_texts'] })
            setIsCreating(false)
            setTitle('')
            setContent('')
        }
    })

    const [editingId, setEditingId] = useState<number | null>(null)
    const [editFormData, setEditFormData] = useState<SourceRawTextUpdate>({})

    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
    const [deleteConfirmTitle, setDeleteConfirmTitle] = useState<string>('')

    const updateMutation = useMutation({
        mutationFn: ({ id, data }: { id: number; data: SourceRawTextUpdate }) =>
            fetch(`/api/v1/catalog/sources_raw_texts/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            }).then(r => r.json()),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['raw_texts'] })
            setEditingId(null)
            setEditFormData({})
        }
    })

    const deleteMutation = useMutation({
        mutationFn: api.deleteRawText,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['raw_texts'] })
            setDeleteConfirmId(null)
            setDeleteConfirmTitle('')
        }
    })

    const handleDeleteClick = (text: any) => {
        setDeleteConfirmId(text.source?.id || text.id)
        setDeleteConfirmTitle(text.title)
    }

    const confirmDelete = () => {
        if (deleteConfirmId !== null) {
            deleteMutation.mutate(deleteConfirmId)
        }
    }

    const startEdit = (text: any) => {
        setEditingId(text.source.id)
        setEditFormData({
            title: text.title,
            text: text.text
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

    return (
        <div className="space-y-6">
            <header className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900">Raw Texts Catalog</h1>
                    <p className="text-gray-500 mt-2">Manage simple text sources and documents.</p>
                </div>
                <button
                    onClick={() => setIsCreating(true)}
                    className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium flex items-center gap-2 transition-colors"
                >
                    <Plus size={18} /> Add Text
                </button>
            </header>

            {/* Delete Confirmation Modal */}
            {deleteConfirmId !== null && (
                <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-md w-full">
                        <h3 className="font-semibold text-xl text-gray-900 mb-4">Confirm Delete</h3>
                        <p className="text-gray-600 mb-6">
                            Are you sure you want to delete <strong>{deleteConfirmTitle}</strong>?
                            <br />
                            This action cannot be undone.
                        </p>
                        <div className="flex justify-end gap-2">
                            <button
                                onClick={() => {
                                    setDeleteConfirmId(null)
                                    setDeleteConfirmTitle('')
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
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-2xl w-full">
                        <h3 className="font-semibold text-xl text-gray-900 mb-4">Add New Text Source</h3>
                        <div className="space-y-4 mb-4">
                            <div>
                                <label className="block text-sm font-medium mb-1">Title</label>
                                <input
                                    type="text"
                                    className="w-full rounded-lg border-gray-200"
                                    value={title}
                                    onChange={e => setTitle(e.target.value)}
                                />
                            </div>
                            <div>
                                <label className="block text-sm font-medium mb-1">Content</label>
                                <textarea
                                    rows={8}
                                    className="w-full rounded-lg border-gray-200"
                                    value={content}
                                    onChange={e => setContent(e.target.value)}
                                />
                            </div>
                        </div>
                        <div className="flex justify-end gap-2">
                            <button onClick={() => setIsCreating(false)} className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg">Cancel</button>
                            <button
                                onClick={() => createMutation.mutate()}
                                disabled={!title || !content || createMutation.isPending}
                                className="bg-blue-600 text-white px-4 py-2 rounded-lg disabled:opacity-50"
                            >
                                {createMutation.isPending ? 'Saving...' : 'Save Text'}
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
                                <th className="px-6 py-4">Title</th>
                                <th className="px-6 py-4">Created At</th>
                                <th className="px-6 py-4 text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                            {isLoading ? (
                                <tr><td colSpan={4} className="px-6 py-8 text-center text-gray-400">Loading texts...</td></tr>
                            ) : texts?.length === 0 ? (
                                <tr><td colSpan={4} className="px-6 py-8 text-center text-gray-400">No texts found.</td></tr>
                            ) : (
                                texts?.map((item) => (
                                    <tr key={item.id || item.source?.id} className="hover:bg-gray-50 transition-colors">
                                        {editingId === (item.source?.id || item.id) ? (
                                            <>
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{item.source?.id || item.id}</td>
                                                <td className="px-6 py-3">
                                                    <div className="space-y-2">
                                                        <input
                                                            type="text"
                                                            className="w-full rounded border-gray-200 text-sm"
                                                            value={editFormData.title ?? item.title}
                                                            onChange={e => setEditFormData({ ...editFormData, title: e.target.value })}
                                                            placeholder="Title"
                                                        />
                                                        <textarea
                                                            rows={4}
                                                            className="w-full rounded border-gray-200 text-sm"
                                                            value={editFormData.text ?? item.text}
                                                            onChange={e => setEditFormData({ ...editFormData, text: e.target.value })}
                                                            placeholder="Text"
                                                        />
                                                    </div>
                                                </td>
                                                <td className="px-6 py-3 text-gray-500">
                                                    {new Date(item.created_at).toLocaleDateString()}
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
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{item.id || item.source?.id}</td>
                                                <td className="px-6 py-3 font-medium text-gray-900">
                                                    <div className="md:max-w-lg truncate" title={item.title}>{item.title}</div>
                                                </td>
                                                <td className="px-6 py-3 text-gray-500">
                                                    {new Date(item.created_at).toLocaleDateString()}
                                                </td>
                                                <td className="px-6 py-3 text-right">
                                                    <div className="flex gap-1 justify-end">
                                                        <button
                                                            onClick={() => startEdit(item)}
                                                            className="text-gray-400 hover:text-blue-600 transition-colors bg-transparent hover:bg-blue-50 p-1 rounded"
                                                            title="Edit"
                                                        >
                                                            <Edit2 size={16} />
                                                        </button>
                                                        <button
                                                            onClick={() => handleDeleteClick(item)}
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
                        disabled={!texts || texts.length < LIMIT}
                        onClick={() => setPage(p => p + 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Next</button>
                </div>
            </div>
        </div>
    )
}

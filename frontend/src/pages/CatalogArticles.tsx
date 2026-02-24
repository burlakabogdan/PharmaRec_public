import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { api, type SourceArticleCreate, type SourceArticleUpdate } from '../api/client'
import { Trash2, Plus, ExternalLink, AlertCircle, Edit2, X } from 'lucide-react'

interface ValidationErrors {
    title?: string
    doi?: string
    year?: string
    pdf_url?: string
}

export function CatalogArticles() {
    const queryClient = useQueryClient()
    const [page, setPage] = useState(0)
    const LIMIT = 20

    const { data: articles, isLoading } = useQuery({
        queryKey: ['articles', page],
        queryFn: () => api.getArticles(LIMIT, page * LIMIT)
    })

    // Create State
    const [isCreating, setIsCreating] = useState(false)
    const [formData, setFormData] = useState<SourceArticleCreate>({
        title: '',
        authors: '',
        doi: '',
        journal: '',
        year: new Date().getFullYear(),
        pages: '',
        article_text: '',
        pdf_url: ''
    })
    const [errors, setErrors] = useState<ValidationErrors>({})
    const [touched, setTouched] = useState<Set<string>>(new Set())

    const validateForm = (): boolean => {
        const newErrors: ValidationErrors = {}

        // Title is required
        if (!formData.title?.trim()) {
            newErrors.title = 'Title is required'
        }

        // DOI format validation (basic pattern: 10.xxxx/xxxxx)
        if (formData.doi && formData.doi.trim()) {
            const doiPattern = /^10\.\d{4,}\/\S+$/
            if (!doiPattern.test(formData.doi.trim())) {
                newErrors.doi = 'Invalid DOI format (e.g., 10.1234/example)'
            }
        }

        // Year validation (1900 to current year + 1)
        const currentYear = new Date().getFullYear()
        if (formData.year) {
            if (formData.year < 1900 || formData.year > currentYear + 1) {
                newErrors.year = `Year must be between 1900 and ${currentYear + 1}`
            }
        }

        // PDF URL validation
        if (formData.pdf_url && formData.pdf_url.trim()) {
            try {
                const url = new URL(formData.pdf_url.trim())
                if (!['http:', 'https:'].includes(url.protocol)) {
                    newErrors.pdf_url = 'URL must start with http:// or https://'
                }
            } catch {
                newErrors.pdf_url = 'Invalid URL format'
            }
        }

        setErrors(newErrors)
        return Object.keys(newErrors).length === 0
    }

    const handleBlur = (field: string) => {
        setTouched(prev => new Set(prev).add(field))
        validateForm()
    }

    const handleSubmit = () => {
        // Mark all fields as touched
        setTouched(new Set(['title', 'doi', 'year', 'pdf_url']))

        if (validateForm()) {
            createMutation.mutate()
        }
    }

    const createMutation = useMutation({
        mutationFn: () => api.createArticle(formData),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['articles'] })
            setIsCreating(false)
            setFormData({
                title: '',
                authors: '',
                doi: '',
                journal: '',
                year: new Date().getFullYear(),
                pages: '',
                article_text: '',
                pdf_url: ''
            })
            setErrors({})
            setTouched(new Set())
        }
    })

    const [editingId, setEditingId] = useState<number | null>(null)
    const [editFormData, setEditFormData] = useState<SourceArticleUpdate>({})

    const [deleteConfirmId, setDeleteConfirmId] = useState<number | null>(null)
    const [deleteConfirmTitle, setDeleteConfirmTitle] = useState<string>('')

    const updateMutation = useMutation({
        mutationFn: ({ id, data }: { id: number; data: SourceArticleUpdate }) =>
            fetch(`/api/v1/catalog/sources_articles/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(data)
            }).then(r => r.json()),
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['articles'] })
            setEditingId(null)
            setEditFormData({})
        }
    })

    const deleteMutation = useMutation({
        mutationFn: api.deleteArticle,
        onSuccess: () => {
            queryClient.invalidateQueries({ queryKey: ['articles'] })
            setDeleteConfirmId(null)
            setDeleteConfirmTitle('')
        }
    })

    const handleDeleteClick = (article: any) => {
        setDeleteConfirmId(article.source?.id || article.id)
        setDeleteConfirmTitle(article.title)
    }

    const confirmDelete = () => {
        if (deleteConfirmId !== null) {
            deleteMutation.mutate(deleteConfirmId)
        }
    }

    const startEdit = (article: any) => {
        setEditingId(article.source.id)
        setEditFormData({
            title: article.title,
            authors: article.authors,
            doi: article.doi,
            journal: article.journal,
            year: article.year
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

    const showError = (field: keyof ValidationErrors) => {
        return touched.has(field) && errors[field]
    }

    return (
        <div className="space-y-6">
            <header className="flex items-center justify-between">
                <div>
                    <h1 className="text-3xl font-bold text-gray-900">Articles Catalog</h1>
                    <p className="text-gray-500 mt-2">Manage scientific articles and publications.</p>
                </div>
                <button
                    onClick={() => setIsCreating(true)}
                    className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg font-medium flex items-center gap-2 transition-colors"
                >
                    <Plus size={18} /> Add Article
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
                    <div className="bg-white p-6 rounded-xl shadow-xl max-w-2xl w-full max-h-[90vh] overflow-y-auto">
                        <h3 className="font-semibold text-xl text-gray-900 mb-4">Add New Article</h3>
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
                            {/* Title - Required */}
                            <div className="col-span-2">
                                <label className="block text-sm font-medium mb-1">
                                    Title <span className="text-red-500">*</span>
                                </label>
                                <input
                                    type="text"
                                    className={`w-full rounded-lg ${showError('title')
                                            ? 'border-red-300 focus:border-red-500 focus:ring-red-500'
                                            : 'border-gray-200'
                                        }`}
                                    value={formData.title}
                                    onChange={e => setFormData({ ...formData, title: e.target.value })}
                                    onBlur={() => handleBlur('title')}
                                />
                                {showError('title') && (
                                    <div className="flex items-center gap-1 mt-1 text-red-600 text-xs">
                                        <AlertCircle size={12} />
                                        <span>{errors.title}</span>
                                    </div>
                                )}
                            </div>

                            {/* Authors */}
                            <div>
                                <label className="block text-sm font-medium mb-1">Authors</label>
                                <input
                                    type="text"
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.authors || ''}
                                    onChange={e => setFormData({ ...formData, authors: e.target.value })}
                                    placeholder="e.g., Smith J., Doe A."
                                />
                            </div>

                            {/* Journal */}
                            <div>
                                <label className="block text-sm font-medium mb-1">Journal</label>
                                <input
                                    type="text"
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.journal || ''}
                                    onChange={e => setFormData({ ...formData, journal: e.target.value })}
                                    placeholder="e.g., Nature Medicine"
                                />
                            </div>

                            {/* DOI */}
                            <div>
                                <label className="block text-sm font-medium mb-1">DOI</label>
                                <input
                                    type="text"
                                    className={`w-full rounded-lg ${showError('doi')
                                            ? 'border-red-300 focus:border-red-500 focus:ring-red-500'
                                            : 'border-gray-200'
                                        }`}
                                    value={formData.doi || ''}
                                    onChange={e => setFormData({ ...formData, doi: e.target.value })}
                                    onBlur={() => handleBlur('doi')}
                                    placeholder="10.1234/example"
                                />
                                {showError('doi') && (
                                    <div className="flex items-center gap-1 mt-1 text-red-600 text-xs">
                                        <AlertCircle size={12} />
                                        <span>{errors.doi}</span>
                                    </div>
                                )}
                            </div>

                            {/* Year */}
                            <div>
                                <label className="block text-sm font-medium mb-1">Year</label>
                                <input
                                    type="number"
                                    className={`w-full rounded-lg ${showError('year')
                                            ? 'border-red-300 focus:border-red-500 focus:ring-red-500'
                                            : 'border-gray-200'
                                        }`}
                                    value={formData.year || ''}
                                    onChange={e => setFormData({ ...formData, year: parseInt(e.target.value) || 0 })}
                                    onBlur={() => handleBlur('year')}
                                    min="1900"
                                    max={new Date().getFullYear() + 1}
                                />
                                {showError('year') && (
                                    <div className="flex items-center gap-1 mt-1 text-red-600 text-xs">
                                        <AlertCircle size={12} />
                                        <span>{errors.year}</span>
                                    </div>
                                )}
                            </div>

                            {/* PDF URL */}
                            <div className="col-span-2">
                                <label className="block text-sm font-medium mb-1">PDF URL</label>
                                <input
                                    type="text"
                                    className={`w-full rounded-lg ${showError('pdf_url')
                                            ? 'border-red-300 focus:border-red-500 focus:ring-red-500'
                                            : 'border-gray-200'
                                        }`}
                                    value={formData.pdf_url || ''}
                                    onChange={e => setFormData({ ...formData, pdf_url: e.target.value })}
                                    onBlur={() => handleBlur('pdf_url')}
                                    placeholder="https://example.com/article.pdf"
                                />
                                {showError('pdf_url') && (
                                    <div className="flex items-center gap-1 mt-1 text-red-600 text-xs">
                                        <AlertCircle size={12} />
                                        <span>{errors.pdf_url}</span>
                                    </div>
                                )}
                            </div>

                            {/* Article Text */}
                            <div className="col-span-2">
                                <label className="block text-sm font-medium mb-1">Article Text (Optional - Abstract/Full)</label>
                                <textarea
                                    rows={4}
                                    className="w-full rounded-lg border-gray-200"
                                    value={formData.article_text || ''}
                                    onChange={e => setFormData({ ...formData, article_text: e.target.value })}
                                    placeholder="Paste article abstract or full text here..."
                                />
                            </div>
                        </div>

                        {/* Error Summary */}
                        {Object.keys(errors).length > 0 && touched.size > 0 && (
                            <div className="mb-4 p-3 bg-red-50 border border-red-200 rounded-lg">
                                <div className="flex items-start gap-2 text-red-800">
                                    <AlertCircle size={16} className="mt-0.5 shrink-0" />
                                    <div className="text-sm">
                                        <p className="font-medium">Please fix the following errors:</p>
                                        <ul className="list-disc list-inside mt-1 space-y-0.5">
                                            {Object.entries(errors).map(([field, message]) => (
                                                <li key={field}>{message}</li>
                                            ))}
                                        </ul>
                                    </div>
                                </div>
                            </div>
                        )}

                        <div className="flex justify-end gap-2">
                            <button
                                onClick={() => {
                                    setIsCreating(false)
                                    setErrors({})
                                    setTouched(new Set())
                                }}
                                className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg"
                            >
                                Cancel
                            </button>
                            <button
                                onClick={handleSubmit}
                                disabled={createMutation.isPending}
                                className="bg-blue-600 text-white px-4 py-2 rounded-lg disabled:opacity-50 hover:bg-blue-700 transition-colors"
                            >
                                {createMutation.isPending ? 'Saving...' : 'Save Article'}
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
                                <th className="px-6 py-4">Journal/Year</th>
                                <th className="px-6 py-4">Authors</th>
                                <th className="px-6 py-4 text-right">Actions</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-gray-100">
                            {isLoading ? (
                                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-400">Loading articles...</td></tr>
                            ) : articles?.length === 0 ? (
                                <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-400">No articles found.</td></tr>
                            ) : (
                                articles?.map((article) => (
                                    <tr key={article.id || article.source?.id} className="hover:bg-gray-50 transition-colors">
                                        {editingId === (article.source?.id || article.id) ? (
                                            <>
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{article.source?.id || article.id}</td>
                                                <td className="px-6 py-3">
                                                    <input
                                                        type="text"
                                                        className="w-full rounded border-gray-200 text-sm"
                                                        value={editFormData.title ?? article.title}
                                                        onChange={e => setEditFormData({ ...editFormData, title: e.target.value })}
                                                    />
                                                </td>
                                                <td className="px-6 py-3">
                                                    <div className="flex gap-1">
                                                        <input
                                                            type="text"
                                                            placeholder="Journal"
                                                            className="w-24 rounded border-gray-200 text-xs"
                                                            value={editFormData.journal ?? article.journal ?? ''}
                                                            onChange={e => setEditFormData({ ...editFormData, journal: e.target.value || null })}
                                                        />
                                                        <input
                                                            type="number"
                                                            placeholder="Year"
                                                            className="w-16 rounded border-gray-200 text-xs"
                                                            value={editFormData.year ?? article.year ?? ''}
                                                            onChange={e => setEditFormData({ ...editFormData, year: e.target.value ? parseInt(e.target.value) : null })}
                                                        />
                                                    </div>
                                                </td>
                                                <td className="px-6 py-3">
                                                    <input
                                                        type="text"
                                                        className="w-full rounded border-gray-200 text-sm"
                                                        value={editFormData.authors ?? article.authors ?? ''}
                                                        onChange={e => setEditFormData({ ...editFormData, authors: e.target.value || null })}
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
                                                <td className="px-6 py-3 font-mono text-xs text-gray-400">#{article.id || article.source?.id}</td>
                                                <td className="px-6 py-3 font-medium text-gray-900">
                                                    <div className="md:max-w-md truncate" title={article.title}>{article.title}</div>
                                                    {article.doi && <div className="text-xs text-blue-500 mt-0.5">{article.doi}</div>}
                                                </td>
                                                <td className="px-6 py-3 text-gray-500">
                                                    {article.journal || 'N/A'} {article.year ? `(${article.year})` : ''}
                                                </td>
                                                <td className="px-6 py-3 text-gray-500 max-w-xs truncate">
                                                    {article.authors}
                                                </td>
                                                <td className="px-6 py-3 text-right flex items-center justify-end gap-2">
                                                    <button
                                                        onClick={() => startEdit(article)}
                                                        className="text-gray-400 hover:text-blue-600 transition-colors bg-transparent hover:bg-blue-50 p-1 rounded"
                                                        title="Edit"
                                                    >
                                                        <Edit2 size={16} />
                                                    </button>
                                                    {article.pdf_url && (
                                                        <a href={article.pdf_url} target="_blank" rel="noopener noreferrer" className="text-gray-400 hover:text-blue-600 p-1">
                                                            <ExternalLink size={16} />
                                                        </a>
                                                    )}
                                                    <button
                                                        onClick={() => handleDeleteClick(article)}
                                                        className="text-gray-400 hover:text-red-600 transition-colors bg-transparent hover:bg-red-50 p-1 rounded"
                                                        title="Delete"
                                                    >
                                                        <Trash2 size={16} />
                                                    </button>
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
                        disabled={!articles || articles.length < LIMIT}
                        onClick={() => setPage(p => p + 1)}
                        className="disabled:opacity-30 hover:text-gray-900"
                    >Next</button>
                </div>
            </div>
        </div>
    )
}

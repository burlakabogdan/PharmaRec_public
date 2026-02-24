import { useState, useMemo } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Search, X, FileText, BookOpen, CheckSquare, Square } from 'lucide-react'

interface DocumentSelectionModalProps {
    isOpen: boolean
    onClose: () => void
    selectedDocIds: string[]
    onSelectionChange: (docIds: string[]) => void
}

export function DocumentSelectionModal({
    isOpen,
    onClose,
    selectedDocIds,
    onSelectionChange
}: DocumentSelectionModalProps) {
    const [searchQuery, setSearchQuery] = useState('')

    const { data: documents, isLoading } = useQuery({
        queryKey: ['documents'],
        queryFn: () => api.getDocuments(1000, 0),
        enabled: isOpen
    })

    const filteredDocuments = useMemo(() => {
        if (!documents) return []
        if (!searchQuery.trim()) return documents

        const query = searchQuery.toLowerCase()
        return documents.filter(doc => {
            const title = (doc.source_title || doc.title || '').toLowerCase()
            const authors = (doc.source_authors || '').toLowerCase()
            const journal = (doc.source_journal || '').toLowerCase()
            return title.includes(query) || authors.includes(query) || journal.includes(query)
        })
    }, [documents, searchQuery])

    const handleToggle = (docId: string) => {
        if (selectedDocIds.includes(docId)) {
            onSelectionChange(selectedDocIds.filter(id => id !== docId))
        } else {
            onSelectionChange([...selectedDocIds, docId])
        }
    }

    const handleSelectAll = () => {
        if (filteredDocuments) {
            onSelectionChange(filteredDocuments.map(doc => doc.id))
        }
    }

    const handleClearAll = () => {
        onSelectionChange([])
    }

    if (!isOpen) return null

    return (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
            <div className="bg-white rounded-xl shadow-xl max-w-4xl w-full max-h-[80vh] flex flex-col">
                {/* Header */}
                <div className="p-6 border-b border-gray-200 flex items-center justify-between">
                    <div>
                        <h3 className="text-xl font-semibold text-gray-900">Select Source Documents</h3>
                        <p className="text-sm text-gray-500 mt-1">
                            Choose documents to use for recommendations (optional)
                        </p>
                    </div>
                    <button
                        onClick={onClose}
                        className="text-gray-400 hover:text-gray-600 p-1 rounded"
                    >
                        <X size={24} />
                    </button>
                </div>

                {/* Search and Actions */}
                <div className="p-4 border-b border-gray-200 space-y-3">
                    <div className="relative">
                        <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={20} />
                        <input
                            type="text"
                            placeholder="Search by title, authors, or journal..."
                            className="w-full pl-10 pr-4 py-2 rounded-lg border-gray-200"
                            value={searchQuery}
                            onChange={e => setSearchQuery(e.target.value)}
                        />
                    </div>
                    <div className="flex items-center justify-between text-sm">
                        <span className="text-gray-600">
                            {selectedDocIds.length} of {filteredDocuments?.length || 0} selected
                        </span>
                        <div className="flex gap-2">
                            <button
                                onClick={handleSelectAll}
                                className="text-blue-600 hover:text-blue-700 font-medium"
                            >
                                Select All
                            </button>
                            <span className="text-gray-300">|</span>
                            <button
                                onClick={handleClearAll}
                                className="text-gray-600 hover:text-gray-700 font-medium"
                            >
                                Clear All
                            </button>
                        </div>
                    </div>
                </div>

                {/* Document List */}
                <div className="flex-1 overflow-y-auto p-4">
                    {isLoading ? (
                        <div className="text-center py-8 text-gray-400">Loading documents...</div>
                    ) : filteredDocuments?.length === 0 ? (
                        <div className="text-center py-8 text-gray-400">
                            {searchQuery ? 'No documents match your search' : 'No documents available'}
                        </div>
                    ) : (
                        <div className="space-y-2">
                            {filteredDocuments?.map(doc => {
                                const isSelected = selectedDocIds.includes(doc.id)
                                const displayTitle = doc.source_title || doc.title || 'Untitled'
                                
                                return (
                                    <button
                                        key={doc.id}
                                        onClick={() => handleToggle(doc.id)}
                                        className={`w-full text-left p-4 rounded-lg border transition-all ${
                                            isSelected
                                                ? 'border-blue-500 bg-blue-50'
                                                : 'border-gray-200 hover:border-gray-300 hover:bg-gray-50'
                                        }`}
                                    >
                                        <div className="flex items-start gap-3">
                                            <div className="mt-0.5">
                                                {isSelected ? (
                                                    <CheckSquare size={20} className="text-blue-600" />
                                                ) : (
                                                    <Square size={20} className="text-gray-400" />
                                                )}
                                            </div>
                                            <div className="flex-1 min-w-0">
                                                <div className="flex items-center gap-2 mb-1">
                                                    {doc.source_type === 'article' ? (
                                                        <BookOpen size={16} className="text-blue-500 shrink-0" />
                                                    ) : (
                                                        <FileText size={16} className="text-gray-500 shrink-0" />
                                                    )}
                                                    <span className="font-medium text-gray-900 truncate">
                                                        {displayTitle}
                                                    </span>
                                                </div>
                                                {doc.source_type === 'article' && (
                                                    <div className="text-sm text-gray-600 space-y-0.5">
                                                        {doc.source_authors && (
                                                            <div className="truncate">{doc.source_authors}</div>
                                                        )}
                                                        {(doc.source_journal || doc.source_year) && (
                                                            <div className="text-gray-500">
                                                                {doc.source_journal}
                                                                {doc.source_year && ` (${doc.source_year})`}
                                                            </div>
                                                        )}
                                                    </div>
                                                )}
                                            </div>
                                        </div>
                                    </button>
                                )
                            })}
                        </div>
                    )}
                </div>

                {/* Footer */}
                <div className="p-4 border-t border-gray-200 flex justify-between items-center">
                    <div className="text-sm text-gray-600">
                        {selectedDocIds.length === 0 ? (
                            'All documents will be used if none selected'
                        ) : (
                            `${selectedDocIds.length} document${selectedDocIds.length !== 1 ? 's' : ''} selected`
                        )}
                    </div>
                    <div className="flex gap-2">
                        <button
                            onClick={onClose}
                            className="px-4 py-2 text-gray-600 hover:bg-gray-50 rounded-lg"
                        >
                            Cancel
                        </button>
                        <button
                            onClick={onClose}
                            className="bg-blue-600 text-white px-4 py-2 rounded-lg hover:bg-blue-700"
                        >
                            Apply Selection
                        </button>
                    </div>
                </div>
            </div>
        </div>
    )
}

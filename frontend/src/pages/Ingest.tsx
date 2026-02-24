import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import type { SourceArticle, SourceRawText } from '../api/client'
import { UploadCloud, AlertCircle, CheckCircle, Search, FileText, BookOpen } from 'lucide-react'
import { cn } from '../utils'

type SourceType = 'article' | 'raw_text'

export function IngestPage() {
    const [sourceType, setSourceType] = useState<SourceType>('article')
    const [selectedSourceId, setSelectedSourceId] = useState<number | null>(null)
    const [searchQuery, setSearchQuery] = useState('')
    const [successId, setSuccessId] = useState<number | null>(null)

    // Fetch articles
    const { data: articles, isLoading: articlesLoading } = useQuery({
        queryKey: ['articles'],
        queryFn: () => api.getArticles(100, 0),
        enabled: sourceType === 'article'
    })

    // Fetch raw texts
    const { data: rawTexts, isLoading: rawTextsLoading } = useQuery({
        queryKey: ['raw_texts'],
        queryFn: () => api.getRawTexts(100, 0),
        enabled: sourceType === 'raw_text'
    })

    const ingestMutation = useMutation({
        mutationFn: api.ingest,
        onSuccess: (data: any) => {
            setSuccessId(data?.doc_id || 1)
            setSelectedSourceId(null)
        }
    })

    const handleSubmit = (e: React.FormEvent) => {
        e.preventDefault()
        if (!selectedSourceId) return
        setSuccessId(null)
        ingestMutation.mutate({
            source: { type: sourceType, id: selectedSourceId }
        })
    }

    // Filter sources based on search query
    const filteredSources = sourceType === 'article'
        ? articles?.filter(a =>
            a.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
            a.authors?.toLowerCase().includes(searchQuery.toLowerCase())
        )
        : rawTexts?.filter(r =>
            r.title.toLowerCase().includes(searchQuery.toLowerCase())
        )

    const isLoading = sourceType === 'article' ? articlesLoading : rawTextsLoading
    const selectedSource = sourceType === 'article'
        ? articles?.find(a => (a.source?.id || a.id) === selectedSourceId)
        : rawTexts?.find(r => (r.source?.id || r.id) === selectedSourceId)

    return (
        <div className="max-w-5xl mx-auto space-y-6">
            <header>
                <h1 className="text-3xl font-bold text-gray-900">Ingest Knowledge</h1>
                <p className="text-gray-500 mt-2">Select a source from your catalog to extract knowledge into the graph.</p>
            </header>

            {/* Source Type Selector */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-1 inline-flex gap-1">
                <button
                    onClick={() => {
                        setSourceType('article')
                        setSelectedSourceId(null)
                        setSearchQuery('')
                    }}
                    className={cn(
                        "px-6 py-2.5 rounded-lg font-medium transition-all flex items-center gap-2",
                        sourceType === 'article'
                            ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-md"
                            : "text-gray-600 hover:bg-gray-50"
                    )}
                >
                    <BookOpen size={18} />
                    Articles
                </button>
                <button
                    onClick={() => {
                        setSourceType('raw_text')
                        setSelectedSourceId(null)
                        setSearchQuery('')
                    }}
                    className={cn(
                        "px-6 py-2.5 rounded-lg font-medium transition-all flex items-center gap-2",
                        sourceType === 'raw_text'
                            ? "bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-md"
                            : "text-gray-600 hover:bg-gray-50"
                    )}
                >
                    <FileText size={18} />
                    Raw Texts
                </button>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {/* Source List */}
                <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                    <div className="p-4 border-b border-gray-100">
                        <div className="relative">
                            <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-gray-400" size={18} />
                            <input
                                type="text"
                                placeholder={`Search ${sourceType === 'article' ? 'articles' : 'texts'}...`}
                                value={searchQuery}
                                onChange={(e) => setSearchQuery(e.target.value)}
                                className="w-full pl-10 pr-4 py-2 rounded-lg border-gray-200 focus:border-blue-500 focus:ring-blue-500"
                            />
                        </div>
                    </div>

                    <div className="overflow-y-auto max-h-[500px]">
                        {isLoading ? (
                            <div className="p-8 text-center text-gray-400">Loading sources...</div>
                        ) : filteredSources?.length === 0 ? (
                            <div className="p-8 text-center text-gray-400">
                                No {sourceType === 'article' ? 'articles' : 'texts'} found.
                            </div>
                        ) : (
                            <div className="divide-y divide-gray-100">
                                {filteredSources?.map((source: any) => {
                                    const sourceId = source.source?.id || source.id
                                    const isSelected = selectedSourceId === sourceId

                                    return (
                                        <button
                                            key={sourceId}
                                            onClick={() => setSelectedSourceId(sourceId)}
                                            className={cn(
                                                "w-full text-left p-4 transition-colors hover:bg-blue-50",
                                                isSelected && "bg-blue-50 border-l-4 border-blue-600"
                                            )}
                                        >
                                            <div className="font-medium text-gray-900 mb-1 line-clamp-2">
                                                {source.title}
                                            </div>
                                            {sourceType === 'article' && source.authors && (
                                                <div className="text-sm text-gray-500 mb-1">{source.authors}</div>
                                            )}
                                            <div className="text-xs text-gray-400">
                                                ID: #{sourceId} • {new Date(source.created_at).toLocaleDateString()}
                                            </div>
                                        </button>
                                    )
                                })}
                            </div>
                        )}
                    </div>
                </div>

                {/* Preview & Submit */}
                <div className="space-y-6">
                    {/* Preview */}
                    <div className="bg-white rounded-xl shadow-sm border border-gray-100 overflow-hidden">
                        <div className="p-1 bg-gradient-to-r from-teal-400 to-blue-500"></div>
                        <div className="p-6">
                            <h3 className="font-semibold text-lg text-gray-900 mb-4">Source Preview</h3>
                            {selectedSource ? (
                                <div className="space-y-3">
                                    <div>
                                        <div className="text-xs font-medium text-gray-500 mb-1">Title</div>
                                        <div className="text-gray-900">{selectedSource.title}</div>
                                    </div>
                                    {sourceType === 'article' && (selectedSource as SourceArticle).authors && (
                                        <div>
                                            <div className="text-xs font-medium text-gray-500 mb-1">Authors</div>
                                            <div className="text-gray-900">{(selectedSource as SourceArticle).authors}</div>
                                        </div>
                                    )}
                                    {sourceType === 'article' && (selectedSource as SourceArticle).journal && (
                                        <div>
                                            <div className="text-xs font-medium text-gray-500 mb-1">Journal</div>
                                            <div className="text-gray-900">{(selectedSource as SourceArticle).journal}</div>
                                        </div>
                                    )}
                                    {sourceType === 'raw_text' && (selectedSource as SourceRawText).text && (
                                        <div>
                                            <div className="text-xs font-medium text-gray-500 mb-1">Content Preview</div>
                                            <div className="text-gray-700 text-sm line-clamp-6 bg-gray-50 p-3 rounded-lg">
                                                {(selectedSource as SourceRawText).text}
                                            </div>
                                        </div>
                                    )}
                                    <div>
                                        <div className="text-xs font-medium text-gray-500 mb-1">Source ID</div>
                                        <div className="font-mono text-sm text-gray-900">#{selectedSource.source?.id || (selectedSource as any).id}</div>
                                    </div>
                                </div>
                            ) : (
                                <div className="text-center py-8 text-gray-400">
                                    Select a source to preview
                                </div>
                            )}
                        </div>
                    </div>

                    {/* Submit Form */}
                    <form onSubmit={handleSubmit}>
                        <button
                            type="submit"
                            disabled={!selectedSourceId || ingestMutation.isPending}
                            className={cn(
                                "w-full flex items-center justify-center gap-2 px-6 py-3 rounded-lg text-white font-medium transition-all shadow-md hover:shadow-lg focus:ring-4 focus:ring-blue-500/20 active:scale-95",
                                !selectedSourceId || ingestMutation.isPending
                                    ? "bg-slate-400 cursor-not-allowed"
                                    : "bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700"
                            )}
                        >
                            {ingestMutation.isPending ? (
                                <>Processing...</>
                            ) : (
                                <>
                                    <UploadCloud size={18} />
                                    Ingest Selected Source
                                </>
                            )}
                        </button>
                    </form>

                    {/* Status Messages */}
                    {ingestMutation.isError && (
                        <div className="bg-red-50 text-red-700 p-4 rounded-lg flex items-start gap-3 border border-red-100 animate-in fade-in slide-in-from-bottom-2">
                            <AlertCircle className="shrink-0 mt-0.5" size={20} />
                            <div>
                                <h4 className="font-semibold">Ingestion Failed</h4>
                                <p className="text-sm mt-1">{ingestMutation.error?.message || 'An unexpected error occurred.'}</p>
                            </div>
                        </div>
                    )}

                    {successId && (
                        <div className="bg-green-50 text-green-700 p-4 rounded-lg flex items-start gap-3 border border-green-100 animate-in fade-in slide-in-from-bottom-2">
                            <CheckCircle className="shrink-0 mt-0.5" size={20} />
                            <div>
                                <h4 className="font-semibold">Ingestion Successful</h4>
                                <p className="text-sm mt-1">
                                    Document has been processed. ID: <span className="font-mono font-bold">{successId}</span>
                                </p>
                            </div>
                        </div>
                    )}
                </div>
            </div>
        </div>
    )
}

import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { api } from '../api/client'
import { Check, X } from 'lucide-react'

export function ReviewPage() {
    const [quarantineId, setQuarantineId] = useState('')

    const reviewMutation = useMutation({
        mutationFn: (data: { id: number; decision: 'APPROVE' | 'REJECT' }) =>
            api.review(data.id, { decision: data.decision }),
        onSuccess: () => {
            setQuarantineId('')
            alert('Review submitted successfully!')
        },
        onError: (err) => {
            alert('Error submitting review: ' + err.message)
        }
    })

    const handleSubmit = (type: 'APPROVE' | 'REJECT') => {
        const id = parseInt(quarantineId)
        if (isNaN(id)) return
        reviewMutation.mutate({ id, decision: type })
    }

    return (
        <div className="max-w-xl mx-auto space-y-8">
            <header>
                <h1 className="text-3xl font-bold text-gray-900">Review Quarantine</h1>
                <p className="text-gray-500 mt-2">Manually review flagged items by ID.</p>
            </header>

            <div className="bg-white rounded-xl shadow-sm border border-gray-100 p-8 space-y-6">
                <div>
                    <label className="block text-sm font-medium text-gray-700 mb-2">Quarantine ID</label>
                    <input
                        type="number"
                        className="w-full rounded-lg border-gray-200 p-3 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                        placeholder="Enter ID (e.g., 123)"
                        value={quarantineId}
                        onChange={(e) => setQuarantineId(e.target.value)}
                    />
                </div>

                <div className="pt-4 border-t border-gray-100 flex gap-4">
                    <button
                        onClick={() => handleSubmit('APPROVE')}
                        disabled={!quarantineId || reviewMutation.isPending}
                        className="flex-1 bg-green-600 hover:bg-green-700 text-white rounded-lg py-3 px-4 flex items-center justify-center gap-2 font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                        <Check size={18} /> Approve
                    </button>
                    <button
                        onClick={() => handleSubmit('REJECT')}
                        disabled={!quarantineId || reviewMutation.isPending}
                        className="flex-1 bg-red-600 hover:bg-red-700 text-white rounded-lg py-3 px-4 flex items-center justify-center gap-2 font-medium disabled:opacity-50 disabled:cursor-not-allowed"
                    >
                        <X size={18} /> Reject
                    </button>
                </div>
                <p className="text-xs text-gray-400 text-center">
                    Note: Correction payload support coming soon.
                </p>
            </div>
        </div>
    )
}

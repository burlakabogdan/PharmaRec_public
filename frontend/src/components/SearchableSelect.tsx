import { useState, useRef, useEffect } from 'react'
import { ChevronDown, X } from 'lucide-react'

export interface SearchableSelectOption {
    value: string | number
    label: string
    searchText?: string
}

interface SearchableSelectProps {
    value: string | number | null
    onChange: (value: string | number | null) => void
    options: SearchableSelectOption[]
    placeholder?: string
    disabled?: boolean
    className?: string
    allowClear?: boolean
}

export function SearchableSelect({
    value,
    onChange,
    options,
    placeholder = 'Select...',
    disabled = false,
    className = '',
    allowClear = true
}: SearchableSelectProps) {
    const [isOpen, setIsOpen] = useState(false)
    const [searchTerm, setSearchTerm] = useState('')
    const containerRef = useRef<HTMLDivElement>(null)
    const inputRef = useRef<HTMLInputElement>(null)

    // Close dropdown when clicking outside
    useEffect(() => {
        const handleClickOutside = (event: MouseEvent) => {
            if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
                setIsOpen(false)
                setSearchTerm('')
            }
        }

        document.addEventListener('mousedown', handleClickOutside)
        return () => document.removeEventListener('mousedown', handleClickOutside)
    }, [])

    // Focus input when dropdown opens
    useEffect(() => {
        if (isOpen && inputRef.current) {
            inputRef.current.focus()
        }
    }, [isOpen])

    // Filter options based on search term (minimum 3 characters)
    const filteredOptions = searchTerm.length >= 3
        ? options.filter(option => {
            const searchText = option.searchText || option.label
            return searchText.toLowerCase().includes(searchTerm.toLowerCase())
        })
        : options

    const selectedOption = options.find(opt => opt.value === value)

    const handleSelect = (optionValue: string | number) => {
        onChange(optionValue)
        setIsOpen(false)
        setSearchTerm('')
    }

    const handleClear = (e: React.MouseEvent) => {
        e.stopPropagation()
        onChange(null)
        setSearchTerm('')
    }

    return (
        <div ref={containerRef} className={`relative ${className}`}>
            {/* Selected Value Display / Trigger */}
            <div
                onClick={() => !disabled && setIsOpen(!isOpen)}
                className={`
                    w-full rounded-lg border bg-white px-3 py-2 text-sm
                    flex items-center justify-between cursor-pointer
                    ${disabled ? 'bg-gray-50 cursor-not-allowed' : 'hover:border-gray-400'}
                    ${isOpen ? 'border-blue-500 ring-1 ring-blue-500' : 'border-gray-200'}
                `}
            >
                <span className={selectedOption ? 'text-gray-900' : 'text-gray-400'}>
                    {selectedOption ? selectedOption.label : placeholder}
                </span>
                <div className="flex items-center gap-1">
                    {allowClear && selectedOption && !disabled && (
                        <button
                            onClick={handleClear}
                            className="text-gray-400 hover:text-gray-600 p-0.5"
                            type="button"
                        >
                            <X size={14} />
                        </button>
                    )}
                    <ChevronDown
                        size={16}
                        className={`text-gray-400 transition-transform ${isOpen ? 'rotate-180' : ''}`}
                    />
                </div>
            </div>

            {/* Dropdown */}
            {isOpen && (
                <div className="absolute z-50 w-full mt-1 bg-white border border-gray-200 rounded-lg shadow-lg max-h-60 overflow-hidden flex flex-col">
                    {/* Search Input */}
                    <div className="p-2 border-b border-gray-100">
                        <input
                            ref={inputRef}
                            type="text"
                            value={searchTerm}
                            onChange={(e) => setSearchTerm(e.target.value)}
                            placeholder="Type 3+ characters to search..."
                            className="w-full px-2 py-1.5 text-sm border border-gray-200 rounded focus:border-blue-500 focus:ring-1 focus:ring-blue-500 outline-none"
                        />
                    </div>

                    {/* Options List */}
                    <div className="overflow-y-auto">
                        {filteredOptions.length === 0 ? (
                            <div className="px-3 py-6 text-center text-sm text-gray-400">
                                {searchTerm.length >= 3 ? 'No results found' : 'Type 3+ characters to search'}
                            </div>
                        ) : (
                            filteredOptions.map((option) => (
                                <div
                                    key={option.value}
                                    onClick={() => handleSelect(option.value)}
                                    className={`
                                        px-3 py-2 text-sm cursor-pointer
                                        ${option.value === value
                                            ? 'bg-blue-50 text-blue-700 font-medium'
                                            : 'text-gray-700 hover:bg-gray-50'
                                        }
                                    `}
                                >
                                    {option.label}
                                </div>
                            ))
                        )}
                    </div>
                </div>
            )}
        </div>
    )
}

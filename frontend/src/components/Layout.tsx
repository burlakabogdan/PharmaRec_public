import type { ReactNode } from 'react'
import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import {
    LayoutDashboard,
    FileText,
    ShieldAlert,
    Beaker,
    Activity,
    Pill,
    BookOpen,
    Share2,
    Ruler,
    Menu,
    X,
    Edit
} from 'lucide-react'
import { cn } from '../utils'

interface LayoutProps {
    children: ReactNode
}

const NAV_ITEMS = [
    { label: 'Dashboard', path: '/', icon: LayoutDashboard },
    { label: 'Ingest Text', path: '/ingest', icon: FileText },
    { label: 'Manual Entry', path: '/manual-entry', icon: Edit },
    { label: 'Review Queue', path: '/review', icon: ShieldAlert },
    { label: 'Recommend', path: '/recommend', icon: Beaker },
    { label: 'Knowledge Graph', path: '/graph', icon: Share2 },
]

const CATALOG_ITEMS = [
    { label: 'Drugs', path: '/catalog/drugs', icon: Pill },
    { label: 'Diseases', path: '/catalog/diseases', icon: Activity },
    { label: 'Lab Indicators', path: '/catalog/lab_indicators', icon: Activity },
    { label: 'Lab Units', path: '/catalog/lab_units', icon: Beaker },
    { label: 'Reference Ranges', path: '/catalog/reference_ranges', icon: Ruler },
    { label: 'Articles', path: '/catalog/articles', icon: BookOpen },
    { label: 'Raw Texts', path: '/catalog/raw_texts', icon: FileText },
]

const ADMIN_ITEMS = [
    { label: 'Clear Data', path: '/admin/clear-data', icon: ShieldAlert },
]

export function Layout({ children }: LayoutProps) {
    const location = useLocation()
    const [isMobileOpen, setIsMobileOpen] = useState(false)

    useEffect(() => {
        setIsMobileOpen(false)
    }, [location.pathname])

    return (
        <div className="flex h-screen bg-gray-50 text-gray-900 font-sans">
            {/* Sidebar */}
            <aside
                className={cn(
                    "fixed inset-y-0 left-0 w-64 bg-slate-900 text-white flex flex-col shadow-xl z-30 transition-transform duration-300 transform",
                    isMobileOpen ? "translate-x-0" : "-translate-x-full",
                    "md:static md:translate-x-0"
                )}
            >
                <div className="p-6 border-b border-slate-700 flex items-start justify-between">
                    <div>
                        <h1 className="text-xl font-bold tracking-tight bg-gradient-to-r from-teal-400 to-blue-500 bg-clip-text text-transparent">
                            PharmaRec
                        </h1>
                        <p className="text-xs text-slate-400 mt-1">GraphRAG Admin</p>
                    </div>
                    <button
                        type="button"
                        aria-label="Close menu"
                        onClick={() => setIsMobileOpen(false)}
                        className="md:hidden text-slate-300 hover:text-white"
                    >
                        <X size={20} />
                    </button>
                </div>

                <nav className="flex-1 overflow-y-auto py-4">
                    <div className="px-4 mb-2 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                        Main
                    </div>
                    <ul className="space-y-1 mb-6">
                        {NAV_ITEMS.map((item) => (
                            <li key={item.path}>
                                <Link
                                    to={item.path}
                                    className={cn(
                                        "flex items-center gap-3 px-4 py-3 mx-2 rounded-lg text-sm font-medium transition-colors",
                                        location.pathname === item.path
                                            ? "bg-blue-600 text-white shadow-md shadow-blue-500/20"
                                            : "text-slate-300 hover:bg-slate-800 hover:text-white"
                                    )}
                                >
                                    <item.icon size={18} />
                                    {item.label}
                                </Link>
                            </li>
                        ))}
                    </ul>

                    <div className="px-4 mb-2 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                        Catalogs
                    </div>
                    <ul className="space-y-1">
                        {CATALOG_ITEMS.map((item) => (
                            <li key={item.path}>
                                <Link
                                    to={item.path}
                                    className={cn(
                                        "flex items-center gap-3 px-4 py-3 mx-2 rounded-lg text-sm font-medium transition-colors",
                                        location.pathname.startsWith(item.path)
                                            ? "bg-blue-600 text-white shadow-md shadow-blue-500/20"
                                            : "text-slate-300 hover:bg-slate-800 hover:text-white"
                                    )}
                                >
                                    <item.icon size={18} />
                                    {item.label}
                                </Link>
                            </li>
                        ))}
                    </ul>

                    <div className="px-4 mt-6 mb-2 text-xs font-semibold text-slate-500 uppercase tracking-wider">
                        Admin
                    </div>
                    <ul className="space-y-1">
                        {ADMIN_ITEMS.map((item) => (
                            <li key={item.path}>
                                <Link
                                    to={item.path}
                                    className={cn(
                                        "flex items-center gap-3 px-4 py-3 mx-2 rounded-lg text-sm font-medium transition-colors",
                                        location.pathname === item.path
                                            ? "bg-red-600 text-white shadow-md shadow-red-500/20"
                                            : "text-slate-300 hover:bg-slate-800 hover:text-white"
                                    )}
                                >
                                    <item.icon size={18} />
                                    {item.label}
                                </Link>
                            </li>
                        ))}
                    </ul>
                </nav>

                <div className="p-4 border-t border-slate-700 text-xs text-slate-500 text-center">
                    v1.0.0
                </div>
            </aside>

            {isMobileOpen && (
                <div
                    className="fixed inset-0 bg-black/40 backdrop-blur-sm z-20 md:hidden"
                    onClick={() => setIsMobileOpen(false)}
                />
            )}

            {/* Main Content */}
            <main className="flex-1 overflow-auto flex flex-col min-h-screen">
                <div className="md:hidden flex items-center justify-between p-4 bg-white shadow-sm sticky top-0 z-10">
                    <button
                        type="button"
                        aria-label="Open menu"
                        onClick={() => setIsMobileOpen(true)}
                        className="text-slate-700 hover:text-slate-900"
                    >
                        <Menu size={24} />
                    </button>
                    <span className="text-sm font-semibold text-slate-800">PharmaRec</span>
                </div>
                <div className="container mx-auto p-4 md:p-8 max-w-7xl animate-fade-in">
                    {children}
                </div>
            </main>
        </div>
    )
}

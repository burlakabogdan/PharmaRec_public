import { useState, useEffect, useRef } from 'react'
import ForceGraph2D from 'react-force-graph-2d'
import { api, type GraphData } from '../api/client'
import { Share2, Info } from 'lucide-react'

const COLORS = {
    Drug: '#3b82f6', // blue-500
    Biomarker: '#10b981', // green-500
    LabIndicator: '#06b6d4', // cyan-500
    Condition: '#f59e0b', // amber-500
    Default: '#94a3b8' // slate-400
}

const getNodeColor = (type?: string | null) => {
    const t = type?.toLowerCase()
    if (t === 'drug') return COLORS.Drug
    if (t === 'biomarker') return COLORS.Biomarker
    if (t === 'labindicator' || t === 'lab_indicator' || t === 'lab') return COLORS.LabIndicator
    if (t === 'condition') return COLORS.Condition
    // backend currently returns "Source"/"Target" — align them to legend colors
    if (t === 'source') return COLORS.Drug
    if (t === 'target') return COLORS.Condition
    // fallback to original-case match if backend already uses capitalized strings
    if (type && (COLORS as any)[type]) return (COLORS as any)[type]
    return COLORS.Default
}

const EDGE_COLORS: Record<string, string> = {
    TREATS: '#10b981', // green-500
    INDICATED_FOR: '#10b981', // green-500
    CONTRAINDICATED_WITH: '#ef4444', // red-500
    INCREASES: '#3b82f6', // blue-500
    DECREASES: '#f97316', // orange-500
    CAUSES: '#a855f7', // purple-500
    HAS_SIDE_EFFECT: '#a855f7', // purple-500
    Default: '#cbd5e1' // slate-300
}

export function GraphVisualization() {
    const [data, setData] = useState<GraphData | null>(null);
    const [loading, setLoading] = useState(true);
    const containerRef = useRef<HTMLDivElement>(null);
    const [dimensions, setDimensions] = useState({ width: 800, height: 600 });

    useEffect(() => {
        api.getGraphData()
            .then(res => {
                setData(res);
                setLoading(false);
            })
            .catch(err => {
                console.error(err);
                setLoading(false);
            });

        const updateDimensions = () => {
            if (containerRef.current) {
                setDimensions({
                    width: containerRef.current.clientWidth,
                    height: containerRef.current.clientHeight
                });
            }
        };

        window.addEventListener('resize', updateDimensions);
        updateDimensions();

        // Initial delay to ensure container is rendered
        const timer = setTimeout(updateDimensions, 100);

        return () => {
            window.removeEventListener('resize', updateDimensions);
            clearTimeout(timer);
        };
    }, []);

    if (loading) {
        return (
            <div className="flex items-center justify-center p-20">
                <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-500"></div>
                <span className="ml-4 text-gray-500 font-mediumTransitioning text-lg">Building the graph...</span>
            </div>
        );
    }

    return (
        <div className="flex flex-col h-full space-y-6">
            <header className="flex flex-wrap justify-between items-center bg-white p-6 rounded-2xl border border-gray-100 shadow-sm gap-4 transition-all duration-300">
                <div className="flex items-center gap-4">
                    <div className="p-3 bg-blue-50 rounded-xl text-blue-600 shadow-sm shadow-blue-500/10">
                        <Share2 size={28} />
                    </div>
                    <div>
                        <h1 className="text-2xl font-bold text-gray-900">Knowledge Graph</h1>
                        <p className="text-gray-500 text-sm mt-0.5">Explore medical entities and verified relationships</p>
                    </div>
                </div>
                <div className="flex flex-col gap-2">
                    <div className="flex flex-wrap gap-4 bg-gray-50/50 p-3 rounded-xl border border-gray-100">
                        <span className="text-xs font-bold text-gray-400 uppercase tracking-widest mr-2 self-center">Nodes:</span>
                        <LegendItem label="Drug" color={COLORS.Drug} />
                        <LegendItem label="Biomarker" color={COLORS.Biomarker} />
                        <LegendItem label="Lab Indicator" color={COLORS.LabIndicator} />
                        <LegendItem label="Condition" color={COLORS.Condition} />
                    </div>
                    <div className="flex flex-wrap gap-4 bg-gray-50/50 p-3 rounded-xl border border-gray-100">
                        <span className="text-xs font-bold text-gray-400 uppercase tracking-widest mr-2 self-center">Relations:</span>
                        <LegendItem label="Treats" color={EDGE_COLORS.TREATS} isLine />
                        <LegendItem label="Contraindicated" color={EDGE_COLORS.CONTRAINDICATED_WITH} isLine />
                        <LegendItem label="Increases" color={EDGE_COLORS.INCREASES} isLine />
                        <LegendItem label="Decreases" color={EDGE_COLORS.DECREASES} isLine />
                    </div>
                </div>
            </header>

            <div
                ref={containerRef}
                className="flex-grow bg-white rounded-3xl border border-gray-100 shadow-[inset_0_2px_10px_rgba(0,0,0,0.02)] overflow-hidden relative min-h-[500px]"
                style={{ height: 'calc(100vh - 240px)' }}
            >
                {data && data.nodes.length > 0 ? (() => {
                    // Mark targets for styling and draw them last so they appear on top
                    const targetIds = new Set(
                        data.edges.map(e => typeof e.target === 'object' ? (e.target as any)?.id ?? e.target : e.target)
                    );

                    const nodesWithFlags = data.nodes.map(n => ({ ...n, isTarget: targetIds.has(n.id) }));
                    const orderedNodes = [
                        ...nodesWithFlags.filter(n => !n.isTarget),
                        ...nodesWithFlags.filter(n => n.isTarget)
                    ];

                    return (
                    <ForceGraph2D
                        graphData={{
                            nodes: orderedNodes,
                            links: data.edges.map(e => ({ ...e }))
                        }}
                        width={dimensions.width}
                        height={dimensions.height}
                        nodeLabel={(node: any) => `
                            <div style="background: rgba(17, 24, 39, 0.95); color: white; padding: 10px 14px; border-radius: 12px; font-size: 13px; font-family: sans-serif; box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1); border: 1px solid rgba(255, 255, 255, 0.1);">
                                <div style="font-weight: 700; margin-bottom: 4px; display: flex; align-items: center; gap: 6px;">
                                    <span style="width: 8px; height: 8px; border-radius: 50%; background: ${getNodeColor(node.type)}"></span>
                                    ${node.name}
                                </div>
                                <div style="color: rgba(255, 255, 255, 0.6); font-size: 11px; text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 2px;">Type: ${node.type}</div>
                                ${node.standard_name ? `<div style="font-style: italic; color: #94a3b8; padding-top: 4px; border-top: 1px solid rgba(255, 255, 255, 0.1); margin-top: 4px;">Ref: ${node.standard_name}</div>` : ''}
                            </div>
                        `}
                        nodeColor={(node: any) => getNodeColor(node.type)}
                        nodeRelSize={7}
                        linkDirectionalArrowLength={4}
                        linkDirectionalArrowRelPos={1}
                        linkCurvature={0.2}
                        linkWidth={(link: any) => Math.max(1, link.confidence_score * 3)}
                        linkLabel={(link: any) => `
                            <div style="background: rgba(255, 255, 255, 0.95); color: #1e293b; padding: 8px 12px; border-radius: 10px; font-size: 12px; font-family: sans-serif; box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1); border: 1px solid #e2e8f0;">
                                <span style="font-weight: 600; color: ${EDGE_COLORS[link.relation] || EDGE_COLORS.Default};">${link.relation}</span>
                                <div style="margin-top: 2px; color: #64748b; font-size: 10px;">Confidence: ${(link.confidence_score * 100).toFixed(1)}%</div>
                            </div>
                        `}
                        linkColor={(link: any) => EDGE_COLORS[link.relation] || EDGE_COLORS.Default}
                        nodeCanvasObject={(node: any, ctx, globalScale) => {
                            const label = node.name;
                            const fontSize = 12 / globalScale;
                            const radius = node.isTarget ? 10 : 6;
                            ctx.font = `${fontSize}px Inter, system-ui, sans-serif`;
                            const textRect = ctx.measureText(label);
                            const bckgDimensions = [textRect.width, fontSize].map(n => n + fontSize * 0.5);

                            // Node circle
                            ctx.beginPath();
                            ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI, false);
                            ctx.fillStyle = getNodeColor(node.type);
                            ctx.fill();

                            // Glowing effect
                            ctx.shadowColor = getNodeColor(node.type);
                            ctx.shadowBlur = (node.isTarget ? 14 : 10) / globalScale;
                            ctx.stroke();
                            ctx.shadowBlur = 0;

                            // Outline for targets
                            if (node.isTarget) {
                                ctx.lineWidth = 2 / globalScale;
                                ctx.strokeStyle = '#0f172a';
                                ctx.beginPath();
                                ctx.arc(node.x, node.y, radius + 2 / globalScale, 0, 2 * Math.PI);
                                ctx.stroke();
                            }

                            if (globalScale > 2) {
                                // Node label shadow
                                ctx.fillStyle = 'rgba(255, 255, 255, 0.8)';
                                ctx.fillRect(node.x - bckgDimensions[0] / 2, node.y + radius + 4 - bckgDimensions[1] / 2, bckgDimensions[0], bckgDimensions[1]);

                                // Node label text
                                ctx.textAlign = 'center';
                                ctx.textBaseline = 'middle';
                                ctx.fillStyle = '#1e293b';
                                ctx.fillText(label, node.x, node.y + radius + 4);
                            }
                        }}
                        nodePointerAreaPaint={(node: any, color, ctx) => {
                            ctx.fillStyle = color;
                            ctx.beginPath();
                            ctx.arc(node.x, node.y, 8, 0, 2 * Math.PI, false);
                            ctx.fill();
                        }}
                    />
                    )
                })() : (
                    <div className="flex flex-col items-center justify-center h-full text-gray-400 bg-gray-50/20">
                        <div className="p-6 bg-white rounded-full shadow-sm mb-6 border border-gray-100 opacity-20">
                            <Info size={64} className="text-gray-300" />
                        </div>
                        <h3 className="text-xl font-semibold text-gray-900 mb-2">No graph data found</h3>
                        <p className="max-w-xs text-center text-gray-500 leading-relaxed">
                            Your knowledge graph is currently empty. Try ingesting some documents to extract entities and relationships.
                        </p>
                    </div>
                )}
            </div>
        </div>
    );
}

function LegendItem({ label, color, isLine }: { label: string, color: string, isLine?: boolean }) {
    return (
        <div className="flex items-center gap-2.5 px-3 py-1.5 hover:bg-white hover:shadow-sm rounded-lg transition-all duration-200">
            {isLine ? (
                <div className="w-6 h-1 rounded-full shadow-inner" style={{ backgroundColor: color }}></div>
            ) : (
                <div className="w-3.5 h-3.5 rounded-full shadow-inner" style={{ backgroundColor: color }}></div>
            )}
            <span className="text-sm font-semibold text-gray-700 tracking-tight">{label}</span>
        </div>
    );
}


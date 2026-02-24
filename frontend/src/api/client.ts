import axios from "axios";

export const API_BASE_URL = "/api/v1";

export const apiClient = axios.create({
    baseURL: API_BASE_URL,
    headers: {
        "Content-Type": "application/json",
    },
});

// Types from OpenAPI
export interface IngestRequest {
    text?: string | null;
    source?: { type: "article" | "raw_text"; id: number } | null;
    metadata?: Record<string, any>;
    model_override?: "openai" | "anthropic" | "google" | "groq" | null;
}

export interface Drug {
    id: number;
    name: string;
    synonyms?: string[] | null;
    created_at: string;
}

export interface DrugUpdate {
    name?: string;
    synonyms?: string[];
}

export interface Disease {
    id: number;
    name: string;
    icd10_code?: string | null;
    created_at: string;
}

export interface DiseaseUpdate {
    name?: string;
    icd10_code?: string | null;
}

export interface ReviewRequest {
    decision: "APPROVE" | "REJECT";
    correction?: Record<string, any> | null;
}

export interface RecommendStructuredRequest {
    conditions: string[];
    labs?: Record<string, { value: number; unit: string }>;
    constraints?: Record<string, any>;
    top_k?: number;
    doc_ids?: string[];  // Array of document UUIDs
}

export interface Document {
    id: string;  // UUID
    title: string | null;
    source_id: number | null;
    created_at: string | null;
    source_type: string;
    source_title: string | null;
    source_authors: string | null;
    source_journal: string | null;
    source_year: number | null;
}

// API Functions
export const api = {
    ingest: async (data: IngestRequest) => {
        const response = await apiClient.post("/ingest", data);
        return response.data;
    },
    review: async (quarantineId: number, data: ReviewRequest) => {
        const response = await apiClient.post(`/review/${quarantineId}`, data);
        return response.data;
    },
    recommendStructured: async (data: RecommendStructuredRequest) => {
        const response = await apiClient.post("/recommend_structured", data);
        return response.data;
    },
    getDrugs: async (limit = 100, offset = 0) => {
        const response = await apiClient.get<Drug[]>("/catalog/drugs", { params: { limit, offset } });
        return response.data;
    },
    createDrug: async (name: string, synonyms: string[] = []) => {
        const response = await apiClient.post<Drug>("/catalog/drugs", { name, synonyms });
        return response.data;
    },
    deleteDrug: async (id: number) => {
        await apiClient.delete(`/catalog/drugs/${id}`);
    },
    getDiseases: async (limit = 100, offset = 0) => {
        const response = await apiClient.get<Disease[]>("/catalog/diseases", { params: { limit, offset } });
        return response.data;
    },
    createDisease: async (name: string, icd10_code?: string | null) => {
        const response = await apiClient.post<Disease>("/catalog/diseases", { name, icd10_code });
        return response.data;
    },
    updateDisease: async (id: number, data: DiseaseUpdate) => {
        const response = await apiClient.put<Disease>(`/catalog/diseases/${id}`, data);
        return response.data;
    },
    deleteDisease: async (id: number) => {
        await apiClient.delete(`/catalog/diseases/${id}`);
    },

    // Sources
    getArticles: async (limit = 100, offset = 0) => {
        const response = await apiClient.get<SourceArticle[]>("/catalog/sources_articles", { params: { limit, offset } });
        return response.data;
    },
    createArticle: async (data: SourceArticleCreate) => {
        const response = await apiClient.post<SourceArticle>("/catalog/sources_articles", data);
        return response.data;
    },
    deleteArticle: async (id: number) => {
        await apiClient.delete(`/catalog/sources_articles/${id}`);
    },

    getRawTexts: async (limit = 100, offset = 0) => {
        const response = await apiClient.get<SourceRawText[]>("/catalog/sources_raw_texts", { params: { limit, offset } });
        return response.data;
    },
    createRawText: async (data: SourceRawTextCreate) => {
        const response = await apiClient.post<SourceRawText>("/catalog/sources_raw_texts", data);
        return response.data;
    },
    deleteRawText: async (id: number) => {
        await apiClient.delete(`/catalog/sources_raw_texts/${id}`);
    },

    // Lab Indicators
    getLabIndicators: async (limit = 100, offset = 0) => {
        const response = await apiClient.get<LabIndicator[]>("/catalog/lab_indicators", { params: { limit, offset } });
        return response.data;
    },
    createLabIndicator: async (data: LabIndicatorCreate) => {
        const response = await apiClient.post<LabIndicator>("/catalog/lab_indicators", data);
        return response.data;
    },
    deleteLabIndicator: async (id: number) => {
        await apiClient.delete(`/catalog/lab_indicators/${id}`);
    },

    // Lab Units
    getLabUnits: async (limit = 100, offset = 0) => {
        const response = await apiClient.get<LabUnit[]>("/catalog/lab_units", { params: { limit, offset } });
        return response.data;
    },
    createLabUnit: async (data: LabUnitCreate) => {
        const response = await apiClient.post<LabUnit>("/catalog/lab_units", data);
        return response.data;
    },
    deleteLabUnit: async (id: number) => {
        await apiClient.delete(`/catalog/lab_units/${id}`);
    },

    // Lab Indicator Reference Ranges
    getLabIndicatorReferenceRanges: async (indicatorId: number, limit = 100, offset = 0) => {
        const response = await apiClient.get<LabIndicatorReferenceRange[]>(
            `/catalog/lab_indicators/${indicatorId}/reference_ranges`,
            { params: { limit, offset } }
        );
        return response.data;
    },
    createLabIndicatorReferenceRange: async (indicatorId: number, data: LabIndicatorReferenceRangeCreate) => {
        const response = await apiClient.post<LabIndicatorReferenceRange>(
            `/catalog/lab_indicators/${indicatorId}/reference_ranges`,
            data
        );
        return response.data;
    },
    updateLabIndicatorReferenceRange: async (
        indicatorId: number,
        rangeId: number,
        data: LabIndicatorReferenceRangeUpdate
    ) => {
        const response = await apiClient.put<LabIndicatorReferenceRange>(
            `/catalog/lab_indicators/${indicatorId}/reference_ranges/${rangeId}`,
            data
        );
        return response.data;
    },
    deleteLabIndicatorReferenceRange: async (indicatorId: number, rangeId: number) => {
        await apiClient.delete(`/catalog/lab_indicators/${indicatorId}/reference_ranges/${rangeId}`);
    },

    // Admin
    clearData: async (mode: "graph" | "full") => {
        const response = await apiClient.post<ClearDataResponse>("/admin/clear-data", { mode });
        return response.data;
    },
    getDashboardStats: async () => {
        const response = await apiClient.get<DashboardStats>("/admin/stats");
        return response.data;
    },
    getGraphData: async () => {
        const response = await apiClient.get<GraphData>("/graph/data");
        return response.data;
    },
    getDocuments: async (limit = 100, offset = 0) => {
        const response = await apiClient.get<Document[]>("/documents", { params: { limit, offset } });
        return response.data;
    },

    // Manual Graph Entry
    createManualFact: async (data: ManualFactCreate) => {
        const response = await apiClient.post<ManualFactResponse>("/graph/facts/manual", data);
        return response.data;
    },
};

export interface DashboardStats {
    total_drugs: number;
    total_labs: number;
    pending_reviews: number;
    documents_ingested: number;
    recent_activity: ExecutionLog[];
}

export interface ExecutionLog {
    id: string;
    endpoint?: string | null;
    operation?: string | null;
    model_used: string;
    execution_time_ms?: number | null;
    cost_usd?: number | null;
    request_data?: any;
    response_data?: any;
    created_at: string;
}

export interface ClearDataRequest {
    mode: "graph" | "full";
}

export interface ClearDataResponse {
    status: string;
    message: string;
    counts_before: Record<string, number | null>;
    counts_after: Record<string, number | null>;
}

// Source Types
export interface SourceArticle {
    source: { type: "article", id: number };
    id?: number; // Depending on how backend returns, but schema says source ref + fields. Actually spec says "SourceArticleResponse" has "source" ref.
    // Wait, let's check spec carefully. SourceArticleResponse properties: source (SourceRef), title, authors...
    // But usually there is an ID at top level? Spec: "SourceArticleResponse": properties: {source: SourceRef, title...}
    // "SourceRef": {type, id}.
    // So the ID of the article IS likely source.id if type is article. 
    // The GET /catalog/sources_articles return array of SourceArticleResponse.
    // The DELETE /catalog/sources_articles/{source_id} takes source_id.
    created_at: string;
    title: string;
    authors?: string | null;
    doi?: string | null;
    journal?: string | null;
    year?: number | null;
    pages?: string | null;
    article_text?: string | null;
    pdf_url?: string | null;
    ingested?: boolean | null;
}

export interface SourceArticleCreate {
    title: string;
    authors?: string | null;
    doi?: string | null;
    journal?: string | null;
    year?: number | null;
    pages?: string | null;
    article_text?: string | null;
    pdf_url?: string | null;
}

export interface SourceArticleUpdate {
    title?: string;
    authors?: string | null;
    doi?: string | null;
    journal?: string | null;
    year?: number | null;
    pages?: string | null;
    article_text?: string | null;
    pdf_url?: string | null;
}

export interface SourceRawText {
    source: { type: "raw_text", id: number };
    id?: number;
    created_at: string;
    title: string;
    text: string;
    ingested?: boolean | null;
}

export interface SourceRawTextCreate {
    title: string;
    text: string;
}

export interface SourceRawTextUpdate {
    title?: string;
    text?: string;
}

// Lab Indicator Types
export interface LabIndicator {
    id: number;
    code: string;
    name: string;
    loinc_code?: string | null;
    synonyms?: string[] | null;
    description?: string | null;
    default_unit_id?: number | null;
    critical_low?: number | null;
    critical_high?: number | null;
    created_at: string;
}

export interface LabIndicatorCreate {
    code: string;
    name: string;
    loinc_code?: string | null;
    synonyms?: string[] | null;
    description?: string | null;
    default_unit_id?: number | null;
    critical_low?: number | null;
    critical_high?: number | null;
}

export interface LabIndicatorUpdate {
    code?: string | null;
    name?: string | null;
    loinc_code?: string | null;
    synonyms?: string[] | null;
    description?: string | null;
    default_unit_id?: number | null;
    critical_low?: number | null;
    critical_high?: number | null;
}

// Lab Unit Types
export interface LabUnit {
    id: number;
    symbol: string;
    name: string;
    created_at: string;
}

export interface LabUnitCreate {
    symbol: string;
    name: string;
}

export interface LabUnitUpdate {
    symbol?: string;
    name?: string;
}

export interface GraphNode {
    id: number;
    name: string;
    type: string;
    standard_name?: string | null;
}

export interface GraphEdge {
    id: number;
    source: number;
    target: number;
    relation: string;
    confidence_score: number;
}

export interface GraphData {
    nodes: GraphNode[];
    edges: GraphEdge[];
}

// Lab Indicator Reference Range Types
export interface LabIndicatorReferenceRange {
    id: number;
    indicator_id: number;
    category: string;
    sex: "MALE" | "FEMALE" | "BOTH";
    age_min_years?: number | null;
    age_max_years?: number | null;
    min?: number | null;
    max?: number | null;
    source?: string | null;
}

export interface LabIndicatorReferenceRangeCreate {
    category: string;
    sex: "MALE" | "FEMALE" | "BOTH";
    age_min_years?: number | null;
    age_max_years?: number | null;
    min?: number | null;
    max?: number | null;
    source?: string | null;
}

export interface LabIndicatorReferenceRangeUpdate {
    category?: string | null;
    sex?: "MALE" | "FEMALE" | "BOTH" | null;
    age_min_years?: number | null;
    age_max_years?: number | null;
    min?: number | null;
    max?: number | null;
    source?: string | null;
}

// Manual Graph Entry Types
export interface ManualFactCreate {
    source_name: string;
    source_type: "Drug" | "Biomarker" | "Condition";
    target_name: string;
    target_type: "Drug" | "Biomarker" | "Condition";
    relation: string;
    confidence_score: number; // required, 0.0-1.0
    source_doc_id: string; // UUID of raw_text document
    original_quote: string; // required
    intensity?: string | null;
    frequency?: string | null;
    evidence_level?: string | null;
    context?: string | null;
    quantitative_value?: string | null;
    reason?: string | null;
}

export interface ManualFactResponse {
    status: string;
    quarantine_id: number;
    message: string;
    source_node_id?: number | null;
    target_node_id?: number | null;
}


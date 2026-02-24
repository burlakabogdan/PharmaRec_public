import { Routes, Route } from 'react-router-dom'
import { Layout } from './components/Layout'
import { Dashboard } from './pages/Dashboard'
import { IngestPage } from './pages/Ingest'
import { ReviewPage } from './pages/Review'
import { RecommendPage } from './pages/Recommend'
import { CatalogDrugs } from './pages/CatalogDrugs'
import { CatalogDiseases } from './pages/CatalogDiseases'
import { CatalogArticles } from './pages/CatalogArticles'
import { CatalogRawTexts } from './pages/CatalogRawTexts'
import { CatalogLabIndicators } from './pages/CatalogLabIndicators'
import { CatalogLabUnits } from './pages/CatalogLabUnits'
import { CatalogReferenceRanges } from './pages/CatalogReferenceRanges'
import { AdminClearData } from './pages/AdminClearData'
import { GraphVisualization } from './pages/GraphVisualization'
import { ManualEntry } from './pages/ManualEntry'

function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Dashboard />} />
        <Route path="/ingest" element={<IngestPage />} />
        <Route path="/review" element={<ReviewPage />} />
        <Route path="/recommend" element={<RecommendPage />} />
        <Route path="/graph" element={<GraphVisualization />} />
        <Route path="/manual-entry" element={<ManualEntry />} />
        <Route path="/catalog/drugs" element={<CatalogDrugs />} />
        <Route path="/catalog/diseases" element={<CatalogDiseases />} />
        <Route path="/catalog/lab_indicators" element={<CatalogLabIndicators />} />
        <Route path="/catalog/lab_units" element={<CatalogLabUnits />} />
        <Route path="/catalog/reference_ranges" element={<CatalogReferenceRanges />} />
        <Route path="/catalog/articles" element={<CatalogArticles />} />
        <Route path="/catalog/raw_texts" element={<CatalogRawTexts />} />
        <Route path="/admin/clear-data" element={<AdminClearData />} />
        <Route path="/catalog/*" element={<div className="p-4">Catalog Placeholder (Diseases coming soon)</div>} />
      </Routes>
    </Layout>
  )
}

export default App

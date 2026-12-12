import { Routes, Route } from 'react-router-dom'

import { AppLayout } from './components/layout/AppLayout'

import OverviewPage from './pages/OverviewPage'
import CostIntelligencePage from './pages/CostIntelligencePage'
import ModulePage from './pages/ModulePage'
import SystemPage from './pages/SystemPage'
import DatasetsPage from './pages/DatasetsPage'

import {
  SuppliersPage,
  RecurringPage,
  InvestigationsPage,
  RecoveryPage,
  AuditPage,
  ReportsPage,
} from './pages/FinancialWorkspaces'

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<OverviewPage />} />
        <Route path="/intelligence" element={<CostIntelligencePage />} />
        <Route path="/suppliers" element={<SuppliersPage />} />
        <Route path="/recurring" element={<RecurringPage />} />
        <Route path="/investigations" element={<InvestigationsPage />} />
        <Route path="/recovery" element={<RecoveryPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/datasets" element={<DatasetsPage />} />
        <Route path="/system" element={<SystemPage />} />
        <Route path="*" element={<ModulePage title="Page not found" />} />
      </Route>
    </Routes>
  )
}

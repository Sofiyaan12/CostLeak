import WorkspaceGate from './pages/WorkspaceGate'
import { Routes, Route } from 'react-router-dom'

import { AppLayout } from './components/layout/AppLayout'

import { lazy, Suspense } from 'react'
const WelcomePage = lazy(() => import('./pages/WelcomePage'))
const ContactPage = lazy(() => import('./pages/HelpPage').then(m => ({default:m.ContactPage})))
const HelpPage = lazy(() => import('./pages/HelpPage'))
const WarehousePage = lazy(() => import('./pages/WarehousePage'))
const OverviewPage = lazy(() => import('./pages/OverviewPage'))
const CostIntelligencePage = lazy(() => import('./pages/CostIntelligencePage'))
const ModulePage = lazy(() => import('./pages/ModulePage'))
const SystemPage = lazy(() => import('./pages/SystemPage'))
const DatasetsPage = lazy(() => import('./pages/DatasetsPage'))
const SuppliersPage = lazy(() => import('./pages/FinancialWorkspaces').then(module => ({default: module.SuppliersPage})))
const RecurringPage = lazy(() => import('./pages/FinancialWorkspaces').then(module => ({default: module.RecurringPage})))
const InvestigationsPage = lazy(() => import('./pages/FinancialWorkspaces').then(module => ({default: module.InvestigationsPage})))
const RecoveryPage = lazy(() => import('./pages/FinancialWorkspaces').then(module => ({default: module.RecoveryPage})))
const AuditPage = lazy(() => import('./pages/FinancialWorkspaces').then(module => ({default: module.AuditPage})))
const ReportsPage = lazy(() => import('./pages/FinancialWorkspaces').then(module => ({default: module.ReportsPage})))

export default function App() {
  return (
    <Suspense fallback={<div role="status" className="p-6">Loading workspace...</div>}>
    <Routes>
      <Route path="/welcome" element={<WelcomePage />} />
      <Route element={<AppLayout />}>
        <Route path="/contact" element={<ContactPage />} />
        <Route path="/help" element={<HelpPage />} />
        <Route element={<WorkspaceGate />}>
        <Route index element={<OverviewPage />} />
        <Route path="/intelligence" element={<CostIntelligencePage />} />
        <Route path="/suppliers" element={<SuppliersPage />} />
        <Route path="/recurring" element={<RecurringPage />} />
        <Route path="/investigations" element={<InvestigationsPage />} />
        <Route path="/recovery" element={<RecoveryPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/reports" element={<ReportsPage />} />
        <Route path="/warehouse" element={<WarehousePage />} />
        <Route path="/datasets" element={<DatasetsPage />} />
        <Route path="/system" element={<SystemPage />} />
        <Route path="*" element={<ModulePage title="Page not found" />} />
        </Route>
      </Route>
    </Routes>
    </Suspense>
  )
}

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import { Shell } from './components/Shell'
import { DashboardPage } from './pages/DashboardPage'
import { AssessmentsPage } from './pages/AssessmentsPage'
import { AssessmentPage } from './pages/AssessmentPage'
import { RunMonitorPage } from './pages/RunMonitorPage'
import { FindingsPage } from './pages/FindingsPage'
import { EvidencePage } from './pages/EvidencePage'
import { RunsPage } from './pages/RunsPage'
import { ReportsPage } from './pages/ReportsPage'
import { AuditPage } from './pages/AuditPage'
import { SystemPage } from './pages/SystemPage'
import { NotFoundPage } from './pages/NotFoundPage'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
})

export function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route element={<Shell />}>
            <Route index element={<DashboardPage />} />
            <Route path="assessments" element={<AssessmentsPage />} />
            <Route path="assessments/:assessmentId" element={<AssessmentPage />} />
            <Route path="assessments/:assessmentId/runs/:runId" element={<RunMonitorPage />} />
            <Route path="findings" element={<FindingsPage />} />
            <Route path="evidence" element={<EvidencePage />} />
            <Route path="runs" element={<RunsPage />} />
            <Route path="reports" element={<ReportsPage />} />
            <Route path="audit" element={<AuditPage />} />
            <Route path="system" element={<SystemPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  )
}

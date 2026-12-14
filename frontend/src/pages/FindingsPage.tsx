import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '../components/PageHeader'
import { FindingsView } from './FindingsView'

export function FindingsPage() {
  const [params] = useSearchParams()
  const assessmentId = params.get('assessment') ?? undefined
  return (
    <div className="stack">
      <PageHeader
        eyebrow="Review"
        title="Findings"
        description="Observations are labelled by confidence and classification. Severity is a conservative SCOPEX assessment, not a proof of exploitability."
      />
      <FindingsView assessmentId={assessmentId} />
    </div>
  )
}

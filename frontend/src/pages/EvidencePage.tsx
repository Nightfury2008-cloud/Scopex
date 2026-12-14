import { useSearchParams } from 'react-router-dom'
import { PageHeader } from '../components/PageHeader'
import { EvidenceView } from './EvidenceView'

export function EvidencePage() {
  const [params] = useSearchParams()
  return (
    <div className="stack">
      <PageHeader
        eyebrow="Provenance"
        title="Evidence Vault"
        description="Content-addressed artifacts with immutable hashes. Verification recomputes SHA-256 locally and surfaces mismatches."
      />
      <EvidenceView
        key={params.get('selected') ?? 'none'}
        assessmentId={params.get('assessment') ?? undefined}
        initialSelected={params.get('selected')}
      />
    </div>
  )
}

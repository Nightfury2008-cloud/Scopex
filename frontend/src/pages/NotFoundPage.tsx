import { Link } from 'react-router-dom'
import { EmptyState } from '../components/States'
import { Icon } from '../components/Icon'

export function NotFoundPage() {
  return (
    <EmptyState
      icon="search"
      title="Page not found"
      action={
        <Link className="button primary" to="/">
          <Icon name="dashboard" /> Return to dashboard
        </Link>
      }
    >
      The requested local view does not exist.
    </EmptyState>
  )
}

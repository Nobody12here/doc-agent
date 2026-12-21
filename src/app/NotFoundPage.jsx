import { Link } from 'react-router';

export default function NotFoundPage() {
  return (
    <div className="container" style={{ paddingBlock: 'var(--space-12)' }}>
      <title>Page not found | Sahulat Agent</title>
      <h1>This page does not exist</h1>
      <p style={{ marginBlock: 'var(--space-4)' }}>Check the address, or start again from the home page.</p>
      <Link to="/" className="button">Go to the home page</Link>
    </div>
  );
}

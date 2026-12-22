import { useState } from 'react';
import { Link } from 'react-router';
import Comparison from '../../components/status/Comparison.jsx';
import StatusStamp from '../../components/status/StatusStamp.jsx';
import { api } from '../../lib/api.js';
import styles from './Requests.module.css';

/**
 * A request as our records hold it. A draft gets Submit and Discard: the citizen's own decision,
 * made here, never by the assistant.
 */
export default function RequestCard({ request: initial, onChange, linkToDetail = true }) {
  const [request, setRequest] = useState(initial);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  async function act(action) {
    setBusy(true);
    setError('');
    try {
      const { request: updated } = await api(`/requests/${request.reference}/${action}`, { method: 'POST' });
      setRequest(updated);
      onChange?.(updated);
    } catch (problem) {
      setError(problem.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.card}>
      <div className={styles.top}>
        <div>
          <p className={styles.title}>{request.title}</p>
          <span className="reference">{request.reference}</span>
        </div>
        <StatusStamp status={request.status} />
      </div>
      {request.kind === 'correction' ? (
        <>
          <p className={styles.field}>{request.field} on demo record <span className="reference">{request.record_id}</span></p>
          <Comparison from={request.from} to={request.to} />
        </>
      ) : (
        <dl className={styles.details}>
          <div><dt>Type</dt><dd>{request.category}</dd></div>
          <div><dt>Where</dt><dd>{request.location}</dd></div>
          <div><dt>What happened</dt><dd>{request.description}</dd></div>
        </dl>
      )}
      <div className={styles.bottom}>
        {request.status === 'draft' && (
          <>
            <p>Check the details. Nothing is sent until you submit, and an officer decides before anything changes.</p>
            <div className="actions">
              <button type="button" className="button" onClick={() => act('submit')} disabled={busy}>Submit for officer review</button>
              <button type="button" className="button secondary" onClick={() => act('withdraw')} disabled={busy}>Discard draft</button>
            </div>
          </>
        )}
        {request.status === 'pending' && <p>Sent. Your record stays the same until an officer approves the change.</p>}
        {error && <p className={styles.error} role="alert">{error}</p>}
        {linkToDetail && <Link to={`/requests/${request.reference}`}>See the request and its history</Link>}
      </div>
    </div>
  );
}

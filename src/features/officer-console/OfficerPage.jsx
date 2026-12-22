import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router';
import { TriangleAlert } from 'lucide-react';
import Comparison from '../../components/status/Comparison.jsx';
import StatusStamp from '../../components/status/StatusStamp.jsx';
import { api } from '../../lib/api.js';
import styles from './OfficerPage.module.css';

const VIEWS = { pending: 'Waiting for a decision', decided: 'Decided', all: 'All submitted requests' };
const WHO = { assistant: 'Assistant', citizen: 'Citizen', officer: 'Officer' };
const when = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' });

function Decision({ request, onDecide }) {
  const [step, setStep] = useState('choose');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const field = useRef(null);

  async function send(action, body) {
    setBusy(true);
    setError('');
    try {
      await onDecide(action, body);
    } catch (problem) {
      setError(problem.message);
      setStep('choose');
    } finally {
      setBusy(false);
    }
  }

  function reject(event) {
    event.preventDefault();
    if (reason.trim().length >= 10) send('reject', { reason });
    else {
      setError('Write a reason of at least 10 characters. The citizen will read it.');
      field.current.focus();
    }
  }

  if (request.status !== 'pending') return null;

  if (step === 'approve') {
    return (
      <div>
        <p id="confirm-approval">
          <strong>Approve this {request.kind === 'correction' ? 'change' : 'complaint'}?</strong>{' '}
          {request.kind === 'correction' ? 'The demo record changes at once.' : ''} You cannot undo the decision.
        </p>
        <div className={styles.actions}>
          {/* oxlint-disable-next-line jsx-a11y/no-autofocus -- it replaces the button that was just pressed */}
          <button type="button" className="button" autoFocus aria-describedby="confirm-approval" disabled={busy} onClick={() => send('approve')}>Yes, approve</button>
          <button type="button" className="button secondary" onClick={() => setStep('choose')}>Go back</button>
        </div>
      </div>
    );
  }

  if (step === 'reject') {
    return (
      <form onSubmit={reject} noValidate>
        <label htmlFor="reason">Reason for rejecting</label>
        <p id="reason-hint" className={styles.hint}>The citizen will see this.</p>
        {/* oxlint-disable jsx-a11y/no-autofocus -- it replaces the button that was just pressed */}
        <textarea
          ref={field}
          id="reason"
          rows={3}
          maxLength={500}
          autoFocus
          value={reason}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? 'reason-hint reason-error' : 'reason-hint'}
          onChange={(event) => { setReason(event.target.value); setError(''); }}
        />
        {/* oxlint-enable jsx-a11y/no-autofocus */}
        {error && <p id="reason-error" className={styles.error}>{error}</p>}
        <div className={styles.actions}>
          <button type="submit" className="button danger" disabled={busy}>Reject request</button>
          <button type="button" className="button secondary" onClick={() => setStep('choose')}>Go back</button>
        </div>
      </form>
    );
  }

  return (
    <>
      {error && <p className={styles.error} role="alert">{error}</p>}
      <div className={styles.actions}>
        <button type="button" className="button" onClick={() => setStep('approve')}>Approve</button>
        <button type="button" className="button secondary" onClick={() => setStep('reject')}>Reject</button>
      </div>
    </>
  );
}

function Details({ request }) {
  if (request.kind === 'correction') {
    return (
      <>
        <p className={styles.hint}>{request.field} on demo record <span className="reference">{request.record_id}</span></p>
        <div className={styles.values}><Comparison from={request.from} to={request.to} /></div>
        {request.record_changed && (
          <p className={styles.warning}>
            <TriangleAlert aria-hidden="true" />
            <span>The record now says “{request.record_now}”, not what this request started from. Approving is blocked; reject it and ask for a new request.</span>
          </p>
        )}
      </>
    );
  }
  return (
    <dl className={styles.details}>
      <div><dt>Type</dt><dd>{request.category}</dd></div>
      <div><dt>Where</dt><dd>{request.location}</dd></div>
      <div><dt>What happened</dt><dd>{request.description}</dd></div>
    </dl>
  );
}

export default function OfficerPage() {
  const [view, setView] = useState('pending');
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [openReference, setOpenReference] = useState(null);
  const heading = useRef(null);

  useEffect(() => {
    const controller = new AbortController();
    api(`/officer/requests?view=${view}`, { signal: controller.signal })
      .then((loaded) => {
        setData(loaded);
        setError('');
        setOpenReference((current) => (loaded.requests.some((r) => r.reference === current) ? current : loaded.requests[0]?.reference ?? null));
      })
      .catch((problem) => { if (!controller.signal.aborted) setError(problem.message); });
    return () => controller.abort();
  }, [view]);

  const requests = data?.requests ?? [];
  const open = requests.find(({ reference }) => reference === openReference);

  function show(reference) {
    setOpenReference(reference);
    heading.current?.focus();
  }

  async function decide(action, body) {
    const { request: updated } = await api(`/officer/requests/${open.reference}/${action}`, { method: 'POST', body });
    setData((current) => ({
      waiting: current.waiting - 1,
      requests: current.requests.map((r) => (r.reference === updated.reference ? updated : r)),
    }));
    heading.current?.focus();
  }

  return (
    <div className={`container ${styles.page}`}>
      <title>Officer review | Sahulat Agent</title>
      <section aria-labelledby="queue-heading">
        <h1 id="queue-heading">Requests to review</h1>
        <p className={styles.count}>
          {data ? `${data.waiting} waiting.` : 'Loading.'} Demo requests from the demo citizens. <Link to="/officer/audit">Audit log</Link>
        </p>
        <div className={styles.filter}>
          <label htmlFor="view">Show</label>
          <select id="view" value={view} onChange={(event) => setView(event.target.value)}>
            {Object.entries(VIEWS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        {error && <p className={styles.error} role="alert">{error}</p>}
        {data && requests.length === 0 && <p>Nothing here. Requests appear once a citizen submits them.</p>}
        <ul className={styles.queue}>
          {requests.map(({ reference, title, status, citizen }) => (
            <li key={reference}>
              <button type="button" aria-current={reference === openReference ? 'true' : undefined} onClick={() => show(reference)}>
                <span className="reference">{reference}</span>
                <b>{title}</b>
                <span className={styles.hint}>{citizen}</span>
                <StatusStamp status={status} />
              </button>
            </li>
          ))}
        </ul>
      </section>

      {open && (
        <section className={styles.request} aria-labelledby="request-heading">
          <p className="reference">{open.reference}</p>
          <h2 id="request-heading" ref={heading} tabIndex={-1}>{open.title}</h2>
          <p className={styles.hint}>From {open.citizen}</p>
          <StatusStamp status={open.status} />
          <Details request={open} />
          <Decision key={`${open.reference}-${open.status}`} request={open} onDecide={decide} />
          <h3 className={styles.historyHeading}>History</h3>
          <ol className={styles.history}>
            {open.timeline.map((event) => (
              <li key={`${event.created_at}-${event.status}`}>
                <b>{WHO[event.actor]}</b> <time dateTime={new Date(event.created_at).toISOString()}>{when.format(event.created_at)}</time>
                <p>{event.note}</p>
              </li>
            ))}
          </ol>
        </section>
      )}
    </div>
  );
}

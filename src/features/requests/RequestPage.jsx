import { useState } from 'react';
import { Link, useLoaderData } from 'react-router';
import RequestCard from './RequestCard.jsx';
import styles from './Requests.module.css';

const WHO = { assistant: 'Assistant', citizen: 'You', officer: 'Officer' };
const when = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeStyle: 'short' });

function RequestView({ initial }) {
  const [request, setRequest] = useState(initial);

  return (
    <div className="container page">
      <title>{`${request.reference} | Sahulat Agent`}</title>
      <Link to="/requests" className={styles.back}>My requests</Link>
      <h1>{request.title}</h1>
      <div className={styles.detail}>
        <RequestCard request={request} onChange={setRequest} linkToDetail={false} />
        <section aria-labelledby="history-heading">
          <h2 id="history-heading">History</h2>
          <ol className={styles.timeline}>
            {request.timeline.map((event) => (
              <li key={`${event.created_at}-${event.status}`}>
                <p><b>{WHO[event.actor]}</b> <time dateTime={new Date(event.created_at).toISOString()}>{when.format(event.created_at)}</time></p>
                <p>{event.note}</p>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </div>
  );
}

export default function RequestPage() {
  const { request } = useLoaderData();
  // A new key per request, so moving from one request to another starts fresh.
  return <RequestView key={request.reference} initial={request} />;
}

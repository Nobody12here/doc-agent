import { Link, useRevalidator, useRouteError } from 'react-router';

/** Shown in place of a page whose data could not be loaded. */
export default function ErrorPage() {
  const error = useRouteError();
  const { revalidate, state } = useRevalidator();
  const missing = error.status === 404;
  // Only errors from our own API carry a message written for visitors.
  const message = Number.isInteger(error.status) && error.message ? error.message : 'Something went wrong. Try again.';

  return (
    <div className="container page">
      <title>{missing ? 'Not found | Sahulat Agent' : 'Problem loading | Sahulat Agent'}</title>
      <h1>{missing ? 'Nothing here' : 'This page did not load'}</h1>
      <p className="lede" role="alert">{message}</p>
      <div className="actions">
        {!missing && (
          <button type="button" className="button" disabled={state === 'loading'} onClick={revalidate}>
            {state === 'loading' ? 'Trying again' : 'Try again'}
          </button>
        )}
        <Link to="/services" className="button secondary">See all services</Link>
      </div>
    </div>
  );
}

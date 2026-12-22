import { Link } from 'react-router';
import { useUser } from '../../lib/session.js';

export default function OfficerOnly({ children }) {
  const user = useUser();
  if (user?.role === 'officer') return children;
  return (
    <div className="container page">
      <title>Officer review | Sahulat Agent</title>
      <h1>Officers only</h1>
      <p className="lede">
        {user ? `You are signed in as ${user.name}, a citizen account.` : 'This page is for the demo officer.'} Sign in with the
        officer account to review requests.
      </p>
      <div className="actions"><Link to="/sign-in" state={{ from: '/officer' }} className="button">Sign in as an officer</Link></div>
    </div>
  );
}

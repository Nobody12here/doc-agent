import { Link } from 'react-router';

export default function NotFoundPage() {
  return (
    <div className="container page">
      <title>Page not found | Sahulat Agent</title>
      <h1>This page does not exist</h1>
      <p className="lede">Check the address, or start again from the home page.</p>
      <div className="actions"><Link to="/" className="button">Go to the home page</Link></div>
    </div>
  );
}

import { createBrowserRouter, RouterProvider } from 'react-router';
import Layout from '../components/layout/Layout.jsx';
import AssistantPage from '../features/assistant/AssistantPage.jsx';
import HomePage from '../features/home/HomePage.jsx';
import AuditPage from '../features/officer-console/AuditPage.jsx';
import OfficerPage from '../features/officer-console/OfficerPage.jsx';
import DocumentPage from '../features/services/DocumentPage.jsx';
import ServicePage from '../features/services/ServicePage.jsx';
import RequestPage from '../features/requests/RequestPage.jsx';
import RequestsPage from '../features/requests/RequestsPage.jsx';
import ServicesPage from '../features/services/ServicesPage.jsx';
import OfficerOnly from '../features/sign-in/OfficerOnly.jsx';
import SignInPage from '../features/sign-in/SignInPage.jsx';
import { api } from '../lib/api.js';
import ErrorPage from './ErrorPage.jsx';
import NotFoundPage from './NotFoundPage.jsx';

const load = (path) => ({ params, request }) => api(path(params), { signal: request.signal });

// Signed out, or an officer: the page explains instead of showing an error.
const loadRequests = ({ request }) => api('/requests', { signal: request.signal }).catch((error) => {
  if ([401, 403].includes(error.status)) return null;
  throw error;
});

// Not an officer: OfficerOnly shows the sign-in prompt instead of the page.
const loadAudit = ({ request }) => api('/officer/audit', { signal: request.signal }).catch((error) => {
  if ([401, 403].includes(error.status)) return { entries: [] };
  throw error;
});

// Pages that need no server data still work when the server is down.
const loadSession = ({ request }) => api('/session', { signal: request.signal, wait: 3000 }).catch(() => ({ user: null }));

const router = createBrowserRouter([
  {
    id: 'session',
    loader: loadSession,
    element: <Layout />,
    HydrateFallback: () => <p className="container page">Loading</p>,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/services', loader: load(() => '/services'), element: <ServicesPage />, errorElement: <ErrorPage /> },
      { path: '/services/:id', loader: load(({ id }) => `/services/${encodeURIComponent(id)}`), element: <ServicePage />, errorElement: <ErrorPage /> },
      { path: '/documents/:id', loader: load(({ id }) => `/documents/${encodeURIComponent(id)}`), element: <DocumentPage />, errorElement: <ErrorPage /> },
      { path: '/assistant', element: <AssistantPage /> },
      { path: '/requests', loader: loadRequests, element: <RequestsPage />, errorElement: <ErrorPage /> },
      { path: '/requests/:reference', loader: load(({ reference }) => `/requests/${encodeURIComponent(reference)}`), element: <RequestPage />, errorElement: <ErrorPage /> },
      { path: '/officer', element: <OfficerOnly><OfficerPage /></OfficerOnly> },
      { path: '/officer/audit', loader: loadAudit, element: <OfficerOnly><AuditPage /></OfficerOnly>, errorElement: <ErrorPage /> },
      { path: '/sign-in', element: <SignInPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}

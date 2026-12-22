import { createBrowserRouter, RouterProvider } from 'react-router';
import Layout from '../components/layout/Layout.jsx';
import AssistantPage from '../features/assistant/AssistantPage.jsx';
import HomePage from '../features/home/HomePage.jsx';
import OfficerPage from '../features/officer-console/OfficerPage.jsx';
import DocumentPage from '../features/services/DocumentPage.jsx';
import ServicePage from '../features/services/ServicePage.jsx';
import ServicesPage from '../features/services/ServicesPage.jsx';
import OfficerOnly from '../features/sign-in/OfficerOnly.jsx';
import SignInPage from '../features/sign-in/SignInPage.jsx';
import { api } from '../lib/api.js';
import ErrorPage from './ErrorPage.jsx';
import NotFoundPage from './NotFoundPage.jsx';

const load = (path) => ({ params, request }) => api(path(params), { signal: request.signal });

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
      { path: '/officer', element: <OfficerOnly><OfficerPage /></OfficerOnly> },
      { path: '/sign-in', element: <SignInPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}

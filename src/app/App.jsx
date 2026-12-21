import { createBrowserRouter, RouterProvider } from 'react-router';
import Layout from '../components/layout/Layout.jsx';
import HomePage from '../features/home/HomePage.jsx';
import AssistantPage from '../features/assistant/AssistantPage.jsx';
import OfficerPage from '../features/officer-console/OfficerPage.jsx';
import NotFoundPage from './NotFoundPage.jsx';

const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      { path: '/', element: <HomePage /> },
      { path: '/assistant', element: <AssistantPage /> },
      { path: '/officer', element: <OfficerPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]);

export default function App() {
  return <RouterProvider router={router} />;
}

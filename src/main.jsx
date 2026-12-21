import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import '@fontsource/source-serif-4/latin-600.css';
import '@fontsource/atkinson-hyperlegible-next/latin-400.css';
import '@fontsource/atkinson-hyperlegible-next/latin-700.css';
import '@fontsource/atkinson-hyperlegible-mono/latin-500.css';
import '@fontsource/noto-nastaliq-urdu/arabic-400.css';
import './styles/tokens.css';
import './styles/themes.css';
import './styles/global.css';
import './styles/typography.css';
import App from './app/App.jsx';

createRoot(document.getElementById('root')).render(<StrictMode><App /></StrictMode>);

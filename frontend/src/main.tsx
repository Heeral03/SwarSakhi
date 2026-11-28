import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './App';
import { DraftProvider } from './lib/draft';
import './styles/index.css';

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <DraftProvider>
        <App />
      </DraftProvider>
    </BrowserRouter>
  </StrictMode>,
);

import { useEffect, useState } from 'react';
import { Route, Routes } from 'react-router-dom';
import LanguageBar from './components/LanguageBar';
import { getLang, setLang, type Lang } from './lib/i18n';
import Home from './pages/Home';
import Recap from './pages/Recap';
import Review from './pages/Review';
import Output from './pages/Output';
import Week from './pages/Week';
import Saved from './pages/Saved';

export default function App() {
  const [lang, setShownLang] = useState<Lang>(getLang);

  useEffect(() => {
    document.documentElement.lang = lang; // also sets the Hindi font size (index.css)
  }, [lang]);

  function toggle() {
    const next: Lang = lang === 'hi' ? 'en' : 'hi';
    setLang(next);
    setShownLang(next);
  }

  return (
    <div className="relative mx-auto min-h-screen max-w-content px-4 pt-2">
      <LanguageBar onToggle={toggle} />
      {/* The key redraws the screen in the new language. The draft lives above and is kept. */}
      <div key={lang} className="pb-6">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/visit/:householdId" element={<Recap />} />
          <Route path="/visit/:householdId/review" element={<Review />} />
          <Route path="/visit/:visitId/output" element={<Output />} />
          <Route path="/saved/:visitId" element={<Saved />} />
          <Route path="/week" element={<Week />} />
        </Routes>
      </div>
    </div>
  );
}

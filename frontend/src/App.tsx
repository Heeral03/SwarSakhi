import { useEffect, useState } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import Button from './components/Button';
import TabBar, { tabFor } from './components/TabBar';
import TopBar from './components/TopBar';
import { useAuth } from './lib/auth';
import { getLang, setLang, t, type Lang } from './lib/i18n';
import Baby from './pages/Baby';
import Home from './pages/Home';
import Login from './pages/Login';
import Mother from './pages/Mother';
import MotherNew from './pages/MotherNew';
import Recap from './pages/Recap';
import Records from './pages/Records';
import Register from './pages/Register';
import Report from './pages/Report';
import Review from './pages/Review';
import Output from './pages/Output';
import Week from './pages/Week';
import Saved from './pages/Saved';
import VisitRecord from './pages/VisitRecord';

/** Where a logged-out visitor was heading. */
interface Wanted {
  from: string;
  /** Set when a session ended by itself: only the same ASHA goes back there. */
  ashaId: number | null;
}

function AfterLogin({ ashaId }: { ashaId: number }) {
  const wanted = useLocation().state as Wanted | null;
  const back = wanted && (wanted.ashaId === null || wanted.ashaId === ashaId);
  return <Navigate to={back ? wanted.from : '/'} replace />;
}

function Screens() {
  const { state, retry } = useAuth();
  const { pathname } = useLocation();

  if (state.status === 'loading') return <p className="text-muted">{t('loading')}</p>;
  if (state.status === 'unreachable') {
    return (
      <div className="space-y-3">
        <p role="alert">{t('auth.loadFailed')}</p>
        <Button onClick={retry}>{t('retry')}</Button>
      </div>
    );
  }
  if (state.status === 'out') {
    // After logging out, the next person starts at home, not on her last page.
    const wanted: Wanted | null = state.reason === 'logout' ? null : { from: pathname, ashaId: state.lastAshaId };
    return (
      <Routes>
        <Route path="/login" element={<Login />} />
        <Route path="*" element={<Navigate to="/login" replace state={wanted} />} />
      </Routes>
    );
  }
  return (
    <Routes>
      <Route path="/login" element={<AfterLogin ashaId={state.asha.asha_id} />} />
      <Route path="/" element={<Home />} />
      <Route path="/visit/:householdId" element={<Recap />} />
      <Route path="/visit/:householdId/review" element={<Review />} />
      <Route path="/visit/:visitId/output" element={<Output />} />
      <Route path="/saved/:visitId" element={<Saved />} />
      <Route path="/week" element={<Week />} />
      <Route path="/register" element={<Register />} />
      <Route path="/baby/:householdId" element={<Baby />} />
      <Route path="/records" element={<Records />} />
      <Route path="/record/visit/:visitId" element={<VisitRecord />} />
      <Route path="/mother/new" element={<MotherNew />} />
      <Route path="/mother/:motherId" element={<Mother />} />
      <Route path="/report" element={<Report />} />
    </Routes>
  );
}

export default function App() {
  const [lang, setShownLang] = useState<Lang>(getLang);
  const { state } = useAuth();
  const { pathname } = useLocation();
  const tab = state.status === 'in' ? tabFor(pathname) : null;

  useEffect(() => {
    document.documentElement.lang = lang; // also sets the Hindi font size (index.css)
  }, [lang]);

  function toggle() {
    const next: Lang = lang === 'hi' ? 'en' : 'hi';
    setLang(next);
    setShownLang(next);
  }

  return (
    // --tabbar is how far a page's own bottom bar must sit above the tabs.
    <div className={`mx-auto min-h-screen max-w-content px-4 ${tab ? '[--tabbar:73px]' : ''}`}>
      <TopBar onToggle={toggle} />
      {/* The key redraws the screen in the new language. The draft lives above and is kept. */}
      <div key={lang} className={tab ? 'pb-[calc(var(--tabbar)+24px)]' : 'pb-6'}>
        <Screens />
      </div>
      {tab && <TabBar active={tab} />}
    </div>
  );
}

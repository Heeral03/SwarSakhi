import { useEffect, useState } from 'react';
import { Navigate, Route, Routes, useLocation, useParams } from 'react-router-dom';
import Button from './components/Button';
import TopBar from './components/TopBar';
import { useAuth } from './lib/auth';
import { getLang, setLang, t, type Lang } from './lib/i18n';
import AddNew from './pages/AddNew';
import Baby from './pages/Baby';
import Home from './pages/Home';
import Login from './pages/Login';
import Mother from './pages/Mother';
import MotherNew from './pages/MotherNew';
import Questions from './pages/Questions';
import Recap from './pages/Recap';
import Records from './pages/Records';
import Register from './pages/Register';
import Report from './pages/Report';
import Review from './pages/Review';
import Today from './pages/Today';
import VisitRecord from './pages/VisitRecord';
import VisitResult from './pages/VisitResult';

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

/** The old confirmation page. A kept link or the back button lands on the result page. */
function OldSaved() {
  return <Navigate to={`/visit/${useParams().visitId}/records`} replace />;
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
      <Route path="/saved/:visitId" element={<OldSaved />} />
      <Route path="/visit/:visitId/records" element={<VisitResult />} />
      <Route path="/visit/:visitId/questions" element={<Questions />} />
      <Route path="/today" element={<Today />} />
      <Route path="/add" element={<AddNew />} />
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

  useEffect(() => {
    document.documentElement.lang = lang; // also sets the Hindi font size (index.css)
  }, [lang]);

  function toggle() {
    const next: Lang = lang === 'hi' ? 'en' : 'hi';
    setLang(next);
    setShownLang(next);
  }

  return (
    <div className="mx-auto min-h-screen max-w-content px-4 lg:max-w-[1120px] lg:px-8">
      <TopBar onToggle={toggle} />
      {/* The key redraws the screen in the new language. The draft lives above and is kept. */}
      <div key={lang} className="pb-6 lg:pt-2">
        <Screens />
      </div>
    </div>
  );
}

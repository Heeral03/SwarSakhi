import { Route, Routes } from 'react-router-dom';
import Home from './pages/Home';
import Recap from './pages/Recap';
import Review from './pages/Review';
import Output from './pages/Output';
import Week from './pages/Week';

export default function App() {
  return (
    <div className="mx-auto min-h-screen max-w-content px-4 py-6">
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/visit/:householdId" element={<Recap />} />
        <Route path="/visit/:householdId/review" element={<Review />} />
        <Route path="/visit/:visitId/output" element={<Output />} />
        <Route path="/week" element={<Week />} />
      </Routes>
    </div>
  );
}

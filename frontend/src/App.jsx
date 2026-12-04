import { AssessmentProvider, useAssessment } from './contexts/AssessmentContext';
import InteractiveMedicalBg from './InteractiveMedicalBg';
import Navbar from './components/Navbar';
import FloatingAssistant from './components/FloatingAssistant';
import Assessment from './pages/Assessment';
import Dashboard from './pages/Dashboard';
import Prediction from './pages/Prediction';
import Evidence from './pages/Evidence';
import Recommendations from './pages/Recommendations';
import Alerts from './pages/Alerts';
import History from './pages/History';
import ClinicianMode from './pages/ClinicianMode';

function AppContent() {
  const { activeTab } = useAssessment();

  const renderPage = () => {
    switch (activeTab) {
      case 'assessment': return <Assessment />;
      case 'dashboard': return <Dashboard />;
      case 'prediction': return <Prediction />;
      case 'evidence': return <Evidence />;
      case 'recommendations': return <Recommendations />;
      case 'alerts': return <Alerts />;
      case 'history': return <History />;
      case 'clinician': return <ClinicianMode />;
      default: return <Assessment />;
    }
  };

  return (
    <div className="app" style={{ position: 'relative', minHeight: '100vh', zIndex: 1 }}>
      <InteractiveMedicalBg />
      <Navbar />
      <main className="main-content" style={{ position: 'relative', zIndex: 2 }}>
        {renderPage()}
      </main>
      <FloatingAssistant />
    </div>
  );
}

export default function App() {
  return (
    <AssessmentProvider>
      <AppContent />
    </AssessmentProvider>
  );
}
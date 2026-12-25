import { Route, Routes } from "react-router-dom";
import { Header } from "./layout/Header";
import { LeftRail } from "./layout/LeftRail";
import { ArchitecturePage } from "./views/Architecture";
import { DashboardPage } from "./views/Dashboard";
import { LiveQueuePage } from "./views/LiveQueue";
import { CampaignsPage } from "./views/Campaigns";
import { CampaignDetailPage } from "./views/CampaignView";
import { EvidenceIndexPage, EvidencePage } from "./views/EvidenceViewer";
import { EmailAnalyzerPage } from "./views/EmailAnalyzer";
import { LedgerPage } from "./views/Ledger";
import { MetricsPage } from "./views/Metrics";
import { HealthPage } from "./views/Health";
import { OpsLogPage } from "./views/OpsLog";
import { SiteMonitorPage } from "./views/SiteMonitor";
import { ComplaintsPage } from "./views/Complaints";
import { TechnicalPage } from "./views/Technical";
import { ScalabilityPage } from "./views/Scalability";
import { TourOverlay } from "./tour/TourOverlay";
import { TourStartPage } from "./tour/TourStart";
import { DomainDrawer } from "./views/DomainDetail";
import { SavedViewBanner } from "./components/SavedViewBanner";
import { PageHeader } from "./components/Page";
import { Link } from "react-router-dom";

function NotFound() {
  return (
    <div>
      <PageHeader title="Page not found" />
      <p className="prose ink-2">This address does not match a console page. <Link className="link" to="/">Go to the dashboard</Link>.</p>
    </div>
  );
}

export default function App() {
  return (
    <>
      <LeftRail />
      <Header />
      <main className="main">
        <div className="content">
          <SavedViewBanner />
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/architecture" element={<ArchitecturePage />} />
            <Route path="/technical" element={<TechnicalPage />} />
            <Route path="/scalability" element={<ScalabilityPage />} />
            <Route path="/tour" element={<TourStartPage />} />
            <Route path="/queue" element={<LiveQueuePage />} />
            <Route path="/campaigns" element={<CampaignsPage />} />
            <Route path="/campaigns/:id" element={<CampaignDetailPage />} />
            <Route path="/evidence" element={<EvidenceIndexPage />} />
            <Route path="/evidence/:id" element={<EvidencePage />} />
            <Route path="/email" element={<EmailAnalyzerPage />} />
            <Route path="/ledger" element={<LedgerPage />} />
            <Route path="/metrics" element={<MetricsPage />} />
            <Route path="/health" element={<HealthPage />} />
            <Route path="/monitor" element={<SiteMonitorPage />} />
            <Route path="/complaints" element={<ComplaintsPage />} />
            <Route path="/ops" element={<OpsLogPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </div>
      </main>
      <DomainDrawer />
      <TourOverlay />
    </>
  );
}

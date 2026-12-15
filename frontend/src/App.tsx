import { NavLink, Route, Routes } from "react-router-dom";
import { BookOpenText, ClipboardList, Leaf, MessagesSquare, ScanLine, Stethoscope } from "lucide-react";
import { LANGS, useLang, type TextKey } from "./i18n";
import DiagnosePage from "./pages/Diagnose";
import AskPage from "./pages/Ask";
import HistoryPage from "./pages/History";
import ExpertPage from "./pages/Expert";
import ReportPage from "./pages/Report";

const NAV: { to: string; key: TextKey; icon: typeof Leaf }[] = [
  { to: "/", key: "navDiagnose", icon: ScanLine },
  { to: "/ask", key: "navAsk", icon: MessagesSquare },
  { to: "/history", key: "navHistory", icon: ClipboardList },
  { to: "/expert", key: "navExpert", icon: Stethoscope },
  { to: "/report", key: "navReport", icon: BookOpenText },
];

function LanguageSwitch() {
  const { lang, setLang } = useLang();
  return (
    <div role="group" aria-label="Language" className="flex rounded-lg border border-line bg-card p-0.5 text-sm">
      {LANGS.map((l) => (
        <button key={l.id} onClick={() => setLang(l.id)} aria-pressed={lang === l.id}
          className={`min-h-9 rounded-md px-2.5 transition-colors ${lang === l.id ? "bg-leaf text-white" : "text-muted hover:text-ink"}`}>
          {l.label}
        </button>
      ))}
    </div>
  );
}

export default function App() {
  const { t } = useLang();
  return (
    <div className="min-h-dvh md:grid md:grid-cols-[232px_1fr]">
      <aside className="hidden border-r border-line bg-card md:flex md:min-h-dvh md:flex-col md:gap-1 md:p-4">
        <Brand />
        <nav className="mt-6 flex flex-col gap-1">
          {NAV.map(({ to, key, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === "/"}
              className={({ isActive }) => `flex items-center gap-3 rounded-lg px-3 py-2.5 text-[15px] ${isActive ? "bg-leaf-tint font-semibold text-leaf-dark" : "text-muted hover:bg-paper hover:text-ink"}`}>
              <Icon size={19} strokeWidth={1.9} /> {t(key)}
            </NavLink>
          ))}
        </nav>
        <p className="mt-auto text-xs leading-relaxed text-muted">{t("disclaimer")}</p>
      </aside>

      <div className="flex min-w-0 flex-col pb-24 md:pb-0">
        <header className="sticky top-0 z-20 flex items-center justify-between gap-3 border-b border-line bg-paper/95 px-4 py-2.5 backdrop-blur md:static md:border-0 md:bg-transparent md:px-8 md:pt-6">
          <div className="md:hidden"><Brand /></div>
          <div className="ml-auto"><LanguageSwitch /></div>
        </header>
        <main className="mx-auto w-full max-w-5xl px-4 pt-4 md:px-8">
          <Routes>
            <Route path="/" element={<DiagnosePage />} />
            <Route path="/ask" element={<AskPage />} />
            <Route path="/history" element={<HistoryPage />} />
            <Route path="/expert" element={<ExpertPage />} />
            <Route path="/report" element={<ReportPage />} />
          </Routes>
        </main>
      </div>

      <nav className="fixed inset-x-0 bottom-0 z-30 grid grid-cols-5 border-t border-line bg-card pb-[env(safe-area-inset-bottom)] md:hidden">
        {NAV.map(({ to, key, icon: Icon }) => (
          <NavLink key={to} to={to} end={to === "/"}
            className={({ isActive }) => `flex min-h-16 flex-col items-center justify-center gap-1 px-1 text-[11px] leading-tight ${isActive ? "text-leaf font-semibold" : "text-muted"}`}>
            <Icon size={21} strokeWidth={1.9} /> <span className="text-center">{t(key)}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

function Brand() {
  const { t } = useLang();
  return (
    <div className="flex items-center gap-2.5">
      <img src="/icon.svg" alt="" className="size-9 rounded-lg" />
      <div className="leading-tight">
        <div className="font-serif text-lg font-semibold tracking-tight text-leaf-dark">AgriSaarthi</div>
        <div className="text-xs text-muted">{t("tagline")}</div>
      </div>
    </div>
  );
}

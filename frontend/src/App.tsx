import { useState } from "react";
import { BookOpen, CalendarDays, CheckCircle2, GraduationCap, MessageCircle, ShieldCheck, Sparkles } from "lucide-react";

// Same-origin API in production; localhost API during local development.
const API = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? "http://localhost:8000" : "");

type Reply = { answer: string; verified: boolean; sources: { title: string; page?: number; regulation_version: string }[] };

export default function App() {
  const [version, setVersion] = useState("unknown");
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<Reply | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function ask() {
    if (!question.trim()) return;
    if (version === "unknown") { setError("Please select your regulation version first."); return; }
    setLoading(true); setError(""); setReply(null);
    try {
      const response = await fetch(`${API}/api/assistant/ask`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, regulation_version: version })
      });
      if (!response.ok) throw new Error("The assistant service is not available yet. Please try again.");
      setReply(await response.json());
    } catch (e) { setError(e instanceof Error ? e.message : "Something went wrong."); }
    finally { setLoading(false); }
  }

  return <main className="shell">
    <header className="topbar"><a className="brand" href="#"><span className="brand-icon"><GraduationCap size={22}/></span> Smart Campus</a><span className="faculty">FCI · Tanta University</span></header>
    <section className="hero">
      <div className="eyebrow"><Sparkles size={15}/> YOUR STUDENT JOURNEY, SIMPLIFIED</div>
      <h1>One campus.<br/><span>Clearer next steps.</span></h1>
      <p className="intro">Understand your academic regulations, find the right procedures, and keep your semester organized — with answers grounded in university sources.</p>
      <div className="version-card">
        <label htmlFor="version">Your study regulation</label>
        <select id="version" value={version} onChange={e => {setVersion(e.target.value); setError("");}}>
          <option value="unknown">Choose your regulation…</option>
          <option value="2019">2019 regulation</option>
          <option value="2023">2023 regulation</option>
        </select>
        <small>We keep the 2019 and 2023 regulations separate to avoid mixing requirements.</small>
      </div>
    </section>
    <section className="assistant card">
      <div className="section-heading"><span className="round-icon"><MessageCircle size={20}/></span><div><h2>Ask the campus assistant</h2><p>Academic rules, procedures, and student guidance</p></div></div>
      <textarea value={question} onChange={e => setQuestion(e.target.value)} placeholder="For example: What should I know before registering my courses?" rows={4}/>
      <div className="ask-row"><span className="hint"><ShieldCheck size={15}/> Source-backed answers only</span><button onClick={ask} disabled={loading}>{loading ? "Checking…" : "Ask assistant"}</button></div>
      {error && <p className="error">{error}</p>}
      {reply && <div className="reply"><div className="reply-status"><CheckCircle2 size={17}/>{reply.verified ? "Sources attached" : "Not verified"}</div><p>{reply.answer}</p>{reply.sources?.map((s,i)=><div className="source" key={i}><BookOpen size={15}/>{s.title}{s.page ? ` · p. ${s.page}` : ""} · {s.regulation_version}</div>)}</div>}
    </section>
    <section className="features">
      <article className="feature card"><span className="round-icon"><BookOpen/></span><h3>Understand regulations</h3><p>Find relevant rules with clear version labels and source references.</p></article>
      <article className="feature card"><span className="round-icon"><CalendarDays/></span><h3>Plan your semester</h3><p>Turn guidance into manageable steps and track your progress.</p></article>
      <article className="feature card"><span className="round-icon"><ShieldCheck/></span><h3>Know what is verified</h3><p>Unconfirmed or conflicting information is clearly marked.</p></article>
    </section>
    <footer>Smart Campus · Student support prototype · Not an official university decision system</footer>
  </main>;
}

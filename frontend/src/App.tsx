import { useEffect, useState } from "react";
import { onAuthStateChanged, signInWithPopup, signOut, type User } from "firebase/auth";
import { auth, googleProvider } from "./firebase";
import { ArrowLeft, ArrowUpLeft, BookOpen, CalendarDays, Check, CheckCircle2, ChevronDown, CircleHelp, Clock3, FileText, GraduationCap, Layers3, MessageCircle, ShieldCheck, Sparkles, Zap } from "lucide-react";

const API = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? "http://localhost:8000" : "");
type Source = { title: string; page?: number; regulation_version: string };
type Reply = { answer: string; verified: boolean; sources: Source[] };
type Turn = { role: "user" | "assistant"; content: string };
const suggestions = ["إيه شروط تسجيل المواد؟", "إزاي أنظم جدولي الدراسي؟", "إيه إجراءات الاعتذار عن امتحان؟"];

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [loginError, setLoginError] = useState("");
  useEffect(() => onAuthStateChanged(auth, current => { setUser(current); setReady(true); }), []);
  async function login() { try { setLoginError(""); await signInWithPopup(auth, googleProvider); } catch (e) { setLoginError(e instanceof Error ? e.message : "تعذر تسجيل الدخول."); } }
  if (!ready) return <div className="auth-screen" dir="rtl"><div className="auth-card auth-loading"><div className="auth-logo">SC</div><span className="auth-loading-ring"/><p>بنجهز حسابك...</p></div></div>;
  if (!user) return <main className="auth-screen" dir="rtl">
    <div className="auth-orb auth-orb-one"/><div className="auth-orb auth-orb-two"/>
    <div className="auth-shell">
      <section className="auth-showcase">
        <a className="auth-brand" href="#"><span className="auth-brand-mark">SC</span><span><b>Smart Campus</b><small>كلية الحاسبات والمعلومات · جامعة طنطا</small></span></a>
        <div className="auth-showcase-copy">
          <span className="auth-kicker"><Sparkles size={14}/> بوابتك لحياة جامعية أسهل</span>
          <h1>جامعتك أقرب،<br/><em>ومعلومتك أوضح.</em></h1>
          <p>مساعدك الأكاديمي الذكي، موجود عشان يسهّل عليك فهم اللوائح والإجراءات، ويساعدك في رحلتك الدراسية.</p>
          <div className="auth-feature-list">
            <div><span><ShieldCheck size={17}/></span><p><b>محادثاتك محفوظة بأمان</b><small>ارجع لأسئلتك وإجاباتك في أي وقت.</small></p></div>
            <div><span><BookOpen size={17}/></span><p><b>معلومات أكاديمية أوضح</b><small>اسأل عن اللوائح والدراسة والتقنية.</small></p></div>
            <div><span><Zap size={17}/></span><p><b>ابدأ في ثوانٍ</b><small>دخول سريع باستخدام حساب Google.</small></p></div>
          </div>
        </div>
        <div className="auth-showcase-foot"><span className="auth-foot-dot"/> مساعدك الجامعي في مكان واحد <span>SMART STUDENT JOURNEY</span></div>
      </section>
      <section className="auth-form-side">
        <div className="auth-form-card">
          <div className="auth-form-symbol"><GraduationCap size={27}/></div>
          <span className="auth-form-eyebrow">أهلًا بيك من جديد</span>
          <h2>ابدأ رحلتك</h2>
          <p className="auth-form-description">سجّل دخولك عشان تقدر تستخدم المساعد وتحفظ محادثاتك على حسابك.</p>
          <button className="google-login" onClick={login}><span className="google-g">G</span><span>المتابعة باستخدام Google</span><ArrowLeft size={17}/></button>
          {loginError && <div className="auth-error"><CircleHelp size={15}/>{loginError}</div>}
          <div className="auth-secure-note"><ShieldCheck size={15}/><span>تسجيل دخول آمن · محادثات خاصة بحسابك</span></div>
          <div className="auth-form-divider"><span>SMART CAMPUS</span></div>
          <small className="auth-form-caption">كلية الحاسبات والمعلومات · جامعة طنطا</small>
        </div>
        <div className="auth-help">بالمتابعة، هتقدر ترجع لمحادثاتك من أي وقت ومن نفس الحساب.</div>
      </section>
    </div>
  </main>;
  return <CampusApp user={user} />;
}

function CampusApp({ user }: { user: User }) {
  const [version, setVersion] = useState("2023");
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<Reply | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [history, setHistory] = useState<Turn[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [showHistory, setShowHistory] = useState(false);
  const [feedback, setFeedback] = useState("");
  useEffect(() => {
    let active = true;
    (async () => {
      const token = await user.getIdToken();
      const response = await fetch(API + "/api/conversations", { headers: { Authorization: "Bearer " + token } });
      if (!response.ok) throw new Error("تعذر تحميل سجل المحادثات.");
      const data = await response.json();
      if (!active) return;
      if (data.conversations?.length) {
        const latest = data.conversations[0];
        const detail = await fetch(API + "/api/conversations/" + latest.id, { headers: { Authorization: "Bearer " + token } });
        const saved = await detail.json();
        if (active) { setConversationId(latest.id); setVersion(saved.regulation_version || "2023"); setHistory((saved.messages || []).map((m: Turn) => ({ role: m.role, content: m.content }))); }
      } else {
        const created = await fetch(API + "/api/conversations", { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + token }, body: JSON.stringify({ title: "محادثة جديدة", regulation_version: "2023" }) });
        const item = await created.json(); if (active) setConversationId(item.id);
      }
    })().catch(e => { if (active) setError(e instanceof Error ? e.message : "تعذر تحميل المحادثات."); });
    return () => { active = false; };
  }, [user]);

  async function ask(value = question) {
    if (!value.trim()) return;
    setLoading(true); setError(""); setReply(null); setFeedback("");
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 45000);
    try {
      const response = await fetch(`${API}/api/assistant/ask`, { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + await user.getIdToken() }, body: JSON.stringify({ conversation_id: conversationId, question: value, regulation_version: version, conversation_history: history.slice(-10) }), signal: controller.signal });
      if (!response.ok) throw new Error("حصلت مشكلة في الاتصال بالمساعد. جرّب تاني بعد شوية.");
      const data: Reply = await response.json();
      setReply(data);
      setQuestion("");
      setHistory(previous => {
        const updated: Turn[] = [...previous, { role: "user", content: value }, { role: "assistant", content: data.answer }];
        return updated.slice(-20);
      });
    } catch (e) {
      if (e instanceof DOMException && e.name === "AbortError") {
        setError("استغرق المساعد وقتًا أطول من المعتاد ولم يصل رد خلال 45 ثانية. جرّب مرة أخرى، وإذا تكررت المشكلة راجع سجلات Vercel.");
      } else {
        setError(e instanceof Error ? e.message : "حصل خطأ غير متوقع.");
      }
    } finally {
      window.clearTimeout(timeoutId);
      setLoading(false);
    }
  }

  async function newConversation() {
    try {
      const token = await user.getIdToken();
      const response = await fetch(API + "/api/conversations", { method: "POST", headers: { "Content-Type": "application/json", Authorization: "Bearer " + token }, body: JSON.stringify({ title: "محادثة جديدة", regulation_version: version }) });
      if (!response.ok) throw new Error("تعذر إنشاء محادثة جديدة.");
      const item = await response.json(); setConversationId(item.id); setHistory([]); setReply(null); setQuestion(""); setError(""); setFeedback(""); setShowHistory(false);
    } catch (e) { setError(e instanceof Error ? e.message : "تعذر إنشاء محادثة جديدة."); }
  }

  async function rateAnswer(rating: "helpful" | "not_helpful") {
    try { await fetch(`${API}/api/assistant/feedback`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ rating }) }); setFeedback(rating === "helpful" ? "شكرًا، سعيد إن الإجابة فادتك." : "شكرًا لتنبيهنا، هنراجع جودة الإجابة."); } catch { setFeedback("تعذر إرسال التقييم حاليًا."); }
  }

  return <div className="app-shell" dir="rtl">
    <div className="ambient ambient-one"/><div className="ambient ambient-two"/>
    <header className="navbar">
      <a className="brand" href="#"><span className="brand-mark college-seal"><img src="https://view.tanta.edu.eg/univ/19a4b299-9810-42fe-9aea-78afeed897aad9272ba.png" alt="شعار كلية الحاسبات والمعلومات جامعة طنطا"/></span><span className="brand-copy"><strong>Smart Campus</strong><small>كلية الحاسبات والمعلومات · جامعة طنطا</small></span></a>
      <div className="nav-meta"><span className="live-dot"/><span>مساعدك الأكاديمي الذكي</span><i/><span className="faculty-name">كلية الحاسبات والمعلومات · جامعة طنطا</span></div>
      <div className="account-actions"><span className="account-email">{user.displayName || user.email}</span><button className="signout-button" onClick={() => signOut(auth)}>خروج</button><a className="nav-link" href="https://ci.tanta.edu.eg/" target="_blank" rel="noreferrer">موقع الكلية <ArrowUpLeft size={15}/></a></div>
    </header>

    <main className="main-content">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow"><span className="eyebrow-icon"><Sparkles size={14}/></span> مستقبلك الجامعي، أوضح وأسهل</div>
          <h1>كل اللي يخص<br/><span className="gradient-text">رحلتك الجامعية</span><br/>في مكان واحد.</h1>
          <p className="hero-description">اسأل عن البرمجة والذكاء الاصطناعي والمواد الدراسية، أو عن لوائح وإجراءات الكلية. المساعد بيوضح لك إذا كانت المعلومة مستندة لمصدر رسمي أو شرحًا عامًا.</p>
          <div className="hero-points"><span><Check size={15}/> إجابات مرتبطة بمصادر</span><span><Check size={15}/> اختيار لائحتك بدقة</span><span><Check size={15}/> تجربة بسيطة وسريعة</span></div>
        </div>
        <div className="hero-visual" aria-hidden="true"><div className="orbit orbit-a"/><div className="orbit orbit-b"/><div className="visual-glow"/><div className="visual-core"><GraduationCap size={66}/><span className="core-spark spark-a">✦</span><span className="core-spark spark-b">✧</span></div><div className="float-card float-card-top"><span className="float-icon purple"><Zap size={17}/></span><span><b>خطوتك الجاية</b><small>أصبحت أوضح</small></span><CheckCircle2 className="float-check" size={18}/></div><div className="float-card float-card-bottom"><span className="float-icon mint"><ShieldCheck size={17}/></span><span><b>معلومة موثوقة</b><small>حسب لائحتك الدراسية</small></span></div><div className="visual-caption">SMART STUDENT JOURNEY <span>✦</span></div></div>
      </section>

      <section className="workspace">
        <div className="section-intro"><div><span className="section-kicker">ابدأ من هنا</span><h2>اسأل Smart Campus عن أي حاجة</h2><p>اسأل عن البرمجة والتقنية والدراسة، واختار اللائحة الصحيحة عند السؤال عن قواعد الكلية.</p></div><div className="step-indicator"><span>01</span><i/><span>02</span></div></div>
        <div className="assistant-layout">
          <aside className="side-panel">
            <div className="side-panel-heading"><span className="panel-icon"><Layers3 size={18}/></span><div><b>بياناتك الدراسية</b><small>خطوة مهمة قبل السؤال</small></div></div>
            <label className="field-label" htmlFor="regulation">اللائحة المرجعية للأسئلة الخاصة بالكلية</label>
            <div className="select-wrap"><select id="regulation" value={version} onChange={e=>{setVersion(e.target.value);setError("");setReply(null);}}><option value="2019">لائحة 2019</option><option value="2023">لائحة 2023</option></select><ChevronDown size={17}/></div>
            <div className="privacy-note"><ShieldCheck size={17}/><span><b>كل لائحة لوحدها</b><small>بنحافظ على الفصل بين لوائح 2019 و2023 لتجنب خلط القواعد.</small></span></div>
            <div className="side-bottom"><CircleHelp size={16}/><span>السؤال عام؟ <a href="https://ci.tanta.edu.eg/" target="_blank" rel="noreferrer">راجع موقع الكلية</a></span></div>
          </aside>
          <div className="chat-panel">
            <div className="chat-topline"><div className="assistant-avatar"><Sparkles size={19}/></div><div className="chat-title"><b>المساعد الأكاديمي</b><span><i/> جاهز لمساعدتك</span></div><button className="suggestion-chip" onClick={()=>setShowHistory(value=>!value)}>سجل المحادثة ({history.length/2})</button><button className="suggestion-chip" onClick={newConversation}>محادثة جديدة</button><span className="powered-label">AI ASSISTANT</span></div>
            <div className="chat-body">
              <div className="welcome-message"><div className="message-avatar"><GraduationCap size={18}/></div><div className="message-bubble"><b>أهلًا بيك في Smart Campus 👋</b><p>أنا هنا عشان أساعدك تفهم اللوائح والإجراءات الجامعية. اكتب سؤالك أو اختار واحد من الأسئلة المقترحة.</p><small>اسأل عن أي موضوع دراسي أو تقني. وللأسئلة الإدارية، اختار لائحتك الصحيحة عشان الإجابة تكون دقيقة.</small></div></div>
              <div className="suggestions-label"><span/> أسئلة ممكن تهمك</div>
              <div className="suggestions">{suggestions.map((s,i)=><button className="suggestion-chip" key={s} onClick={()=>{setQuestion(s);setError("");}}>{i===0?<BookOpen size={15}/>:i===1?<CalendarDays size={15}/>:<FileText size={15}/>} {s}<ArrowLeft size={14}/></button>)}</div>
              <div className="composer"><textarea value={question} onChange={e=>setQuestion(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();ask();}}} placeholder="اسأل عن أي موضوع: برمجة، ذكاء اصطناعي، رياضيات، أو إجراءات الكلية..." rows={2} aria-label="اكتب سؤالك"/><div className="composer-footer"><span><MessageCircle size={14}/> Enter للإرسال · Shift + Enter لسطر جديد</span><button className="send-button" onClick={()=>ask()} disabled={loading||!question.trim()}>{loading?<span className="loader"/>:<>اسأل المساعد <ArrowLeft size={17}/></>}</button></div></div>
              {error&&<div className="error-message"><CircleHelp size={17}/>{error}</div>}
              {loading&&<div className="loading-message"><span className="loader dark-loader"/><span>بنراجع سؤالك...</span></div>}
              {reply&&<div className="reply-card"><div className={reply.verified?"reply-status verified":"reply-status unverified"}>{reply.verified?<CheckCircle2 size={17}/>:<Clock3 size={17}/>} {reply.verified?"إجابة موثقة":"إجابة عامة أو غير مثبتة باللائحة"}</div><p>{reply.answer}</p><div className="feedback-actions"><button className="suggestion-chip" onClick={()=>rateAnswer("helpful")}>مفيدة</button><button className="suggestion-chip" onClick={()=>rateAnswer("not_helpful")}>غير مفيدة</button></div>{feedback&&<small className="feedback-note">{feedback}</small>}{reply.sources?.length>0&&<div className="sources-list">{reply.sources.map((s,i)=><div className="source-item" key={i}><BookOpen size={15}/><span>{s.title}{s.page?` · صفحة ${s.page}`:""} · {s.regulation_version === "official" ? "موقع الكلية الرسمي" : `لائحة ${s.regulation_version}`}</span></div>)}</div>}</div>}
            </div>
            <div className="chat-disclaimer"><ShieldCheck size={14}/> إجابات اللوائح تُرفق بمصادرها، أما الشروحات العامة فلا تُعد قرارات رسمية من الكلية.</div>
          </div>
        </div>
        {showHistory&&<section className="history-panel"><div className="history-panel-heading"><div><span className="section-kicker">محادثاتك السابقة</span><h3>سجل المحادثة</h3></div><button className="suggestion-chip" onClick={()=>setShowHistory(false)}>إغلاق السجل</button></div>{history.length===0?<p className="history-empty">لسه مفيش محادثات محفوظة.</p>:<div className="conversation-history">{history.map((turn,i)=><div className={turn.role==="user"?"history-user":"history-assistant"} key={i}><b>{turn.role==="user"?"سؤالك":"الإجابة"}</b><p>{turn.content}</p></div>)}</div>}</section>}
      </section>

      <section className="benefits"><div className="benefit-heading"><span className="section-kicker">مصمم عشانك</span><h2>تجربة جامعية أذكى، من أول سؤال.</h2></div><div className="benefit-grid">
        <article className="benefit-card"><span className="benefit-icon icon-lilac"><BookOpen size={21}/></span><span className="benefit-number">01</span><h3>افهم لائحتك</h3><p>وصل للمعلومات الأكاديمية مع توضيح اللائحة المرتبطة بسؤالك.</p></article>
        <article className="benefit-card"><span className="benefit-icon icon-blue"><CalendarDays size={21}/></span><span className="benefit-number">02</span><h3>نظّم خطواتك</h3><p>افهم الإجراءات والمواعيد والخطوات اللي محتاج تعرفها.</p></article>
        <article className="benefit-card"><span className="benefit-icon icon-green"><ShieldCheck size={21}/></span><span className="benefit-number">03</span><h3>اعرف المعلومة مؤكدة؟</h3><p>بنوضح لك إذا كانت الإجابة موثقة أو محتاجة مراجعة.</p></article>
      </div></section>
    </main>
    <footer className="footer"><a className="footer-brand" href="#"><GraduationCap size={19}/> Smart Campus</a><span>صُنع لطلاب كلية الحاسبات والمعلومات · جامعة طنطا</span><span className="footer-status"><i/> نسخة تجريبية</span></footer>
  </div>;
}
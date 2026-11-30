import { useState } from "react";
import { ArrowLeft, ArrowUpLeft, BookOpen, CalendarDays, Check, CheckCircle2, ChevronDown, CircleHelp, Clock3, FileText, GraduationCap, Layers3, MessageCircle, ShieldCheck, Sparkles, Zap } from "lucide-react";

const API = import.meta.env.VITE_API_URL ?? (import.meta.env.DEV ? "http://localhost:8000" : "");
type Source = { title: string; page?: number; regulation_version: string };
type Reply = { answer: string; verified: boolean; sources: Source[] };
const suggestions = ["إيه شروط تسجيل المواد؟", "إزاي أنظم جدولي الدراسي؟", "إيه إجراءات الاعتذار عن امتحان؟"];

export default function App() {
  const [version, setVersion] = useState("2023");
  const [question, setQuestion] = useState("");
  const [reply, setReply] = useState<Reply | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function ask(value = question) {
    if (!value.trim()) return;
    setQuestion(value); setLoading(true); setError(""); setReply(null);
    const controller = new AbortController();
    const timeoutId = window.setTimeout(() => controller.abort(), 45000);
    try {
      const response = await fetch(`${API}/api/assistant/ask`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question: value, regulation_version: version }), signal: controller.signal });
      if (!response.ok) throw new Error("حصلت مشكلة في الاتصال بالمساعد. جرّب تاني بعد شوية.");
      setReply(await response.json());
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

  return <div className="app-shell" dir="rtl">
    <div className="ambient ambient-one"/><div className="ambient ambient-two"/>
    <header className="navbar">
      <a className="brand" href="#"><span className="brand-mark college-seal" aria-label="شعار مستوحى من كلية الحاسبات والمعلومات"><svg viewBox="0 0 64 64" role="img" aria-hidden="true"><circle cx="32" cy="32" r="29" fill="#fff" stroke="#087f8c" strokeWidth="3"/><circle cx="32" cy="32" r="23" fill="#eaf7f6" stroke="#d6a83d" strokeWidth="1.5"/><rect x="17" y="20" width="30" height="20" rx="3" fill="#087f8c"/><rect x="20" y="23" width="24" height="14" rx="1" fill="#fff"/><path d="M13 45h38l-4 4H17z" fill="#d6a83d"/><path d="M25 29h14M25 33h10" stroke="#087f8c" strokeWidth="1.5" strokeLinecap="round"/></svg></span><span className="brand-copy"><strong>Smart Campus</strong><small>كلية الحاسبات والمعلومات · جامعة طنطا</small></span></a>
      <div className="nav-meta"><span className="live-dot"/><span>مساعدك الأكاديمي الذكي</span><i/><span className="faculty-name">كلية الحاسبات والمعلومات · جامعة طنطا</span></div>
      <a className="nav-link" href="https://ci.tanta.edu.eg/" target="_blank" rel="noreferrer">موقع الكلية <ArrowUpLeft size={15}/></a>
    </header>

    <main className="main-content">
      <section className="hero">
        <div className="hero-copy">
          <div className="eyebrow"><span className="eyebrow-icon"><Sparkles size={14}/></span> مستقبلك الجامعي، أوضح وأسهل</div>
          <h1>كل اللي يخص<br/><span className="gradient-text">رحلتك الجامعية</span><br/>في مكان واحد.</h1>
          <p className="hero-description">اسأل، افهم، وخد خطوتك الجاية بثقة. مساعدك الذكي بيساعدك توصل للمعلومة والإجراء المناسب حسب لائحتك الدراسية.</p>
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
            <div className="chat-topline"><div className="assistant-avatar"><Sparkles size={19}/></div><div className="chat-title"><b>المساعد الأكاديمي</b><span><i/> جاهز لمساعدتك</span></div><span className="powered-label">AI ASSISTANT</span></div>
            <div className="chat-body">
              <div className="welcome-message"><div className="message-avatar"><GraduationCap size={18}/></div><div className="message-bubble"><b>أهلًا بيك في Smart Campus 👋</b><p>أنا هنا عشان أساعدك تفهم اللوائح والإجراءات الجامعية. اكتب سؤالك أو اختار واحد من الأسئلة المقترحة.</p><small>اسأل عن أي موضوع دراسي أو تقني. وللأسئلة الإدارية، اختار لائحتك الصحيحة عشان الإجابة تكون دقيقة.</small></div></div>
              <div className="suggestions-label"><span/> أسئلة ممكن تهمك</div>
              <div className="suggestions">{suggestions.map((s,i)=><button className="suggestion-chip" key={s} onClick={()=>{setQuestion(s);setError("");}}>{i===0?<BookOpen size={15}/>:i===1?<CalendarDays size={15}/>:<FileText size={15}/>} {s}<ArrowLeft size={14}/></button>)}</div>
              <div className="composer"><textarea value={question} onChange={e=>setQuestion(e.target.value)} onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey){e.preventDefault();ask();}}} placeholder="اسأل عن أي موضوع: برمجة، ذكاء اصطناعي، رياضيات، أو إجراءات الكلية..." rows={2} aria-label="اكتب سؤالك"/><div className="composer-footer"><span><MessageCircle size={14}/> Enter للإرسال · Shift + Enter لسطر جديد</span><button className="send-button" onClick={()=>ask()} disabled={loading||!question.trim()}>{loading?<span className="loader"/>:<>اسأل المساعد <ArrowLeft size={17}/></>}</button></div></div>
              {error&&<div className="error-message"><CircleHelp size={17}/>{error}</div>}
              {loading&&<div className="loading-message"><span className="loader dark-loader"/><span>بنراجع سؤالك...</span></div>}
              {reply&&<div className="reply-card"><div className={reply.verified?"reply-status verified":"reply-status unverified"}>{reply.verified?<CheckCircle2 size={17}/>:<Clock3 size={17}/>} {reply.verified?"إجابة موثقة":"الإجابة غير متحققة"}</div><p>{reply.answer}</p>{reply.sources?.length>0&&<div className="sources-list">{reply.sources.map((s,i)=><div className="source-item" key={i}><BookOpen size={15}/><span>{s.title}{s.page?` · صفحة ${s.page}`:""} · لائحة {s.regulation_version}</span></div>)}</div>}</div>}
            </div>
            <div className="chat-disclaimer"><ShieldCheck size={14}/> المعلومات الإرشادية لا تُعد قرارًا رسميًا من الكلية.</div>
          </div>
        </div>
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
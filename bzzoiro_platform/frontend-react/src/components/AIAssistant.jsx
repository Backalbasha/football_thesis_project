import { useState, useRef, useEffect } from 'react';
import { askAI } from '../api';
import s from './AIAssistant.module.css';

export default function AIAssistant({ isDocked = false }) {
  const [isOpen, setIsOpen] = useState(false);
  const [messages, setMessages] = useState([
    { role: 'ai', text: "Hi! I'm your local AI Assistant. How can I help you today?" }
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    if (endRef.current) {
      endRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [messages, isOpen]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMsg = { role: 'user', text: input.trim() };
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
      const data = await askAI(userMsg.text, tz);
      
      if (data.sql_query && data.sql_query !== "None") {
        console.log(`[AI Debug] SQL Generated for "${userMsg.text}":\n`, data.sql_query);
      }
      
      setMessages(prev => [...prev, { 
        role: 'ai', 
        text: data.answer,
        sql: data.sql_query,
        retries: data.retries
      }]);
    } catch (err) {
      setMessages(prev => [...prev, { role: 'error', text: err.message || "Failed to contact AI." }]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={`${s.wrapper} ${isDocked ? s.docked : ''}`}>
      {/* Floating Button */}
      {!isDocked && (
        <button 
          className={`${s.toggleBtn} ${isOpen ? s.hidden : ''}`} 
          onClick={() => setIsOpen(true)}
        >
          ✨ Ask AI
        </button>
      )}

      {/* Chat Window */}
      {(isOpen || isDocked) && (
        <div className={s.chatWindow}>
          <div className={s.header}>
            <div className={s.headerTitle}>
              <span className={s.icon}>✨</span> AI Assistant
            </div>
            {!isDocked && <button className={s.closeBtn} onClick={() => setIsOpen(false)}>&times;</button>}
          </div>
          
          <div className={s.messages}>
            {messages.map((msg, i) => (
              <div key={i} className={`${s.messageWrapper} ${msg.role === 'user' ? s.userWrapper : s.aiWrapper}`}>
                <div className={`${s.bubble} ${s[msg.role]}`}>
                  {msg.text}
                  {msg.sql && msg.sql !== "None" && (
                    <div className={s.debugSql}>
                      <strong>Generated SQL:</strong>
                      <code>{msg.sql}</code>
                    </div>
                  )}
                  {msg.retries && msg.retries.length > 0 && (
                    <div className={s.debugSql}>
                      <strong>Retries & Errors:</strong>
                      <ul style={{margin: '5px 0', paddingLeft: '20px', fontSize: '0.85em', color: '#ff6b6b'}}>
                        {msg.retries.map((err, idx) => (
                          <li key={idx}>Attempt {idx+1}: {err}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            ))}
            {loading && (
              <div className={`${s.messageWrapper} ${s.aiWrapper}`}>
                <div className={`${s.bubble} ${s.ai} ${s.loading}`}>
                  <span className={s.dot}></span><span className={s.dot}></span><span className={s.dot}></span>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          <form onSubmit={handleSubmit} className={s.inputArea}>
            <input 
              type="text" 
              placeholder="Ask a question..." 
              value={input}
              onChange={(e) => setInput(e.target.value)}
              className={s.input}
              autoFocus
            />
            <button type="submit" className={s.sendBtn} disabled={loading || !input.trim()}>
              ➤
            </button>
          </form>
        </div>
      )}
    </div>
  );
}

// components/Contact.jsx
import { useState } from 'react';
import '../styles/Contact.scss';

const API_BASE_URL = (
  process.env.REACT_APP_API_URL ||
  'https://ai-engineer-portfolio-ittyavira-c-abraham.onrender.com'
).replace(/\/+$/, '');

const Contact = ({ personal }) => {
  const [form, setForm]     = useState({ name: '', email: '', message: '' });
  const [status, setStatus] = useState(null); // 'sent' | 'error' | null

  const handleChange = (e) =>
    setForm((prev) => ({ ...prev, [e.target.name]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setStatus('sending');

    try {
      const response = await fetch(`${API_BASE_URL}/api/contact/`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: form.name.trim(),
          email: form.email.trim(),
          message: form.message.trim(),
        }),
      });

      if (!response.ok) {
        throw new Error(`Contact request failed (${response.status}).`);
      }

      setStatus('sent');
      setForm({ name: '', email: '', message: '' });
      setTimeout(() => setStatus(null), 4000);
    } catch (error) {
      console.error('Contact submission failed.', error);
      setStatus('error');
    }
  };

  return (
    <>
      <section id="contact" className="section">
        <div className="container">
          <div className="section-eyebrow">06 · Contact</div>
          <h2 className="section-title">Let's Build Together</h2>

          <div className="contact__layout">

            {/* ── Left: info ── */}
            <div>
              <p className="contact__intro">
                Open to full-time AI / ML engineering roles, freelance projects,
                and research collaborations. Feel free to reach out via any channel below.
              </p>

              <div className="contact__links">
                <a href={`mailto:${personal.email}`} className="contact__link">
                  <span className="link-icon">@</span>
                  {personal.email}
                </a>
                <a href={personal.github} className="contact__link" target="_blank" rel="noreferrer">
                  <span className="link-icon">gh</span>
                  GitHub
                </a>
                <a href={personal.linkedin} className="contact__link" target="_blank" rel="noreferrer">
                  <span className="link-icon">in</span>
                  LinkedIn
                </a>
                <a href="/resume.pdf" className="contact__link" target="_blank" rel="noreferrer">
                  <span className="link-icon">cv</span>
                  Download Resume
                </a>
              </div>
            </div>

            {/* ── Right: form ── */}
            <form className="contact__form" onSubmit={handleSubmit}>
              <div className="contact__field">
                <label htmlFor="name">Name</label>
                <input
                  id="name" name="name" type="text"
                  placeholder="Your name"
                  value={form.name}
                  onChange={handleChange}
                  maxLength={100}
                  required
                />
              </div>

              <div className="contact__field">
                <label htmlFor="email">Email</label>
                <input
                  id="email" name="email" type="email"
                  placeholder="your@email.com"
                  value={form.email}
                  onChange={handleChange}
                  maxLength={254}
                  required
                />
              </div>

              <div className="contact__field">
                <label htmlFor="message">Message</label>
                <textarea
                  id="message" name="message"
                  placeholder="Tell me about the project or opportunity…"
                  value={form.message}
                  onChange={handleChange}
                  maxLength={5000}
                  required
                />
              </div>

              <button
                className="contact__submit"
                type="submit"
                disabled={status === 'sending' || !form.name.trim() || !form.email.trim() || !form.message.trim()}
              >
                {status === 'sending' ? 'Sending...' : status === 'sent' ? '✓ Message sent!' : status === 'error' ? 'Try again' : 'Send Message'}
              </button>
              <p role="status" aria-live="polite">
                {status === 'error' ? 'Message could not be sent. Please try again later.' : ''}
              </p>
            </form>

          </div>
        </div>
      </section>

      {/* ── Footer ── */}
      <footer className="footer">
        <div className="container">
          <div className="footer__copy">
            © {new Date().getFullYear()} {personal.name} · Built with React + SCSS
          </div>
          <div className="footer__links">
            <a href={personal.github}  className="footer__link" target="_blank" rel="noreferrer">GitHub</a>
            <a href={personal.linkedin} className="footer__link" target="_blank" rel="noreferrer">LinkedIn</a>
            <a href="/resume.pdf"       className="footer__link" target="_blank" rel="noreferrer">Resume</a>
          </div>
        </div>
      </footer>
    </>
  );
};

export default Contact;

// Cloudflare Pages Function: POST /api/lead
// Sends contact-form leads by email through Resend.
// Required environment variables (Cloudflare Pages > Settings > Variables):
//   RESEND_API_KEY  - Resend API key (secret)
//   LEAD_TO_EMAIL   - inbox that receives leads
//   LEAD_FROM_EMAIL - verified sender, e.g. leads@waterdamagegrandrapidsmi.com (optional)

const clean = (v, max = 500) => String(v || '').replace(/[\r\n]+/g, ' ').trim().slice(0, max);
const esc = (s) => s.replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const json = (body, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });

export async function onRequestPost({ request, env }) {
  let form;
  try {
    form = await request.formData();
  } catch {
    return json({ ok: false, error: 'Invalid form data.' }, 400);
  }
  // Honeypot: bots fill the hidden "website" field.
  if (clean(form.get('website'))) return json({ ok: true });

  const lead = {
    name: clean(form.get('name'), 100),
    phone: clean(form.get('phone'), 30),
    zip: clean(form.get('zip'), 5),
    issue: clean(form.get('issue'), 60),
    message: String(form.get('message') || '').trim().slice(0, 2000),
  };
  if (!lead.name || lead.phone.replace(/\D/g, '').length < 10 || !/^\d{5}$/.test(lead.zip)) {
    return json({ ok: false, error: 'Please enter your name, a 10-digit phone number and a 5-digit ZIP code.' }, 400);
  }
  if (!env.RESEND_API_KEY || !env.LEAD_TO_EMAIL) {
    return json({ ok: false, error: 'The form is not available right now. Please call instead.' }, 503);
  }

  const rows = Object.entries(lead)
    .map(([k, v]) => `<tr><td><b>${k}</b></td><td>${esc(v)}</td></tr>`)
    .join('');
  const res = await fetch('https://api.resend.com/emails', {
    method: 'POST',
    headers: { Authorization: `Bearer ${env.RESEND_API_KEY}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({
      from: env.LEAD_FROM_EMAIL || 'Rapids Water Cleanup <onboarding@resend.dev>',
      to: [env.LEAD_TO_EMAIL],
      subject: `New water damage lead: ${lead.issue} (${lead.zip})`,
      html: `<h2>New Rapids Water Cleanup lead</h2><table>${rows}</table>`,
    }),
  });
  if (!res.ok) return json({ ok: false, error: 'The form could not be sent. Please call instead.' }, 502);
  return json({ ok: true });
}

export const onRequest = () => json({ ok: false, error: 'Method not allowed.' }, 405);

export default {
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === 'POST' && url.pathname === '/telegram') {
      // Optional simple secret check
      const provided = request.headers.get('X-Telegram-Bot-Api-Secret-Token');
      if (env.TELEGRAM_WEBHOOK_SECRET && provided !== env.TELEGRAM_WEBHOOK_SECRET) {
        return new Response('Unauthorized', { status: 401 });
      }

      let update;
      try {
        update = await request.json();
      } catch (_) {
        return new Response('Bad Request', { status: 400 });
      }

      // Extract message text
      const msg = update?.message;
      const text = msg?.text;
      const user = msg?.from?.username || String(msg?.from?.id || 'unknown');

      let relayed = false;
      if (env.DISCORD_WEBHOOK_URL && text) {
        try {
          const payload = { content: `TG ${user}: ${text}`.slice(0, 1900) || '-' };
          const r = await fetch(env.DISCORD_WEBHOOK_URL, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload),
          });
          relayed = r.ok;
        } catch (_) {
          relayed = false;
        }
      }

      // Reply to user (optional): send message via Telegram API
      // We do not store chat_id; get it from update
      const chatId = msg?.chat?.id;
      if (env.TELEGRAM_BOT_TOKEN && chatId) {
        const replyText = relayed ? 'Relayed to Discord ✅' : 'Failed to relay ❌';
        try {
          await fetch(`https://api.telegram.org/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ chat_id: chatId, text: replyText }),
          });
        } catch (_) {
          // ignore reply errors
        }
      }

      return new Response('ok');
    }

    // Health check
    if (url.pathname === '/') {
      return new Response('OK');
    }

    return new Response('Not Found', { status: 404 });
  },
};



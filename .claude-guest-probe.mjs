// Reproduces the guest chat flow against the live deployment and logs what
// comes back over the socket. Usage: node probe.mjs <baseUrl> <mode>
//   mode = "saved"  → no chat_id, parent_id null (what the UI does once
//                      temporary chat is switched off: server mints a uuid)
//   mode = "temp"   → chat_id "local:<socket id>" (temporary chat)
import { io } from 'socket.io-client';

const [base, mode = 'saved'] = process.argv.slice(2);
const UA = 'Mozilla/5.0 (qwythos-guest-probe)';
const H = { 'User-Agent': UA, 'Content-Type': 'application/json' };

const sres = await fetch(`${base}/api/v1/guest/session`, { method: 'POST', headers: H, body: '{}' });
const session = await sres.json();
console.log('session', sres.status, { limit: session.limit, remaining: session.remaining, used: session.used, window_seconds: session.window_seconds, reset_in: session.reset_in, hasToken: !!session.token });
if (!session.token) process.exit(1);
const G = { ...H, 'X-Guest-Session': session.token };

const models = await (await fetch(`${base}/api/models`, { headers: G })).json();
const list = models.data ?? models;
const model = list.find((m) => /seed-2[.-]1-turbo/i.test(m.id)) ?? list[0];
console.log('models', list.length, 'using', model?.id);

const socket = io(base, {
	path: '/ws/socket.io',
	transports: ['websocket'],
	auth: { guest_token: session.token },
	extraHeaders: { 'User-Agent': UA }
});
await new Promise((ok, bad) => {
	socket.on('connect', ok);
	socket.on('connect_error', bad);
});
const joined = await socket.timeout(5000).emitWithAck('user-join', { auth: { guest_token: session.token } }).catch((e) => `no ack: ${e.message}`);
console.log('socket', socket.id, 'user-join ->', JSON.stringify(joined));

let events = 0;
let text = '';
socket.on('events', (e) => {
	events++;
	const t = e?.data?.type;
	const d = e?.data?.data ?? {};
	const delta = d?.choices?.[0]?.delta?.content ?? '';
	text += delta || (typeof d.content === 'string' ? '' : '');
	if (events <= 6 || d.done || d.error || t !== 'chat:completion')
		console.log('event', t, JSON.stringify(d).slice(0, 240));
});

const userId = crypto.randomUUID();
const asstId = crypto.randomUUID();
const body = {
	stream: true,
	model: model.id,
	messages: [{ role: 'user', content: 'Reply with just the word OK.' }],
	params: {},
	features: {},
	session_id: socket.id,
	...(mode === 'temp' ? { chat_id: `local:${socket.id}` } : {}),
	id: asstId,
	message_ids: [{ model_id: model.id, message_id: asstId, modelIdx: 0 }],
	parent_id: null,
	user_message: { id: userId, parentId: null, childrenIds: [asstId], role: 'user', content: 'Reply with just the word OK.' },
	background_tasks: {}
};
const cres = await fetch(`${base}/api/chat/completions`, { method: 'POST', headers: G, body: JSON.stringify(body) });
console.log('completion', cres.status, (await cres.text()).slice(0, 300));

await new Promise((r) => setTimeout(r, 25000));
const st = await fetch(`${base}/api/v1/guest/status`, { headers: G });
console.log('status', st.status, st.headers.get('cache-control'), await st.text());
console.log('total events', events, 'streamed text', JSON.stringify(text.slice(0, 80)));
socket.close();
process.exit(0);

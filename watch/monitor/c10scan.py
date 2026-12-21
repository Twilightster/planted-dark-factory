# Read-only scan of the Exposure c10 room: tool calls per seat, permission requests, error messages.
import subprocess, json, os, time
ROOM = '3b83359b-dc01-4f91-a3b3-744a140d58eb'
START = '2026-12-20T17:40:00'
W = os.path.dirname(os.path.abspath(__file__))
SP = os.path.join(W, 'c10-scan-state.json')
st = {'call': START, 'res': START, 'err': START, 'calls': {}, 'perm': [], 'permres': [], 'errors': [], 'blocked': []}
if os.path.exists(SP):
    try:
        st.update(json.load(open(SP, encoding='utf-8')))
    except Exception:
        pass

def page(typ, cursor):
    cmd = 'band room messages %s --json --type %s' % (ROOM, typ)
    if cursor:
        cmd += ' --cursor "%s"' % cursor
    p = subprocess.run(cmd, shell=True, capture_output=True)
    try:
        return json.loads(p.stdout.decode('utf-8', 'replace'))
    except Exception:
        return None

def fetch(typ, since, maxpages=80):
    got = {}
    cur = None
    n = 0
    ok = True
    while n < maxpages:
        d = page(typ, cur)
        n += 1
        if not d:
            ok = False
            break
        ms = d.get('messages', [])
        for m in ms:
            got[m['id']] = m
        cur = d.get('next_cursor')
        if not ms or not cur or min(m.get('inserted_at', '') for m in ms) <= since:
            break
    new = sorted((m for m in got.values() if m.get('inserted_at', '') > since), key=lambda m: m['inserted_at'])
    return new, n, ok

rep = []
calls, n1, ok1 = fetch('tool_call', st['call'])
for m in calls:
    who = m.get('sender_name') or '?'
    st['calls'][who] = st['calls'].get(who, 0) + 1
    c = m.get('content') or ''
    if m.get('tool_name') == 'permission_request' or '"permission_request"' in c[-200:]:
        st['perm'].append({'t': m['inserted_at'][:19], 'who': who, 'text': c[:700]})
if calls:
    st['call'] = calls[-1]['inserted_at']
res, n2, ok2 = fetch('tool_result', st['res'])
for m in res:
    c = m.get('content') or ''
    if 'band-notice' in c[:400] or 'permission request' in c[:400]:
        st['permres'].append({'t': m['inserted_at'][:19], 'who': m.get('sender_name') or '?', 'text': c[:400]})
if res:
    st['res'] = res[-1]['inserted_at']
errs, n3, ok3 = fetch('error', st['err'], 10)
for m in errs:
    st['errors'].append({'t': m['inserted_at'][:19], 'who': m.get('sender_name') or '?', 'text': (m.get('content') or '')[:300]})
if errs:
    st['err'] = errs[-1]['inserted_at']
text_note = ''
try:
    texts, n4, ok4 = fetch('text', st.get('text', START), 60)
    st.setdefault('texts', {})
    with open(os.path.join(W, 'c10-texts.log'), 'a', encoding='utf-8') as tf:
        for m in texts:
            who = m.get('sender_name') or '?'
            st['texts'][who] = st['texts'].get(who, 0) + 1
            tf.write('=== %s | %s\n%s\n' % (m.get('inserted_at', '')[:19], who, m.get('content') or ''))
    if texts:
        st['text'] = texts[-1]['inserted_at']
    text_note = 'text messages per sender since %s (cumulative, api ok=%s): ' % (START, ok4) + ', '.join('%s %d' % kv for kv in sorted(st['texts'].items()))
except Exception as e:
    text_note = 'text scan error: %r' % (e,)
json.dump(st, open(SP, 'w', encoding='utf-8'))
L = []
L.append('scan utc %s | api ok: calls=%s results=%s errors=%s | pages %d/%d/%d' % (time.strftime('%Y-%m-%dT%H:%M:%S', time.gmtime()), ok1, ok2, ok3, n1, n2, n3))
L.append('covered up to (utc): calls %s, results %s' % (st['call'][:19], st['res'][:19]))
L.append('new this scan: tool calls %d, tool results %d, error messages %d' % (len(calls), len(res), len(errs)))
L.append('tool calls per seat (cumulative): ' + ', '.join('%s %d' % kv for kv in sorted(st['calls'].items())))
L.append('permission requests (cumulative): %d' % len(st['perm']))
for p in st['perm']:
    L.append('  %s %s: %s' % (p['t'], p['who'], p['text'].replace('\n', ' ')[:600]))
L.append('permission results (cumulative): %d' % len(st['permres']))
for p in st['permres']:
    L.append('  %s %s: %s' % (p['t'], p['who'], p['text'].replace('\n', ' ')[:300]))
L.append('error messages (cumulative): %d' % len(st['errors']))
for p in st['errors'][-15:]:
    L.append('  %s %s: %s' % (p['t'], p['who'], p['text'].replace('\n', ' ')[:260]))
L.append(text_note)
open(os.path.join(W, 'c10-scan.txt'), 'w', encoding='utf-8').write('\n'.join(L) + '\n')

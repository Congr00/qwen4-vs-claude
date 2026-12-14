#!/usr/bin/env python3
# build.py agent <left.jsonl> <right.jsonl> out.json  |  build.py race <race.json> out.json
# Turns logs into pane events [t_seconds, kind, text] for sbs.html
import json, sys, re, datetime as dt
def ts(s): return dt.datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
def clean(s): return re.sub(r'\bLuke\b', 'user', re.sub(r'$HOME', '~', re.sub(r'$HOME/llm/cc-local/tasks/bench/[^/\s"]+/?', './', s)))
def agent(path):
    ev = []; end = None; dur = None
    for l in open(path):
        try: d = json.loads(l)
        except Exception: continue
        if d.get('type') == 'result':
            end = ts(d['written_at']) if 'written_at' in d else None; dur = d.get('duration_ms')
        if d.get('type') not in ('assistant', 'user') or not isinstance(d['message']['content'], list): continue
        t = ts(d['timestamp'])
        for c in d['message']['content']:
            k = c.get('type')
            if k == 'text' and c['text'].strip(): ev.append([t, 'say', clean(c['text'].strip())[:300]])
            elif k == 'tool_use':
                i = c['input']; a = i.get('command') or i.get('file_path') or i.get('pattern') or json.dumps(i)[:100]
                ev.append([t, 'tool', c['name'] + '  ' + clean(a).split('\n')[0][:110]])
            elif k == 'tool_result':
                r = c.get('content'); r = r if isinstance(r, str) else ' '.join(x.get('text', '') for x in (r or []) if isinstance(x, dict))
                lines = [x for x in clean(r).split('\n') if x.strip()][:2]
                ev.append([t, 'out', '\n'.join(x[:110] for x in lines)])
    t0 = (end - dur / 1000) if end and dur else ev[0][0] - 1
    return {'events': [[round(e[0] - t0, 2)] + e[1:] for e in ev], 'end': round((end or ev[-1][0]) - t0, 1)}
if sys.argv[1] == 'agent':
    out = {'mode': 'agent', 'left': agent(sys.argv[2]), 'right': agent(sys.argv[3])}
else:
    r = json.load(open(sys.argv[2]))
    out = {'mode': 'race', 'prompt': r['prompt']}
    for side, k in (('left', 'sonnet'), ('right', 'qwen')):
        out[side] = {'events': [[e[0], 'txt', e[1]] for e in r[k]['events']], 'end': r[k]['end'], 'tokens': r[k]['usage'].get('output_tokens')}
json.dump(out, open(sys.argv[-1], 'w'), ensure_ascii=False)
print({s: (len(out[s]['events']), out[s]['end']) for s in ('left', 'right')})

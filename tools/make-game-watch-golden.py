"""Writes (or checks) tests/fixtures/game-watch-golden.json: the REAL engine's answers (Ryagram ryagram/games/one_video.py and watch_along.py) for MADE-UP subtitle files,
so tests/game-watch.test.mjs can prove assets/game-watch.js (the browser port used by the live Games page's watch-along) gives exactly the same cues, rounds,
pause times, times typed and host views. Every line here is invented; nothing is a real show, person, line or subtitle file.

    py -I -B tools/make-game-watch-golden.py <folder holding ryagram/games>            writes the file
    py -I -B tools/make-game-watch-golden.py <folder holding ryagram/games> --check    exits 1 if the committed file differs
"""
import json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'tests' / 'fixtures' / 'game-watch-golden.json'
args = [a for a in sys.argv[1:] if not a.startswith('--')]
if not args:
    sys.exit(__doc__)
sys.path.insert(0, str(Path(args[0]).resolve()))
from ryagram.games import one_video as OV  # noqa: E402
from ryagram.games import watch_along as WA  # noqa: E402

THINGS = ['walrus', 'umbrella', 'submarine', 'parrot', 'lighthouse', 'cactus', 'trumpet', 'giraffe', 'lantern', 'pancake', 'volcano', 'pretzel', 'toaster', 'goat',
          'spoon', 'harbour', 'bakery', 'museum', 'circus', 'garden']


def t(ms, sep=','):
    return f'{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}{sep}{ms % 1000:03d}'


def episode(minutes, every, *, odd_gap=500, extras=True, vtt=False):
    """A made-up episode: a heard line and its answer every `every` ms; even pairs leave 1.5 s of quiet, odd pairs odd_gap ms. With extras: tags, a sound note, a
    speaker label, a two-speaker subtitle, a song line and a stock phrase repeated, so every rule of the cleaning and the plan is used."""
    out, n = (['WEBVTT', ''] if vtt else []), 1
    sep = '.' if vtt else ','
    for i in range(minutes * 60000 // every):
        s = i * every + 1000
        gap = 1500 if i % 2 == 0 else odd_gap
        heard = f'On day {i} the {THINGS[i % 20]} borrowed my {THINGS[(i * 7 + 3) % 20]} again'
        ans = f'and the {THINGS[(i * 3 + 1) % 20]} number {i} laughed.'
        if extras and i % 5 == 1:
            heard = '<i>' + heard + '</i> [door shuts]'
        if extras and i % 7 == 2:
            heard = 'MAYOR: ' + heard
        if extras and i % 9 == 4:
            ans = 'I do not know.'                      # the same answer many times: a stock phrase after a while
        if extras and i % 11 == 6:
            heard = '- Are you coming to the ' + THINGS[i % 20] + '?\n- In a minute, ' + THINGS[(i + 5) % 20] + '.'
        if extras and i % 13 == 8:
            ans = '\u266a la la la \u266a'
        for st, en, text in ((s, s + 2400, heard), (s + 2400 + gap, s + 2400 + gap + 1600, ans)):
            out.append(('' if vtt else f'{n}\n') + f'{t(st, sep)} --> {t(en, sep)}\n{text}\n')
            n += 1
    return '\n'.join(out)


CASES = [
    {'name': 'a 25-minute episode, plain', 'text': episode(25, 20000, extras=False), 'seed': 'w', 'rounds': 30},
    {'name': 'a 22-minute episode with tags, sound notes, labels, two speakers, songs and a stock phrase', 'text': episode(22, 17000), 'seed': 'night-1', 'rounds': 10},
    {'name': 'the same as WebVTT, a little late (shift -700 ms)', 'text': episode(22, 17000, vtt=True), 'seed': 'night-1', 'rounds': 10, 'shift_ms': -700},
    {'name': 'a 90-minute film, every gap long enough', 'text': episode(90, 23000, odd_gap=1300), 'seed': 'film', 'rounds': 40},
    {'name': 'five rounds asked for', 'text': episode(25, 20000), 'seed': 'five', 'rounds': 5},
]


def plan_json(text, seed, rounds, shift_ms=0):
    cues = OV.cues_from_subtitles(text, shift_ms=shift_ms)
    out = {'cues': cues, 'candidates': len(OV.candidates(cues))}
    try:
        pl = WA.plan(cues, 'm', 'Made Up S01E01', rounds=rounds, seed=seed)
    except Exception as e:                     # noqa: BLE001  a refusal is part of the golden answer too
        out['error'] = str(e)
        return out
    rows = []
    for r, p, a in pl:
        pub = r.to_public()
        pub.pop('id')
        rows.append({'pause_at_ms': p, 'answer_at_ms': a, 'answer': r.answer, 'rarity': r.rarity, 'base_points': 40.0 + 40.0 * r.rarity + 20.0 * min(len(r.answer), 10) / 10.0,
                     'phrase_count': r.phrase_count, 'problems': r.problems, 'public': pub})
    out['plan'] = rows
    return out


def clean_cases():
    raws = ['{\\an8}<i>BOB:</i> I said [door slams] no (laughs) way.', '\u266a la la \u266a', '[thunder]', '- Are you coming?\n- In a minute.', '# humming #',
            'DR. SMITH: Sit\\Ndown, please.', '  -- well --  ', 'MAN 2: Over here!', 'no label: here', '<font color="#fff">Coloured</font> words']
    return [{'raw': r, 'parts': OV.clean_text(r)} for r in raws]


def time_cases():
    out = []
    for s in ['12:30', '1:02:03', '754', ' 12:30.5 ', '0:05', '', '12:', 'ab', '12:75', '1:61:00', '-3', '1:2:3:4', '00:00', '59:59.999', 'inf', 'nan', '1e2', '12:3e1', ' 12 : 30 ', '.5']:
        try:
            out.append({'text': s, 'ms': WA.parse_time(s)})
        except WA.WatchError as e:
            out.append({'text': s, 'error': str(e)})
    return out


class Fake:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def clock_steps():
    """A script of clock steps and the host view after each: Set, Playing, wait, Paused, a speed correction, a wild time, the countdown, a missed round."""
    up = [[200000, 201500], [400000, 401500], [700000, 701500]]
    f = Fake()
    c = WA.WatchClock(now=f)
    script = [('view',), ('set', 150000), ('wait', 30), ('playing',), ('wait', 46), ('wait', 4.1), ('wait', 2), ('paused',), ('wait', 100), ('playing',),
              ('wait', 396), ('set', 760000), ('wait', 50), ('set', 999000), ('wait', 1), ('paused',), ('set', 0), ('playing',), ('wait', 300), ('set', 400000),
              ('paused',), ('set', 150000), ('playing',), ('wait', 360), ('set', 520000), ('wait', 360), ('set', 870000), ('wait', 1200),          # GEO 11-29: a 10 s jump, then the true time
              ('paused',), ('set', 150000), ('playing',), ('wait', 400), ('set', 550800), ('wait', 100)]          # a real 0.2% speed difference is still corrected
    out = []
    for step in script:
        if step[0] == 'set':
            c.set_time(step[1])
        elif step[0] == 'playing':
            c.playing()
        elif step[0] == 'paused':
            c.paused()
        elif step[0] == 'wait':
            f.t += step[1]
        out.append({'step': list(step), 'view': WA.view(c, [tuple(u) for u in up])})
    return {'upcoming': up, 'steps': out}


def sync_cases():
    """Find by words (watch_sync.match) on a made-up episode: whole lines, typos, a dropped or extra word, across a subtitle break, a catchphrase alone and
    with context, words not in it, too few words, and a chant with and without the clock's estimate."""
    import random
    from ryagram.games import watch_sync as WS
    rng = random.Random(5)
    who = ['walrus', 'baker', 'parrot', 'cousin', 'giraffe', 'mayor', 'librarian', 'goat', 'penguin', 'volcano']
    did = ['borrowed', 'painted', 'forgot', 'hid', 'polished', 'dropped', 'found', 'sold', 'carried', 'juggled']
    what = ['umbrella', 'submarine', 'cactus', 'lantern', 'pancake', 'pretzel', 'toaster', 'kite', 'teapot', 'ladder']
    adj = ['grumpy', 'tiny', 'sleepy', 'famous', 'nervous', 'polite', 'clumsy', 'brave', 'noisy', 'curious', 'shiny', 'wobbly']
    lines = []
    for i in range(120):
        if i in (20, 70, 100):
            lines.append('Nobody tells the walrus what to do.')
        elif i in (50, 51):
            lines.append('No no no no no.')
        else:
            lines.append(f'The {rng.choice(adj)} {rng.choice(who)} {rng.choice(did)} the {rng.choice(adj)} {rng.choice(what)} at noon.')
    text = '\n'.join(f'{i + 1}\n{t(1000 + i * 6000)} --> {t(1000 + i * 6000 + 4500)}\n{x}\n' for i, x in enumerate(lines))
    cues = OV.cues_from_subtitles(text)
    words = WS.timeline(cues)
    typed = [lines[k] for k in (3, 17, 44, 88, 119)]
    typed += [' '.join(lines[30].split()[-3:] + lines[31].split()[:5]), lines[60].replace('the', 'teh', 1), 'um ' + lines[62], ' '.join(lines[64].split()[1:])]
    typed += ['Nobody tells the walrus what to do.', ' '.join(lines[69].split()[-4:]) + ' Nobody tells the walrus what to do.', 'purple elephants dance slowly tomorrow',
              'the walrus borrowed', '', 'no no no no no', ' '.join(lines[5].split()[:6])]
    out = []
    for tx in typed:
        out.append({'text': tx, 'hint_ms': None, 'got': WS.match(tx, cues, words=words)})
    for hint in (cues[50]['end_ms'] + 300, cues[51]['end_ms'] + 300):
        out.append({'text': 'no no no no no', 'hint_ms': hint, 'got': WS.match('no no no no no', cues, words=words, hint_ms=hint)})
    return {'text': text, 'cases': out}


def golden():
    return {'note': 'Made by the real engine (Ryagram one_video.py, watch_along.py) over MADE-UP subtitle files, written by tools/make-game-watch-golden.py; nothing here is real.',
            'cases': [dict(name=c['name'], seed=c['seed'], rounds=c['rounds'], shift_ms=c.get('shift_ms', 0), text=c['text'],
                           **plan_json(c['text'], c['seed'], c['rounds'], c.get('shift_ms', 0))) for c in CASES],
            'clean': clean_cases(), 'times': time_cases(), 'clock': clock_steps(), 'sync': sync_cases(),
            'ties': [{'seed': s, 'at': a, 'tie': WA.tie(s, a)} for s, a in (('w', 163900), ('', 0), ('night-1', 1234567), ('\u00e9t\u00e9', 42))]}


text = json.dumps(golden(), indent=1, ensure_ascii=True, sort_keys=True) + '\n'
if '--check' in sys.argv:
    if not OUT.is_file() or OUT.read_text(encoding='utf-8').replace('\r\n', '\n') != text:
        print(f'{OUT.relative_to(ROOT)} differs from what the engine gives now: run without --check and commit it')
        sys.exit(1)
    print('game-watch-golden.json matches the engine')
    sys.exit(0)
OUT.write_text(text, encoding='utf-8', newline='\n')
print(f'wrote {OUT.relative_to(ROOT)} ({len(text)} bytes, {len(CASES)} cases)')

"""Thornkeep's animation graphs (docs/spec/animation.md 3): one per character skeleton, the same
moveset with each character's stance. Writes anim/<character>.anim.json.

    python samples/thornkeep/build_anims.py

Clip times are seconds into the Universal Animation Library's clips (models/anim/ual1.glb and
ual2.glb). Notifies: `hit` windows (the blade can wound), `chain` windows (the next swing may be
queued), `release` (a thrown or cast thing leaves the hand), `evade` (invulnerable while rolling),
`step` (a footfall).

Blows that do not stop a fighter (an armoured one, a guarded one) play a flinch in an additive
upper-body slot over whatever it does; hit reactions, the light swings and rolls start
inertialized, and guard comes and goes inertialized (animation.md 3a). Each graph's ragdoll
(animation.md 6b) is read off its character's skeleton: capsules from bone to bone, hinged elbows
and knees, the fallen going limp.
"""
import json
import os
import struct

HERE = os.path.dirname(os.path.abspath(__file__))

CLIPS = {
    'Sword_Regular_A': {'notifies': [{'name': 'swing', 'at': 0.08}, {'name': 'hit', 'from': 0.12, 'to': 0.30}]},
    'Sword_Regular_A_Rec': {'notifies': [{'name': 'chain', 'from': 0.0, 'to': 0.45}]},
    'Sword_Regular_B': {'notifies': [{'name': 'swing', 'at': 0.10}, {'name': 'hit', 'from': 0.14, 'to': 0.36}]},
    'Sword_Regular_B_Rec': {'notifies': [{'name': 'chain', 'from': 0.0, 'to': 0.50}]},
    'Sword_Regular_C': {'notifies': [{'name': 'swing', 'at': 0.45}, {'name': 'hit', 'from': 0.50, 'to': 0.95}]},
    'Sword_Attack_RM': {'root_motion': True, 'notifies': [{'name': 'swing', 'at': 0.48}, {'name': 'hit', 'from': 0.52, 'to': 0.86}]},
    'Sword_Dash_RM': {'root_motion': True, 'notifies': [{'name': 'swing', 'at': 0.40}, {'name': 'hit', 'from': 0.42, 'to': 0.80}]},
    'Sword_Regular_Combo': {'notifies': [
        {'name': 'swing', 'at': 0.30}, {'name': 'hit', 'from': 0.34, 'to': 0.60},
        {'name': 'swing', 'at': 1.10}, {'name': 'hit', 'from': 1.14, 'to': 1.40},
        {'name': 'swing', 'at': 1.95}, {'name': 'hit', 'from': 2.00, 'to': 2.40}]},
    'Melee_Hook': {'notifies': [{'name': 'swing', 'at': 0.10}, {'name': 'hit', 'from': 0.15, 'to': 0.35}]},
    'Shield_OneShot': {'notifies': [{'name': 'swing', 'at': 0.20}, {'name': 'hit', 'from': 0.25, 'to': 0.45}]},
    'Shield_Dash_RM': {'root_motion': True, 'notifies': [{'name': 'hit', 'from': 0.20, 'to': 0.80}]},
    'Spell_Simple_Shoot': {'notifies': [{'name': 'release', 'at': 0.22}]},
    'OverhandThrow': {'notifies': [{'name': 'release', 'at': 0.62}]},
    'Roll_RM': {'root_motion': True, 'notifies': [{'name': 'evade', 'from': 0.04, 'to': 0.58}]},
    'Hit_Knockback_RM': {'root_motion': True},
    'Walk_Loop': {'notifies': [{'name': 'step', 'at': 0.10}, {'name': 'step', 'at': 0.78}]},
    'Jog_Fwd_Loop': {'notifies': [{'name': 'step', 'at': 0.05}, {'name': 'step', 'at': 0.53}]},
    'Sprint_Loop': {'notifies': [{'name': 'step', 'at': 0.05}, {'name': 'step', 'at': 0.40}]},
}


def montage(slot, sections, fade_in=0.08, fade_out=0.18, inertial=False):
    m = {'slot': slot, 'fade_in': fade_in, 'fade_out': fade_out, 'sections': sections}
    if inertial:
        m['blend_in'] = 'inertial'
    return m


def sec(name, clip, nxt=None, rate=1.0):
    s = {'name': name, 'clip': clip}
    if nxt:
        s['next'] = nxt
    if rate != 1.0:
        s['rate'] = rate
    return s


MONTAGES = {
    'light_a': montage('full', [sec('a', 'Sword_Regular_A', 'a_rec', 1.1), sec('a_rec', 'Sword_Regular_A_Rec')],
                       fade_in=0.12, inertial=True),
    'light_b': montage('full', [sec('b', 'Sword_Regular_B', 'b_rec', 1.1), sec('b_rec', 'Sword_Regular_B_Rec')],
                       fade_in=0.12, inertial=True),
    'light_c': montage('full', [sec('c', 'Sword_Regular_C', None, 1.15)], fade_in=0.12, fade_out=0.25,
                       inertial=True),
    'heavy': montage('full', [sec('heavy', 'Sword_Attack_RM')], fade_in=0.1, fade_out=0.25),
    'dash': montage('full', [sec('dash', 'Sword_Dash_RM')], fade_in=0.06, fade_out=0.25),
    'combo3': montage('full', [sec('combo', 'Sword_Regular_Combo')], fade_out=0.25),
    'hook': montage('full', [sec('hook', 'Melee_Hook', 'rec'), sec('rec', 'Melee_Hook_Rec')]),
    'roll': montage('full', [sec('roll', 'Roll_RM', None, 1.2)], fade_in=0.1, fade_out=0.15, inertial=True),
    'hit_chest': montage('full', [sec('hit', 'Hit_Chest')], fade_in=0.12, fade_out=0.12, inertial=True),
    'hit_head': montage('full', [sec('hit', 'Hit_Head')], fade_in=0.12, fade_out=0.12, inertial=True),
    'knockback': montage('full', [sec('hit', 'Hit_Knockback_RM')], fade_in=0.12, fade_out=0.2, inertial=True),
    'guard_break': montage('full', [sec('break', 'Idle_Shield_Break')], fade_in=0.12, fade_out=0.2,
                           inertial=True),
    # Flinches: the hit reactions' motion from their first frame, laid over the upper body.
    'flinch_chest': montage('flinch', [sec('hit', 'Hit_Chest', None, 1.2)], fade_in=0.03, fade_out=0.15),
    'flinch_head': montage('flinch', [sec('hit', 'Hit_Head', None, 1.2)], fade_in=0.03, fade_out=0.15),
    'bash': montage('full', [sec('bash', 'Shield_OneShot')], fade_out=0.2),
    'charge': montage('full', [sec('charge', 'Shield_Dash_RM')], fade_in=0.06, fade_out=0.25),
    'cast': montage('full', [sec('cast', 'Spell_Simple_Shoot')], fade_in=0.06, fade_out=0.15),
    'throw': montage('full', [sec('throw', 'OverhandThrow', None, 1.15)], fade_out=0.2),
    'drink': montage('upper', [sec('drink', 'Consume')], fade_in=0.15, fade_out=0.2),
}

# Per character: its skeleton file, its idle and its guard.
CAST = {
    'sellsword': {'idle': 'Sword_Idle', 'guard': 'Sword_Block'},
    'brigand': {'idle': 'Sword_Idle', 'guard': 'Sword_Block'},
    'brute': {'idle': 'Idle_Shield_Loop', 'guard': 'Idle_Shield_Loop'},
    'archer': {'idle': 'Idle_Loop', 'guard': 'Sword_Block'},
    'warden': {'idle': 'Idle_Shield_Loop', 'guard': 'Idle_Shield_Loop'},
}


def skeleton(name):
    """The rest pose's global turn and place of every node of a character's file, by name."""
    with open(os.path.join(HERE, 'models', 'chars', f'{name}.glb'), 'rb') as f:
        data = f.read()
    length = struct.unpack('<I', data[12:16])[0]
    nodes = json.loads(data[20:20 + length])['nodes']
    parent = {c: i for i, n in enumerate(nodes) for c in n.get('children', [])}
    out = {}

    def qmul(a, b):
        ax, ay, az, aw = a
        bx, by, bz, bw = b
        return [aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
                aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz]

    def glob(i):
        n = nodes[i]
        r, t = n.get('rotation', [0, 0, 0, 1]), n.get('translation', [0, 0, 0])
        if i not in parent:
            return r, t
        pr, pt = glob(parent[i])
        d = rotate(pr, t)
        return qmul(pr, r), [pt[k] + d[k] for k in range(3)]

    for i, n in enumerate(nodes):
        out[n['name']] = glob(i)
    return out


def rotate(q, v):
    x, y, z, w = q
    c = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])]
    return [v[0] + w * c[0] + (y * c[2] - z * c[1]), v[1] + w * c[1] + (z * c[0] - x * c[2]),
            v[2] + w * c[2] + (x * c[1] - y * c[0])]


def ragdoll(name):
    """Capsules from bone to bone over the skeleton (the characters face +z, their left +x, arms
    out in the rest pose). Hinges are given in the model's space and turned into each bone's
    frame; a knee bends back about +x, an elbow forward about y."""
    bones = skeleton(name)

    def local(joint, axis):
        r = bones[joint][0]
        return [round(x, 6) for x in rotate([-r[0], -r[1], -r[2], r[3]], axis)]

    def body(joint, to, radius, mass, **kw):
        b = {'joint': joint, 'to': to, 'radius': radius, 'mass': mass}
        b.update(kw)
        return b

    head = body('Head', None, 0.11, 5, swing_deg=40, twist_deg=50)
    del head['to']
    head.update(length=0.24, axis=local('Head', [0, 1, 0]))
    out = [
        body('pelvis', 'spine_02', 0.13, 13),
        body('spine_02', 'neck_01', 0.15, 17, swing_deg=25, twist_deg=20),
        head,
    ]
    for side, x in (('l', 1), ('r', -1)):
        out += [
            body(f'upperarm_{side}', f'lowerarm_{side}', 0.055, 2.5, swing_deg=95, twist_deg=45),
            body(f'lowerarm_{side}', f'hand_{side}', 0.045, 1.6, hinge=local(f'lowerarm_{side}', [0, 1, 0]),
                 limits_deg=[-140, 0] if x > 0 else [0, 140]),
            body(f'thigh_{side}', f'calf_{side}', 0.08, 9, swing_deg=70, twist_deg=20),
            body(f'calf_{side}', f'foot_{side}', 0.065, 4.5, hinge=local(f'calf_{side}', [1, 0, 0]),
                 limits_deg=[0, 140]),
        ]
    return {'friction': 0.8, 'angular_damping': 1.0, 'bodies': out}


def graph(name, c):
    return {
        'format': 'amoris-animgraph',
        'version': 1,
        'skeleton': f'models/chars/{name}.glb',
        'libraries': ['models/anim/ual1.glb', 'models/anim/ual2.glb'],
        'sockets': ['hand_r', 'hand_l', 'Head', 'spine_03', 'pelvis'],
        'params': {'speed': 0, 'blocking': False, 'dead': False},
        'clips': CLIPS,
        'masks': {'upper': [{'joint': 'spine_01', 'weight': 0.6}, {'joint': 'spine_02'}]},
        'layers': [
            {'name': 'base', 'start': 'move', 'states': {
                'move': {'blend1d': {'param': 'speed', 'points': [
                    [0, c['idle']], [1.6, 'Walk_Loop'], [3.8, 'Jog_Fwd_Loop'], [6.2, 'Sprint_Loop']]}},
                'block': {'clip': c['guard'], 'loop': c['guard'].endswith('_Loop'), 'rate': 1.6},
                'dead': {'clip': 'Death01', 'loop': False},
            }, 'transitions': [
                {'from': '*', 'to': 'dead', 'when': [['dead', '==', True]], 'fade': 0.15},
                {'from': 'move', 'to': 'block', 'when': [['blocking', '==', True]], 'fade': 0.15,
                 'blend': 'inertial'},
                {'from': 'block', 'to': 'move', 'when': [['blocking', '==', False]], 'fade': 0.2,
                 'blend': 'inertial'},
            ]},
            {'name': 'upper', 'mask': 'upper', 'slot': 'upper'},
            {'name': 'full', 'slot': 'full'},
            {'name': 'flinch', 'blend': 'add', 'mask': 'upper', 'slot': 'flinch'},
        ],
        'montages': MONTAGES,
        'ragdoll': ragdoll(name),
    }


def main():
    os.makedirs(os.path.join(HERE, 'anim'), exist_ok=True)
    for name, c in CAST.items():
        path = os.path.join(HERE, 'anim', f'{name}.anim.json')
        with open(path, 'w', encoding='utf-8', newline='\n') as f:
            json.dump(graph(name, c), f, indent=1)
            f.write('\n')
        print(path)


if __name__ == '__main__':
    main()

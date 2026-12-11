"""Extract word connections for reflowed diagrams.

The generated data contains only word indices. Image pixels are used only to
identify the printed connections, never as rendering geometry.
Requires opencv-python and numpy.
"""
import json
import tempfile
from collections import deque
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent


HAND_BUILT_MIN_ID = 156

VERIFIED_EDGES = {
    1: [
        ('@', 'ambition'),
        ('ambition', 'ambitious'),
        ('aggressive', 'aggression'),
        ('@', 'aggressive'),
        ('congress', 'congressional'),
        ('congress', 'parliament'),
        ('parliament', 'parliamentary'),
        ('aggressive', 'congress'),
        ('congress', 'ambassador'),
        ('@', 'conquer'),
        ('conquer', 'conquest'),
        ('conquest', 'conqueror'),
    ],
    2: [
        ('@', 'eminent'),
        ('eminent', 'eminence'),
        ('eminent', 'prominent'),
        ('prominent', 'prominence'),
        ('eminent', 'outstanding'),
        ('@', 'fabulous'),
        ('fabulous', 'terrific'),
        ('@', 'grand'),
        ('grand', 'magnificent'),
        ('magnificent', 'magnitude'),
        ('magnificent', 'magnify'),
        ('@', 'remarkable'),
        ('remarkable', 'remark'),
        ('remark', 'comment'),
        ('comment', 'commentary'),
        ('comment', 'commentator'),
        ('@', 'exceptional'),
        ('exceptional', 'exception'),
        ('@', 'exemplary'),
        ('exemplary', 'exemplify'),
        ('exemplify', 'instance'),
        ('@', 'brilliant'),
        ('brilliant', 'brilliance'),
        ('@', 'tremendous'),
    ],
    6: [
        ('ascend', 'ascendancy'),
        ('surge', 'stable'),
        ('stable', 'stabilise'),
        ('stabilise', 'stability'),
        ('ascend', 'soar'),
        ('soar', 'surge'),
        ('inherit', 'inheritance'),
        ('descendant', 'offspring'),
        ('coherent', 'coherence'),
        ('inherent', 'coherent'),
        ('inherit', 'inherent'),
        ('coherent', 'cohesion'),
        ('descend', 'descent'),
        ('heir', 'heiress'),
        ('ascend', 'descend'),
        ('inherit', 'heir'),
        ('descendant', 'inherit'),
        ('coherent', 'cohesive'),
        ('descend', 'descendant'),
        ('heritage', 'legacy'),
        ('inherit', 'heritage'),
        ('@', 'ascend'),
    ],
    9: [
        ('arouse', 'arousal'),
        ('rise', 'arise'),
        ('arise', 'arouse'),
        ('praise', 'compliment'),
        ('compliment', 'complimentary'),
        ('applaud', 'applause'),
        ('rise', 'uprising'),
        ('praise', 'applaud'),
        ('celebrate', 'celebration'),
        ('praise', 'celebrate'),
        ('celebrate', 'celebrity'),
        ('ceremony', 'ceremonial'),
        ('rise', 'raise'),
        ('raise', 'praise'),
        ('celebrate', 'ceremony'),
        ('ceremony', 'ritual'),
        ('praise', 'appraise'),
        ('appraise', 'appraisal'),
        ('rise', 'comprise'),
        ('prize', 'award'),
        ('reward', 'rewarding'),
        ('praise', 'prize'),
        ('prize', 'reward'),
        ('reward', 'ward'),
        ('prize', 'trophy'),
        ('trophy', 'catastrophe'),
        ('catastrophe', 'catastrophic'),
        ('@', 'rise'),
    ],
    10: [
        ('elevation', 'eligible'),
        ('eligible', 'eligibility'),
        ('@', 'uphold'),
        ('uphold', 'hoist'),
        ('element', 'elementary'),
        ('elevation', 'element'),
        ('element', 'factor'),
        ('factor', 'ingredient'),
        ('elevate', 'elevator'),
        ('elevator', 'elevation'),
        ('@', 'elevate'),
        ('alliance', 'coalition'),
        ('ally', 'alliance'),
        ('element', 'ally'),
    ],
    14: [
        ('@', 'foresee'),
        ('foresee', 'foreseeable'),
        ('forth', 'forthcoming'),
        ('@', 'forth'),
        ('scene', 'scenic'),
        ('sight', 'scene'),
        ('scene', 'scenario'),
        ('cast', 'broadcast'),
        ('scene', 'landscape'),
        ('forecast', 'cast'),
        ('@', 'forecast'),
        ('foresight', 'sight'),
        ('sight', 'horizon'),
        ('horizon', 'horizontal'),
        ('@', 'foretell'),
        ('@', 'foresight'),
        ('sight', 'orient'),
        ('orient', 'orientation'),
        ('orient', 'oriental'),
        ('insight', 'insightful'),
        ('foremost', 'beforehand'),
        ('@', 'foremost'),
        ('foresight', 'sightseeing'),
        ('sightseeing', 'oversight'),
        ('oversight', 'insight'),
    ],
    18: [
        ('diagnose', 'diagnosis'),
        ('@', 'diagnose'),
        ('destroy', 'destruction'),
        ('perish', 'destroy'),
        ('destroy', 'destructive'),
        ('@', 'perish'),
        ('clinic', 'clinical'),
        ('@', 'clinic'),
        ('devastate', 'devastating'),
        ('perish', 'devastate'),
        ('devastate', 'devastation'),
        ('chronic', 'chronically'),
        ('@', 'chronic'),
        ('remedy', 'remedial'),
        ('chronic', 'chronicle'),
        ('@', 'remedy'),
        ('therapy', 'therapist'),
        ('malicious', 'malice'),
        ('benign', 'malicious'),
        ('remedy', 'therapy'),
        ('@', 'benign'),
        ('therapy', 'therapeutical'),
        ('benign', 'malignant'),
        ('@', 'salvation'),
        ('salvation', 'physician'),
        ('contagious', 'acute'),
        ('wholesome', 'contagious'),
        ('@', 'wholesome'),
        ('@', 'surgery'),
        ('surgery', 'surgical'),
        ('surgical', 'surgeon'),
        ('fatal', 'fatality'),
        ('@', 'fatal'),
        ('@', 'medication'),
        ('medication', 'tablet'),
        ('tablet', 'portable'),
        ('severe', 'severity'),
        ('@', 'severe'),
        ('obscure', 'obscurity'),
        ('rescue', 'obscure'),
        ('obscure', 'vague'),
        ('terminal', 'terminate'),
        ('@', 'terminal'),
        ('@', 'rescue'),
        ('secure', 'security'),
        ('obscure', 'secure'),
        ('secure', 'consecutive'),
    ],
    20: [
        ('@', 'renew'),
        ('renew', 'renewable'),
        ('renewable', 'renewal'),
        ('refresh', 'refreshment'),
        ('@', 'refresh'),
        ('outdated', 'old-fashioned'),
        ('refresh', 'stale'),
        ('stale', 'outdated'),
        ('refresh', 'update'),
        ('update', 'upgrade'),
        ('recur', 'recurrence'),
        ('occur', 'occurrence'),
        ('@', 'recur'),
        ('recur', 'incur'),
        ('incur', 'occur'),
        ('recur', 'curb'),
        ('tribe', 'tribal'),
        ('trivial', 'via'),
        ('@', 'resource'),
        ('resource', 'resourceful'),
        ('virtue', 'virtuous'),
        ('trivial', 'virtue'),
        ('tribe', 'trivial'),
        ('trivial', 'navigate'),
        ('recycle', 'recyclable'),
        ('navigate', 'navigation'),
        ('@', 'recycle'),
        ('trivial', 'deviate'),
        ('deviate', 'deviation'),
        ('recycle', 'triple'),
        ('triple', 'tribe'),
    ],
    23: [
        ('mess', 'messy'),
        ('tangle', 'mess'),
        ('chaos', 'chaotic'),
        ('@', 'tangle'),
        ('tangle', 'chaos'),
        ('chaos', 'chore'),
        ('joint', 'adjacent'),
        ('tangle', 'disorder'),
        ('disorder', 'joint'),
        ('@', 'blend'),
        ('blend', 'compound'),
        ('compound', 'hybrid'),
        ('static', 'statute'),
        ('statute', 'statutory'),
        ('stationary', 'static'),
        ('turbulence', 'turmoil'),
        ('static', 'status'),
        ('fluctuate', 'stationary'),
        ('turbulent', 'turbulence'),
        ('static', 'statistic'),
        ('turbulence', 'fluctuate'),
        ('stationary', 'station'),
        ('statistic', 'statistical'),
        ('fluctuate', 'fluctuation'),
        ('@', 'turbulent'),
        ('fierce', 'harsh'),
        ('harsh', 'rigorous'),
        ('rigorous', 'rigour'),
        ('turbulent', 'fierce'),
        ('fierce', 'savage'),
    ],
    32: [
        ('guard', 'guardian'),
        ('regard', 'disregard'),
        ('@', 'shield'),
        ('shield', 'helmet'),
        ('helmet', 'safeguard'),
        ('safeguard', 'guard'),
        ('guard', 'regard'),
        ('regard', 'regarding'),
        ('hazard', 'hazardous'),
        ('regard', 'regardless'),
        ('endanger', 'hazard'),
        ('hazard', 'harass'),
        ('harass', 'harassment'),
        ('stake', 'gamble'),
        ('venture', 'jeopardy'),
        ('jeopardy', 'jeopardise'),
        ('endanger', 'stake'),
        ('peril', 'perilous'),
        ('fortune', 'fortunate'),
        ('venture', 'peril'),
        ('peril', 'fortune'),
        ('fortune', 'misfortune'),
        ('@', 'endanger'),
        ('peril', 'mislead'),
        ('mislead', 'misleading'),
        ('misleading', 'steer'),
        ('endanger', 'venture'),
        ('venture', 'adventure'),
        ('adventure', 'adventurer'),
        ('adventurer', 'adventurous'),
        ('adventure', 'advent'),
        ('ventilate', 'ventilation'),
        ('venture', 'vent'),
        ('vent', 'ventilate'),
        ('circulate', 'circulation'),
        ('ventilate', 'circulate'),
        ('circulate', 'circuit'),
        ('endanger', 'experience'),
        ('experience', 'experienced'),
        ('circulate', 'whirl'),
    ],
    34: [
        ('proficient', 'proficiency'),
        ('proficiency', 'sufficient'),
        ('sufficient', 'suffice'),
        ('deficient', 'deficiency'),
        ('proficient', 'artificial'),
        ('artificial', 'efficient'),
        ('efficient', 'efficiency'),
        ('flaw', 'flawless'),
        ('handicap', 'handicapped'),
        ('proficient', 'deficient'),
        ('deficient', 'flaw'),
        ('drawback', 'setback'),
        ('setback', 'handicap'),
        ('deficient', 'drawback'),
        ('infringe', 'infringement'),
        ('default', 'breach'),
        ('breach', 'infringe'),
        ('deficient', 'fault'),
        ('fault', 'default'),
        ('@', 'proficient'),
    ],
    39: [
        ('interviewer', 'interviewee'),
        ('supervise', 'supervision'),
        ('interview', 'interviewer'),
        ('superior', 'superiority'),
        ('interfere', 'interference'),
        ('view', 'interfere'),
        ('view', 'interview'),
        ('supervise', 'supervisor'),
        ('superior', 'inferior'),
        ('inferior', 'inferiority'),
        ('supervise', 'superior'),
        ('intervene', 'intervention'),
        ('view', 'intervene'),
        ('superior', 'superb'),
        ('vise', 'supervise'),
        ('interact', 'interactive'),
        ('supreme', 'supremacy'),
        ('view', 'interact'),
        ('superior', 'supreme'),
        ('interact', 'interaction'),
        ('superstition', 'superstitious'),
        ('superior', 'superstition'),
        ('supervise', 'monitor'),
        ('superstition', 'religion'),
        ('view', 'preview'),
        ('religion', 'religious'),
        ('@', 'view'),
        ('@', 'vise'),
    ],
    42: [
        ('private', 'privacy'),
        ('privacy', 'privatise'),
        ('privatise', 'privatisation'),
        ('gossip', 'grasp'),
        ('mature', 'maturity'),
        ('adolescent', 'private'),
        ('gossip', 'whisper'),
        ('mutter', 'mature'),
        ('mature', 'premature'),
        ('whisper', 'mutter'),
        ('private', 'gossip'),
        ('gossip', 'image'),
        ('image', 'imaging'),
        ('adolescent', 'adolescence'),
        ('adolescence', 'idle'),
        ('idle', 'idly'),
        ('moral', 'morality'),
        ('gossip', 'moral'),
        ('mortal', 'mortality'),
        ('adolescent', 'campus'),
        ('campus', 'campaign'),
        ('moral', 'mortal'),
        ('@', 'adolescent'),
    ],
    50: [
        ('manufacturer', 'mandate'),
        ('mandate', 'mandatory'),
        ('manuscript', 'manual'),
        ('script', 'scripture'),
        ('manufacture', 'manufacturer'),
        ('manufacturer', 'emancipate'),
        ('manuscript', 'manufacture'),
        ('emancipate', 'emancipation'),
        ('manufacturer', 'manoeuvre'),
        ('manufacture', 'facility'),
        ('script', 'manuscript'),
        ('facility', 'facilitate'),
        ('facilitate', 'facilitation'),
        ('affection', 'affectionate'),
        ('affection', 'infect'),
        ('infect', 'infection'),
        ('infection', 'infectious'),
        ('manuscript', 'affection'),
        ('defect', 'defective'),
        ('script', 'transcript'),
        ('affection', 'defect'),
        ('affection', 'effect'),
        ('effect', 'effective'),
        ('effective', 'void'),
        ('@', 'script'),
    ],
    63: [
        ('subsidy', 'subsidise'),
        ('subsidise', 'allowance'),
        ('allowance', 'bonus'),
        ('bonus', 'privilege'),
        ('privilege', 'privileged'),
        ('subsidy', 'dole'),
        ('dole', 'dividend'),
        ('avenue', 'bypass'),
        ('bypass', 'whereby'),
        ('revenue', 'avenue'),
        ('avenue', 'freeway'),
        ('freeway', 'aisle'),
        ('revenge', 'revengeful'),
        ('subsidy', 'revenue'),
        ('revenue', 'revenge'),
        ('revenue', 'inventory'),
        ('guideline', 'deadline'),
        ('deadline', 'skyline'),
        ('skyline', 'streamline'),
        ('subsidy', 'guideline'),
        ('underlie', 'underlying'),
        ('under', 'underlie'),
        ('underline', 'under'),
        ('underlie', 'align'),
        ('align', 'alignment'),
        ('guideline', 'underline'),
        ('under', 'undermine'),
        ('undermine', 'undergo'),
        ('undergo', 'undertake'),
        ('@', 'subsidy'),
    ],
    68: [
        ('@', 'currency'),
        ('currency', 'current'),
        ('current', 'currently'),
        ('@', 'monetary'),
        ('monetary', 'money'),
        ('money', 'harmony'),
        ('harmony', 'harmonious'),
        ('@', 'loan'),
        ('loan', 'landlord'),
        ('landlord', 'estate'),
        ('@', 'wealth'),
        ('wealth', 'wealthy'),
        ('wealth', 'treasure'),
        ('@', 'enrich'),
        ('enrich', 'incentive'),
        ('incentive', 'decent'),
        ('decent', 'accent'),
        ('@', 'property'),
        ('property', 'proper'),
        ('proper', 'appropriate'),
        ('proper', 'suitable'),
        ('suitable', 'suit'),
        ('suit', 'outfit'),
        ('suit', 'suite'),
        ('@', 'possess'),
        ('possess', 'possession'),
        ('possession', 'possessive'),
    ],
    71: [
        ('grave', 'gravity'),
        ('@', 'grave'),
        ('aggravate', 'aggravation'),
        ('grave', 'aggravate'),
        ('@', 'grant'),
        ('grant', 'granted'),
        ('grieve', 'grief'),
        ('grief', 'grievous'),
        ('@', 'grind'),
        ('grind', 'grid'),
        ('grid', 'grieve'),
        ('relieve', 'relief'),
        ('grieve', 'relieve'),
        ('alleviate', 'alleviation'),
        ('relieve', 'alleviate'),
    ],
    77: [
        ('instant', 'instantaneous'),
        ('immediate', 'immediately'),
        ('@', 'instant'),
        ('mediate', 'mediator'),
        ('mediator', 'mediation'),
        ('medium', 'amid'),
        ('amid', 'midst'),
        ('instant', 'immediate'),
        ('medium', 'middle-class'),
        ('immediate', 'mediate'),
        ('mediate', 'medieval'),
        ('medieval', 'medium'),
        ('medium', 'midday'),
        ('medium', 'midwife'),
        ('@', 'constant'),
        ('mediate', 'intermediate'),
        ('intermediate', 'intermediary'),
    ],
    84: [
        ('tend', 'tendency'),
        ('tendency', 'attend'),
        ('attend', 'attendance'),
        ('attendance', 'attendant'),
        ('tend', 'contend'),
        ('contention', 'contentious'),
        ('contend', 'contention'),
        ('intention', 'intentional'),
        ('tend', 'intend'),
        ('intend', 'intent'),
        ('intent', 'intention'),
        ('extend', 'extended'),
        ('extended', 'extension'),
        ('extension', 'extensive'),
        ('extent', 'scale'),
        ('dimension', 'dimensional'),
        ('extend', 'extent'),
        ('extent', 'dimension'),
        ('dimension', 'mention'),
        ('measure', 'measurement'),
        ('tend', 'extend'),
        ('dimension', 'measure'),
        ('measure', 'measurable'),
        ('extent', 'pattern'),
        ('extend', 'stretch'),
        ('space', 'spacious'),
        ('spacious', 'spatial'),
        ('extend', 'space'),
        ('@', 'tend'),
    ],
    85: [
        ('optical', 'optic'),
        ('optional', 'optical'),
        ('optimal', 'optimum'),
        ('optical', 'optimal'),
        ('opt', 'option'),
        ('option', 'optional'),
        ('discipline', 'disciplined'),
        ('disciplined', 'disciplinary'),
        ('compulsory', 'discipline'),
        ('punctual', 'punctuality'),
        ('optional', 'compulsory'),
        ('discipline', 'punctual'),
        ('principle', 'principal'),
        ('method', 'methodical'),
        ('methodology', 'method'),
        ('discipline', 'principle'),
        ('principle', 'methodology'),
        ('methodology', 'ideal'),
        ('idealism', 'idealistic'),
        ('ideal', 'idealism'),
        ('doctrine', 'dogma'),
        ('hospitable', 'hospitality'),
        ('opt', 'apt'),
        ('principle', 'doctrine'),
        ('cordial', 'cordiality'),
        ('doctrine', 'hospitable'),
        ('hospitable', 'cordial'),
        ('@', 'opt'),
    ],
    89: [
        ('serve', 'servant'),
        ('servant', 'observe'),
        ('observe', 'observer'),
        ('observer', 'observation'),
        ('observation', 'observant'),
        ('serve', 'reserve'),
        ('reserve', 'reserved'),
        ('reserved', 'reservation'),
        ('reservation', 'reservoir'),
        ('serve', 'conserve'),
        ('conserve', 'conservation'),
        ('conservation', 'conservative'),
        ('serve', 'deserve'),
        ('deserve', 'preserve'),
        ('preserve', 'preservation'),
        ('preservation', 'preservative'),
        ('@', 'serve'),
    ],
    91: [
        ('grope', 'rope'),
        ('groan', 'moan'),
        ('flap', 'flip'),
        ('grip', 'grope'),
        ('flip', 'grip'),
        ('grope', 'groan'),
        ('groan', 'complain'),
        ('complain', 'complaint'),
        ('@', 'flap'),
    ],
    94: [
        ('accomplish', 'accomplishment'),
        ('@', 'accomplish'),
        ('@', 'fulfil'),
        ('fulfil', 'fulfilment'),
        ('victory', 'victorious'),
        ('achieve', 'achievement'),
        ('@', 'achieve'),
        ('@', 'victory'),
        ('triumph', 'triumphant'),
        ('victory', 'triumph'),
        ('champion', 'championship'),
        ('victory', 'tournament'),
        ('tournament', 'champion'),
        ('technique', 'technical'),
        ('technical', 'technician'),
        ('@', 'feat'),
        ('feat', 'defeat'),
        ('defeat', 'punch'),
        ('punch', 'technique'),
        ('technique', 'craft'),
        ('craft', 'handicraft'),
        ('handicraft', 'artifact'),
        ('jet', 'jerk'),
        ('jerk', 'aviation'),
        ('technique', 'jet'),
    ],
    95: [
        ('inhabit', 'inhabitant'),
        ('reside', 'resident'),
        ('resident', 'residential'),
        ('residential', 'residence'),
        ('@', 'inhabit'),
        ('@', 'reside'),
        ('inhabit', 'habitat'),
        ('preside', 'president'),
        ('president', 'presidential'),
        ('presidential', 'presidency'),
        ('reside', 'preside'),
        ('@', 'dwell'),
        ('dwell', 'dweller'),
        ('dweller', 'dwelling'),
        ('address', 'tackle'),
        ('tackle', 'cope'),
        ('solvent', 'dissolve'),
        ('dissolve', 'soluble'),
        ('address', 'solve'),
        ('solve', 'solution'),
        ('solution', 'solvent'),
        ('settle', 'settlement'),
        ('@', 'settle'),
        ('@', 'address'),
        ('address', 'resolve'),
        ('resolve', 'resolution'),
        ('resolution', 'resolute'),
        ('trail', 'trailer'),
        ('rail', 'trail'),
        ('trace', 'track'),
        ('track', 'rail'),
        ('address', 'trace'),
        ('rail', 'derail'),
        ('derail', 'derailment'),
    ],
    97: [
        ('suspend', 'suspense'),
        ('suspense', 'suspension'),
        ('@', 'suspend'),
        ('suspend', 'pendulum'),
        ('pendulum', 'appendix'),
        ('symphony', 'melody'),
        ('melody', 'melodious'),
        ('symphony', 'symptom'),
        ('symptom', 'symposium'),
        ('postpone', 'symphony'),
        ('sympathy', 'sympathise'),
        ('sympathise', 'sympathetic'),
        ('@', 'postpone'),
        ('symphony', 'sympathy'),
        ('pathetic', 'mercy'),
        ('postpone', 'postponement'),
        ('mercy', 'merciful'),
        ('symphony', 'pathetic'),
        ('naive', 'naivety'),
        ('pathetic', 'naive'),
        ('naive', 'innocent'),
        ('innocent', 'innocence'),
    ],
    98: [
        ('unfold', 'undo'),
        ('fold', 'unfold'),
        ('sophisticated', 'sophistication'),
        ('veteran', 'sophisticated'),
        ('@', 'fold'),
        ('lay', 'lay-off'),
        ('fold', 'overlap'),
        ('lay', 'layman'),
        ('layer', 'lay'),
        ('amateur', 'veteran'),
        ('layman', 'amateur'),
        ('wrinkle', 'zigzag'),
        ('@', 'wrinkle'),
        ('@', 'layer'),
        ('lay', 'layout'),
        ('relay', 'deputy'),
        ('deputy', 'vice'),
        ('layer', 'delay'),
        ('delay', 'relay'),
    ],
    117: [
        ('reproduce', 'reproductive'),
        ('reproduce', 'reproduction'),
        ('duplicate', 'duplication'),
        ('challenge', 'challenging'),
        ('arrange', 'arrangement'),
        ('honour', 'honourable'),
        ('duplicate', 'reproduce'),
        ('dual', 'duplicate'),
        ('@', 'challenge'),
        ('pregnant', 'pregnancy'),
        ('@', 'pregnant'),
        ('glory', 'glorious'),
        ('honour', 'honorary'),
        ('@', 'trigger'),
        ('pregnant', 'divorce'),
        ('range', 'arrange'),
        ('@', 'garment'),
        ('single', 'couple'),
        ('couple', 'coupon'),
        ('@', 'single'),
        ('glory', 'honour'),
        ('@', 'vulgar'),
        ('@', 'glory'),
        ('@', 'range'),
        ('single', 'dual'),
        ('lag', 'lame'),
        ('tame', 'melt'),
        ('lame', 'tame'),
        ('@', 'lag'),
        ('engage', 'engagement'),
        ('range', 'engage'),
    ],
    121: [
        ('distinguish', 'distinguishable'),
        ('intrinsic', 'intrinsically'),
        ('bewilder', 'bewilderment'),
        ('complexion', 'complication'),
        ('distinguish', 'distinction'),
        ('distinction', 'distinctive'),
        ('instinct', 'distinguish'),
        ('complication', 'complicated'),
        ('perplex', 'perplexity'),
        ('distinguish', 'extinguish'),
        ('extinct', 'extinction'),
        ('complication', 'complicate'),
        ('@', 'complexion'),
        ('complex', 'complexity'),
        ('confuse', 'confusion'),
        ('diffuse', 'diffusion'),
        ('intricate', 'intrinsic'),
        ('complicated', 'intricate'),
        ('intricate', 'intricacy'),
        ('diffuse', 'disperse'),
        ('perplex', 'bewilder'),
        ('intrinsic', 'instinct'),
        ('distinction', 'distinct'),
        ('perplex', 'confuse'),
        ('confuse', 'diffuse'),
        ('@', 'perplex'),
        ('extinguish', 'extinct'),
        ('@', 'complex'),
        ('perplex', 'baffle'),
        ('fuse', 'fusion'),
        ('confuse', 'fuse'),
        ('refute', 'refutation'),
        ('diffuse', 'refute'),
    ],
    126: [
        ('consolidate', 'consolidation'),
        ('fragmentary', 'fragmentation'),
        ('solid', 'consolidate'),
        ('frantic', 'frantically'),
        ('fragment', 'fragmentary'),
        ('fluid', 'watertight'),
        ('solid', 'solidarity'),
        ('affluent', 'affluence'),
        ('frame', 'framework'),
        ('fluent', 'affluent'),
        ('flatter', 'flattery'),
        ('fraction', 'fracture'),
        ('@', 'fraction'),
        ('solid', 'solidify'),
        ('solid', 'solidity'),
        ('@', 'fragment'),
        ('flatter', 'flutter'),
        ('flame', 'flatter'),
        ('fluent', 'fluency'),
        ('fragile', 'frantic'),
        ('@', 'fragile'),
        ('flutter', 'fluent'),
        ('frame', 'flame'),
        ('flame', 'fluid'),
        ('@', 'frame'),
        ('fluid', 'solid'),
        ('flame', 'flare'),
    ],
    137: [
        ('reconcile', 'reconciliatory'),
        ('reconcile', 'reconciliation'),
        ('investigate', 'investigation'),
        ('investigate', 'investigator'),
        ('convention', 'conventional'),
        ('consult', 'consultation'),
        ('survey', 'investigate'),
        ('invest', 'investment'),
        ('consult', 'convention'),
        ('convey', 'conveyance'),
        ('consult', 'condolence'),
        ('census', 'consensus'),
        ('consensus', 'reconcile'),
        ('consensus', 'unanimous'),
        ('militant', 'militancy'),
        ('invest', 'investor'),
        ('military', 'militant'),
        ('corps', 'military'),
        ('tact', 'contact'),
        ('convention', 'convene'),
        ('tact', 'tactful'),
        ('assault', 'consult'),
        ('consult', 'counsel'),
        ('@', 'assault'),
        ('siege', 'besiege'),
        ('@', 'retreat'),
        ('investigate', 'census'),
        ('investigate', 'invest'),
        ('contact', 'intact'),
        ('convey', 'survey'),
        ('tactful', 'tactic'),
        ('convene', 'convey'),
        ('@', 'attack'),
        ('assault', 'insult'),
        ('tank', 'bullet'),
        ('retreat', 'siege'),
        ('navy', 'corps'),
        ('navy', 'naval'),
        ('@', 'tact'),
        ('tank', 'navy'),
        ('@', 'tank'),
        ('consultation', 'consultative'),
        ('consultative', 'consultant'),
    ],
    146: [
        ('differentiate', 'differentiation'),
        ('compatible', 'compatibility'),
        ('compassion', 'compassionate'),
        ('indifferent', 'differentiate'),
        ('indifferent', 'indifference'),
        ('@', 'enthusiastic'),
        ('influence', 'influential'),
        ('enthusiastic', 'indifferent'),
        ('passion', 'passionate'),
        ('compact', 'compatible'),
        ('passion', 'compassion'),
        ('enthusiastic', 'enthusiast'),
        ('impact', 'influence'),
        ('compassion', 'compass'),
        ('@', 'passion'),
        ('compassion', 'compact'),
        ('compact', 'impact'),
        ('@', 'sober'),
        ('sober', 'soda'),
        ('enthusiasm', 'enthusiastically'),
        ('enthusiast', 'enthusiasm'),
    ],
    149: [
        ('numerous', 'innumerable'),
        ('cargo', 'numerical'),
        ('@', 'carpenter'),
        ('numerical', 'numerous'),
        ('@', 'carriage'),
        ('carriage', 'carrier'),
        ('carrier', 'caravan'),
        ('@', 'charge'),
        ('@', 'career'),
        ('cart', 'cargo'),
        ('carriage', 'cart'),
        ('@', 'car'),
    ],
}


def read_groups():
    source = (ROOT / "data.js").read_text("utf8")
    return json.loads(source.split("=", 1)[1].strip().removesuffix(";"))


def center_box(hsv):
    mask = cv2.inRange(hsv, (106, 90, 50), (150, 255, 255))
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    candidates = [r for r in stats[1:] if r[4] > 1200 and r[2] > 65 and r[3] > 30]
    return tuple(map(int, max(candidates, key=lambda r: r[4])[:4])) if candidates else None


def clipped_box(x, y, w, h, pad_x, pad_y, width, height):
    return (max(0, round(x-pad_x)), max(0, round(y-pad_y)),
            min(width-1, round(x+w+pad_x)), min(height-1, round(y+h+pad_y)))


def component_links(group):
    image = cv2.imdecode(np.fromfile(ROOT / group["image"], np.uint8), cv2.IMREAD_COLOR)
    height, width = image.shape[:2]
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    center = center_box(hsv)
    if not center:
        return [], None
    boxes = []
    for word in group["words"]:
        boxes.append(clipped_box(word["x"]*width/100, word["y"]*height/100,
                                 word["w"]*width/100, word["h"]*height/100,
                                 7, 6, width, height))
    cx, cy, cw, ch = center
    boxes.append(clipped_box(cx, cy, cw, ch, 0, 0, width, height))
    links = []
    for low, high, saturation in [(76, 106, 35), (106, 155, 45), (34, 76, 35), (0, 28, 25)]:
        mask = cv2.inRange(hsv, (low, saturation, 80), (high-1, 255, 255))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
        for left, top, right, bottom in boxes:
            mask[top:bottom+1, left:right+1] = 0
        count, components, stats, _ = cv2.connectedComponentsWithStats(mask)
        attached = [set() for _ in range(count)]
        for word_index, (left, top, right, bottom) in enumerate(boxes):
            shell = components[max(0, top-3):min(height, bottom+4), max(0, left-3):min(width, right+4)]
            ids, sizes = np.unique(shell, return_counts=True)
            for component, size in zip(ids, sizes):
                if component and size >= 2 and stats[component, 4] >= 3:
                    attached[int(component)].add(word_index)
        for attached_nodes in attached:
            if len(attached_nodes) >= 2:
                links.append(attached_nodes)
    return links, center


def parents_from_components(group):
    count = len(group["words"])
    parents = [-2] * count
    if group["id"] >= 154:
        return [-1] * count, count
    links, center = component_links(group)
    incidence = [[] for _ in range(count+1)]
    for link_index, members in enumerate(links):
        for member in members:
            incidence[member].append(link_index)
    queue = deque([count])
    visited = {count}
    used_links = set()
    while queue:
        node = queue.popleft()
        for link_index in incidence[node]:
            if link_index in used_links:
                continue
            used_links.add(link_index)
            for child in sorted(links[link_index]):
                if child not in visited:
                    visited.add(child)
                    parents[child] = -1 if node == count else node
                    queue.append(child)
    # A faint or interrupted main trunk may disconnect a valid printed subtree.
    # Traverse only observed colored-line links. Its innermost word becomes the
    # topic child, so no relationship is invented between unrelated components.
    cx, cy, cw, ch = center or (50, 50, 0, 0)
    image = cv2.imdecode(np.fromfile(ROOT / group["image"], np.uint8), cv2.IMREAD_COLOR)
    height, width = image.shape[:2]
    center_x, center_y = cx+cw/2, cy+ch/2
    def radius(index):
        word = group["words"][index]
        x, y = (word["x"]+word["w"]/2)*width/100, (word["y"]+word["h"]/2)*height/100
        return ((x-center_x)**2+(y-center_y)**2)**.5
    for root in sorted(range(count), key=radius):
        if root in visited:
            continue
        parents[root] = -1
        visited.add(root)
        queue = deque([root])
        while queue:
            node = queue.popleft()
            for link_index in incidence[node]:
                if link_index in used_links:
                    continue
                used_links.add(link_index)
                for child in sorted(links[link_index]):
                    if child not in visited:
                        visited.add(child)
                        parents[child] = node
                        queue.append(child)
    unresolved = sum(not incidence[index] for index in range(count))
    return parents, unresolved


def verified_parents(group):
    edges = VERIFIED_EDGES.get(group["id"])
    if edges is None:
        return None
    indices = {word["word"]: index for index, word in enumerate(group["words"])}
    parents = [-1] * len(group["words"])
    for parent, child in edges:
        parents[indices[child]] = -1 if parent == "@" else indices[parent]
    return parents


def validate(parents):
    for node in range(len(parents)):
        visited = set()
        current = node
        while current >= 0:
            assert current not in visited, "Cycle in word graph"
            assert current < len(parents)
            visited.add(current)
            current = parents[current]


def existing_graphs():
    path = ROOT / "graph-data.js"
    if not path.exists():
        return {}
    text = path.read_text("utf8").strip()
    return json.loads(text[len("window.WORD_GRAPHS = "):].rstrip(";"))


def main():
    groups = read_groups()
    preserved = existing_graphs()
    graphs = {}
    unresolved = {}
    for group in groups:
        if group["id"] >= HAND_BUILT_MIN_ID:
            entry = preserved.get(str(group["id"]))
            if not entry or len(entry["parents"]) != len(group["words"]):
                raise SystemExit("Missing hand-built graph for group " + str(group["id"]))
            graphs[str(group["id"])] = entry
            continue
        parents = verified_parents(group)
        missing = 0
        if parents is None:
            parents, missing = parents_from_components(group)
        validate(parents)
        graphs[str(group["id"])] = {"parents": parents}
        unresolved[str(group["id"])] = missing
    (ROOT / "graph-data.js").write_text("window.WORD_GRAPHS = " + json.dumps(graphs, separators=(",", ":")) + ";\n", "utf8")
    print("Groups", len(graphs), "word nodes", sum(len(g["parents"]) for g in graphs.values()))
    print("Unresolved words attached to topic", sum(unresolved.values()))
    (Path(tempfile.gettempdir()) / "cet6-v3-graph-report.json").write_text(json.dumps(unresolved, indent=2), "utf8")


if __name__ == "__main__":
    main()


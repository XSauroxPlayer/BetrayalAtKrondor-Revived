"""Italian strings inside KRONDOR.EXE (v1.02 CD): stats, conditions, inventory and combat labels, money.

Every change is checked against the original bytes (an already translated file is accepted as it is).
- TEXT: strings rewritten in place; the Italian must fit in the English string plus the NUL bytes after it.
- MOVED: longer strings written into POOL (space freed from the cheat-menu banners); the code that pushes the
  English string's DGROUP offset (push/mov imm16, listed by file offset of the operand) is pointed at the new one.
- CODE: byte patches. "%ld sovereign%c" gets 's' or 0 from the code: it now gets 'e' or 'a' (sovrane/sovrana).
"""
import struct

DGROUP = 180688  # file offset of DS:0 (segment 10717, the Borland copyright string sits at DS:0004)

TEXT = [
    # far data: conditions (23-byte records) and skills (15-byte records)
    (171136, "Sick", "Malato"), (171159, "Plagued", "Appestato"), (171182, "Poisoned", "Avvelenato"),
    (171205, "Drunk", "Ubriaco"), (171228, "Healing", "Guarigione"), (171251, "Starving", "Affamato"),
    (171274, "Near-death", "Moribondo"),
    (171312, "Health", "Salute"), (171327, "Stamina", "Vigore"), (171342, "Speed", "Velocità"),
    (171357, "Strength", "Forza"), (171372, "Defense", "Difesa"), (171387, "Accy: Crossbow", "Mira: balestra"),
    (171402, "Accy: Melee", "Mira: mischia"), (171417, "Accy: Casting", "Mira: magia"),
    (171432, "Assessment", "Valutazione"), (171447, "Armorcraft", "Arte armature"),
    (171462, "Weaponcraft", "Arte armi"),
    (171477, "Barding", "Arte bardica"), (171492, "Haggling", "Contrattare"), (171507, "Lockpick", "Scassinare"),
    (171522, "Scouting", "Esplorazione"), (171537, "Stealth", "Furtività"),
    # money
    (182645, "%ld.%ld gold", "%ld.%ld oro"), (182658, "%ld gold %ld silver", "%ld oro %ld argento"),
    (182678, "%ld silver", "%ld arg."), (182689, "%ld gold", "%ld oro"),
    (182698, "%ld sovereigns and %ld royal", "%ld sovrane e %ld reali"),
    (182727, "%ld sovereign and %ld royal", "%ld sovrana e %ld reali"), (182755, "%ld royal", "%ld reali"),
    (182765, "s", ""),  # appended to "royal" when there are more than one
    (182767, "%ld sovereign%c", "%ld sovran%c"),
    (184634, "%ld gold %ld silver", "%ld oro %ld argento"), (184654, "%ld silver", "%ld arg."),
    (184665, "%ld gold", "%ld oro"),
    # dialog
    (183646, "GoodBye", "Addio"), (183654, " asked about:", " chiese di:"), (183668, "Cancel", "Annulla"),
    # cheat menu (the second banner pair is pointed at the first one, its bytes become POOL)
    (183868, "-> CHEAT CENTRAL <-", "TRUCCHI"), (183888, "Enjoy with caution...", "Usare con cautela..."),
    # teleport, camp, shop
    (184036, "%d sovereigns", "%d sovrane"), (184097, "From:", "Da:"), (184103, "To:", "A:"),
    (184107, "Cost:", "Costo"), (184248, "Party Gold:", "Oro gruppo:"), (184622, "Unavailable", "Non dispon."),
    # inventory and character screens
    (184755, "N/A", "N/D"), (184762, "of", "di"), (184768, "Ratings:", "Valori:"), (184777, "Condition:", "Stato:"),
    (184798, "Normal", "Sano"),
    (184926, "Give: ", "Dai: "), (184933, "None: (Cancel)", "Nessuno (Esci)"), (184948, " (All)", " (max)"),
    (184986, "Base Dmg:", "Danno:"), (184996, "%d+Strength", "%d+Forza"), (185008, "%d+Strength", "%d+Forza"),
    (185020, "Accuracy:", "Mira:"), (185030, "%d+Skill", "%d+Abil."), (185039, "%d+Skill", "%d+Abil."),
    (185048, "Base Damage:", "Danno base:"), (185067, "Quarrel", "Quadr."), (185075, "CrossBow", "Balestra"),
    (185084, "Accuracy:", "Mira:"), (185094, "%d+%s+Skill", "%d+%s+Abil."), (185106, "Quarrel", "Quadr."),
    (185114, "CrossBow", "Balestra"), (185123, "Armor Mod:", "Armatura:"), (185139, "Active Mods:", "Modifiche:"),
    (185152, "Resistances:", "Resistenze:"), (185181, "None", "No"), (185186, "Poisoned ", "Veleno "),
    (185197, "Frosted ", "Gelo "), (185207, "Flaming ", "Fuoco "), (185217, "Steelfired ", "Acciaiof. "),
    (185230, "Enhanced", "Temprato"), (185240, "Enhanced", "Temprato"), (185250, "Bless Type:", "Benedetto:"),
    (185272, "None", "No"), (185309, "Racial Mod:", "Mod. razza:"), (185336, "Dwarf", "Nano"),
    (185342, "Human", "Umano"), (185348, "%s player statistics", "Statistiche di %s"),
    (185369, "Affecting", "Agisce su"), (185379, "Can affect", "Può agire"), (185390, "Amount: %d", "Numero: %d"),
    (185401, "Uses left: %d", "Cariche: %d"), (185415, "Value Rating: %d%", "Valore: %d%"),
    (185433, "Condition: %d%%", "Stato: %d%%"), (185458, "Broken", "Rotto"), (185465, "Repairable", "Riparabile"),
    # combat and 3D world
    (185553, "Object will be pushed.", "L'oggetto sarà spinto."), (185576, "Path is blocked!", "Strada bloccata!"),
    (185593, "Health:", "Salute:"), (185601, "Stamina:", "Vigore:"), (185617, "Strength:", "Forza:"),
    (185772, "Choose a target", "Scegli nemico"), (185788, "Accuracy:", "Mira:"), (185800, "Damage:", "Danno:"),
    (185808, "Choose a target", "Scegli nemico"), (185832, "Accuracy:", "Mira:"), (185844, "Damage:", "Danno:"),
    (185852, "quarrels remaining", "quadrelli rimasti"), (185884, "Damage", "Danno"), (185891, "Accuracy", "Mira"),
    (186638, "Cost: %d Health+Stamina", "Costo: %d Salute+Vigore"), (186662, "Damage: %d", "Danno: %d"),
    (186673, "Health/Stamina:  %d of %d", "Salute/Vigore:  %d di %d"),
    (188247, "Bookmark", "Segnalibro"), (188327, "Health/Stamina", "Salute/Vigore"), (188342, "Rations", "Razioni"),
    (188350, " of ", " di "),
]

# free bytes: the tail of the first banner, the second banner pair
POOL = [(183876, 12), (183956, 20), (183976, 22)]
POOL_EN = {183956: "-> CHEAT CENTRAL <-", 183976: "Enjoy with caution..."}

# Italian text, [(operand file offset, file offset of the English string it points at)]
MOVED = [
    ("Velocità:", [(335480, 185610)]),
    ("Fendente", [(317400, 184962), (346272, 185878)]),
    ("Affondo", [(317373, 184955), (346178, 185871)]),
    ("mancato", [(331360, 185548)]),
    ("Elfo", [(318429, 185332)]),
    ("In uso", [(319045, 185449)]),
]
# operands pointed at another (translated) string: the second banner pair shows the first one
REPOINT = [(267996, 183956, 183868), (268023, 183976, 183888)]

CODE = [
    (0x354B0, "73", "65"),    # mov ax, 's' -> 'e' (several sovereigns)
    (0x354B4, "33c0", "b061"),  # xor ax, ax -> mov al, 'a' (one sovereign)
]


def _set(out, pos, old, new, what):
    cur = bytes(out[pos:pos + len(old)])
    if cur == old:
        out[pos:pos + len(new)] = new
    elif cur[:len(new)] != new:
        raise ValueError("KRONDOR.EXE @%d (%s): unexpected bytes %s" % (pos, what, cur.hex()))


def _space(d, pos, en):
    n = len(en) + 1
    while pos + n < len(d) and d[pos + n] == 0:
        n += 1
    return n


def translate(exe, encode):
    """exe: original KRONDOR.EXE bytes; encode: str -> game bytes (accents into the font slots)."""
    out = bytearray(exe)
    for pos, en, it in TEXT:
        old = en.encode("ascii") + b"\0"
        new = encode(it) + b"\0"
        if exe[pos:pos + len(new)] == new:
            continue  # already translated
        if exe[pos:pos + len(old)] != old:
            raise ValueError("KRONDOR.EXE @%d: %r not found" % (pos, en))
        if len(new) > _space(exe, pos, en):
            raise ValueError("KRONDOR.EXE: %r does not fit in %d bytes" % (it, _space(exe, pos, en)))
        out[pos:pos + max(len(old), len(new))] = new.ljust(len(old), b"\0")
    # pool: the banners still hold their English text in an original file
    for pos, en in POOL_EN.items():
        if out[pos:pos + len(en)] == en.encode("ascii"):
            out[pos:pos + len(en) + 1] = bytes(len(en) + 1)
    chunks = [[p, n] for p, n in POOL]
    for it, refs in MOVED:
        s = encode(it) + b"\0"
        chunk = next((c for c in chunks if c[1] >= len(s)), None)
        if chunk is None:
            raise ValueError("KRONDOR.EXE: no room left for %r" % it)
        out[chunk[0]:chunk[0] + len(s)] = s
        for op, en_pos in refs:
            _set(out, op, struct.pack("<H", en_pos - DGROUP), struct.pack("<H", chunk[0] - DGROUP), it)
        chunk[0] += len(s)
        chunk[1] -= len(s)
    for op, old, new in REPOINT:
        _set(out, op, struct.pack("<H", old - DGROUP), struct.pack("<H", new - DGROUP), "banner")
    for pos, old, new in CODE:
        _set(out, pos, bytes.fromhex(old), bytes.fromhex(new), "code")
    return bytes(out)

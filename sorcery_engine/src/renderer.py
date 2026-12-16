"""
src/renderer.py
ASCII terminal renderer for Sorcery: Contested Realm.

Read-only: never modifies engine state.

Usage::

    from renderer import render_frame
    print(render_frame(state, last_action=action))
"""

from __future__ import annotations

from typing import Optional, TYPE_CHECKING

from models import (
    Card,
    GameState,
    Keyword,
    Position,
    SiteSquare,
    effective_attack,
)

if TYPE_CHECKING:
    from action_types import Action


# ─────────────────────────────── ANSI palette ────────────────────────────────

RESET        = "\033[0m"
GRAY         = "\033[90m"
CYAN         = "\033[36m"
BOLD_CYAN    = "\033[1;36m"
MAGENTA      = "\033[35m"
BOLD_MAGENTA = "\033[1;35m"
YELLOW       = "\033[33m"
BOLD_YELLOW  = "\033[1;33m"
WHITE        = "\033[97m"
DIM          = "\033[2m"


# ─────────────────────────────── geometry ────────────────────────────────────

INNER_W     = 25   # visible characters inside the cell borders (spec: 25 chars)
CELL_W      = INNER_W + 2   # total cell width = 1 border + content + 1 border = 27
ROW_LABEL_W = 4    # e.g. "y=3 "


# ─────────────────────────────── low-level helpers ───────────────────────────

def _c(text: str, color: str) -> str:
    """Wrap *text* in ANSI *color* (always reset after)."""
    return f"{color}{text}{RESET}" if color else text


def _pad(s: str, width: int) -> str:
    """Truncate or left-justify to exactly *width* visible characters."""
    if len(s) >= width:
        return s[:width]
    return s + " " * (width - len(s))


def _abbrev(name: str) -> str:
    """First 3 characters of *name* (no word splitting)."""
    return name[:3]


def _fmt_unit(card: Card, state: GameState, region_suffix: str = "") -> str:
    """
    Format a unit as ``'Aaa X/Y'`` where X = effective attack,
    Y = remaining defence (defence − damage taken).

    An optional *region_suffix* is appended directly (e.g. ``'v'`` for
    underground, ``'~'`` for underwater).
    """
    abbr = _abbrev(card.name)
    atk  = effective_attack(card, state)
    rem  = max(0, (card.defence or 0) - card.damage)
    s    = f"{abbr} {atk}/{rem}"
    return s + region_suffix


def _threshold_tag(site: Card) -> str:
    """
    Return the elemental threshold symbols the site provides, e.g.
    ``'[F]'``, ``'[EW]'``, ``'[A]'`` — or an empty string for neutral sites.
    """
    t   = site.thresholds
    sym = "A" * t.air + "E" * t.earth + "F" * t.fire + "W" * t.water
    return f"[{sym}]" if sym else ""


# ─────────────────────────────── highlight logic ─────────────────────────────

def _highlighted_positions(
    state: GameState,
    action: Optional["Action"],
) -> set[Position]:
    """
    Return the set of board positions involved in *action*.
    These cells will receive a highlighted border in the rendered output.
    """
    if action is None:
        return set()

    positions: set[Position] = set()

    def _add_card(cid: Optional[str]) -> None:
        """Find *cid* on the board and record its position."""
        if not cid:
            return
        for pos, sq in state.board.squares.items():
            if sq is None:
                continue
            if (
                cid in sq.units_on_surface
                or cid in sq.units_underground
                or cid in sq.units_underwater
                or cid in sq.artifacts_on_surface
                or cid in getattr(sq, "auras_on_surface", [])
                or cid == sq.site.instance_id
            ):
                positions.add(pos)

    _add_card(action.source_id)
    _add_card(action.target_id)

    if action.target_position is not None:
        positions.add(action.target_position)
    if action.target_location is not None:
        positions.add(action.target_location.position)

    # USE_RANGED stores the hit target in metadata
    _add_card((action.metadata or {}).get("hit_target_id"))

    return positions


# ─────────────────────────────── cell rendering ──────────────────────────────

def _build_cell(
    sq: Optional[SiteSquare],
    state: GameState,
    highlighted: bool,
) -> list[str]:
    """
    Return exactly 7 lines (strings with embedded ANSI codes) for one grid
    cell.  Total visible width of each line is CELL_W (= INNER_W + 2 borders).

    Line layout
    -----------
    0  top border
    1  site name + elemental threshold tag          ← spec line 1
    2  blank                                        ← spec line 2
    3  units (up to 2, abbreviated)                 ← spec line 3
    4  status flags                                 ← spec line 4
    5  blank                                        ← spec line 5
    6  bottom border
    """
    W = INNER_W

    # ── border characters depend on highlight ───────────────────────────────
    if highlighted:
        bc              = BOLD_YELLOW
        TL, TR          = "╔", "╗"
        BL, BR          = "╚", "╝"
        H_BAR, V_BAR    = "═", "║"
    else:
        bc              = GRAY
        TL, TR          = "┌", "┐"
        BL, BR          = "└", "┘"
        H_BAR, V_BAR    = "─", "│"

    top_border = _c(TL + H_BAR * W + TR, bc)
    bot_border = _c(BL + H_BAR * W + BR, bc)

    def _row(content: str) -> str:
        """Wrap a W-character content string between coloured vertical bars."""
        return _c(V_BAR, bc) + content + _c(V_BAR, bc)

    def _blank() -> str:
        return _row(" " * W)

    # ── void square ─────────────────────────────────────────────────────────
    if sq is None:
        dot_row = _row(_c("·" * W, DIM + GRAY))
        return [top_border, dot_row, dot_row, dot_row, dot_row, dot_row, bot_border]

    # ── line 1: site name + threshold tag ───────────────────────────────────
    owner_color = CYAN if sq.owner == "p1" else MAGENTA
    tag         = _threshold_tag(sq.site)
    if tag:
        name_w    = W - len(tag) - 1    # 1 space before tag
        name_part = _pad(sq.site.name, name_w)
        raw1      = name_part + " " + tag  # exactly W chars
    else:
        raw1      = _pad(sq.site.name, W)
    line1 = _row(_c(raw1, owner_color))

    # ── line 3: units (up to 2) ──────────────────────────────────────────────
    # Collect display items as (text, color); avatars first, then minions/artifacts.
    display_items: list[tuple[str, str]] = []

    # Avatars on this square
    avatars_here = []
    for av_key, avatar in [("p1", state.p1_avatar), ("p2", state.p2_avatar)]:
        if sq.position == avatar.position:
            abbr  = _abbrev(avatar.card.name)
            atk   = effective_attack(avatar.card, state)
            txt   = f"{abbr} {atk}/{avatar.life}@"
            color = BOLD_CYAN if av_key == "p1" else BOLD_MAGENTA
            display_items.append((txt, color))
            avatars_here.append((av_key, avatar))

    # Regular units
    for uid in sq.units_on_surface:
        c = state.get_card(uid)
        if c:
            display_items.append((_fmt_unit(c, state, ""), BOLD_CYAN if c.owner == "p1" else BOLD_MAGENTA))
    for uid in sq.units_underground:
        c = state.get_card(uid)
        if c:
            display_items.append((_fmt_unit(c, state, "v"), BOLD_CYAN if c.owner == "p1" else BOLD_MAGENTA))
    for uid in sq.units_underwater:
        c = state.get_card(uid)
        if c:
            display_items.append((_fmt_unit(c, state, "~"), BOLD_CYAN if c.owner == "p1" else BOLD_MAGENTA))
    # Uncarried surface artifacts
    for aid in sq.artifacts_on_surface:
        c = state.get_card(aid)
        if c and c.bearer_id is None:
            display_items.append((f"({_abbrev(c.name)})", GRAY))
    # Auras on this square
    for aid in getattr(sq, "auras_on_surface", []):
        c = state.get_card(aid)
        if c:
            display_items.append((f"*{_abbrev(c.name)}*", BOLD_YELLOW))

    # Build colored segments, total visible length must equal W
    segs: list[tuple[str, str]] = []
    vis = 0
    for i, (txt, color) in enumerate(display_items[:2]):
        if i > 0:
            segs.append(("  ", ""))
            vis += 2
        segs.append((txt, color))
        vis += len(txt)

    if vis < W:
        segs.append((" " * (W - vis), ""))

    minion_str = "".join(_c(t, col) if col else t for t, col in segs)
    line3 = _row(minion_str)

    # ── line 4: status flags ─────────────────────────────────────────────────
    flags: list[str] = []
    seen:  set[str]  = set()

    def _flag(f: str) -> None:
        if f not in seen:
            seen.add(f)
            flags.append(f)

    # Avatar flags
    for av_key, avatar in avatars_here:
        if avatar.at_deaths_door:
            _flag("DOOR")

    all_uids = sq.units_on_surface + sq.units_underground + sq.units_underwater + getattr(sq, "auras_on_surface", [])
    for uid in all_uids:
        c = state.get_card(uid)
        if not c:
            continue
        if c.tapped:
            _flag("T")
        if c.summoning_sick:
            _flag("S")
        if c.damage > 0:
            _flag(f"-{c.damage}")
        if Keyword.WARD in c.keywords:
            _flag("W")
        if Keyword.AIRBORNE in c.keywords:
            _flag("A")
        if Keyword.BURROWING in c.keywords:
            _flag("B")
        if Keyword.SUBMERGE in c.keywords:
            _flag("Sb")
        if Keyword.LETHAL in c.keywords:
            _flag("L")
        if Keyword.STRIKE_FIRST in c.keywords:
            _flag("SF")
        if Keyword.RANGED in c.keywords:
            rv = c.ranged_value
            _flag(f"R{rv}" if rv > 1 else "R")
        if Keyword.VOIDWALK in c.keywords:
            _flag("Vw")
        if Keyword.STEALTH in c.keywords:
            _flag("St")
        if Keyword.LANCE in c.keywords:
            _flag("Ln")

    flag_str = _pad(" ".join(flags), W)
    line4    = _row(_c(flag_str, GRAY))

    return [top_border, line1, _blank(), line3, line4, _blank(), bot_border]


# ─────────────────────────────── header ──────────────────────────────────────

def _action_desc(state: GameState, action: Optional["Action"]) -> str:
    """Return a one-line human-readable description of *action*."""
    if action is None:
        return "—"

    def _name(cid: Optional[str]) -> str:
        if not cid:
            return "?"
        c = state.get_card(cid)
        if c:
            return c.name
        if state.p1_avatar.card.instance_id == cid:
            return state.p1_avatar.card.name
        if state.p2_avatar.card.instance_id == cid:
            return state.p2_avatar.card.name
        return str(cid)

    at   = action.type.value
    meta = action.metadata or {}

    if at == "move_and_attack":
        unit = _name(action.source_id)
        move_to = meta.get("move_to")
        attack_type = meta.get("attack_type")
        parts = []
        if move_to is not None:
            parts.append(f"moves → {move_to}")
        if attack_type == "unit":
            parts.append(f"attacks {_name(meta.get('attack_target_id'))}")
        elif attack_type == "site":
            parts.append(f"attacks site @ {meta.get('attack_target_position')}")
        return f"{unit} " + ", ".join(parts) if parts else f"{unit} (no-op)"
    if at in ("attack_unit", "attack_avatar"):
        return f"{_name(action.source_id)} attacks {_name(action.target_id)}"
    if at == "attack_site":
        return f"{_name(action.source_id)} attacks site @ {action.target_position}"
    if at == "cast_minion":
        cn     = action.source_card.name if action.source_card else "?"
        region = meta.get("target_region", "surface")
        return f"Cast {cn} → {action.target_position} ({region})"
    if at == "cast_magic":
        cn = action.source_card.name if action.source_card else "?"
        return (
            f"Cast {cn} → {_name(action.target_id)}"
            if action.target_id
            else f"Cast {cn}"
        )
    if at in ("cast_artifact", "cast_aura"):
        cn = action.source_card.name if action.source_card else "?"
        return f"Cast {cn}"
    if at == "play_site":
        cn = action.source_card.name if action.source_card else "?"
        return f"Play site {cn} @ {action.target_position}"
    if at == "defend":
        return f"{_name(action.source_id)} defends"
    if at == "intercept":
        return f"{_name(action.source_id)} intercepts {_name(action.target_id)}"
    if at == "use_ranged":
        direction = meta.get("direction", "?")
        hit       = meta.get("hit_target_id")
        return (
            f"{_name(action.source_id)} ranged {direction} → {_name(hit)}"
            if hit
            else f"{_name(action.source_id)} ranged {direction}"
        )
    if at == "pick_up_artifact":
        return f"{_name(action.source_id)} picks up {_name(action.target_id)}"
    if at == "drop_artifact":
        return f"{_name(action.source_id)} drops {_name(action.target_id)}"
    if at == "pass":
        return "PASS"
    if at == "choose_draw_source":
        return f"Draw from {meta.get('source', '?')}"
    return at


def _render_header(
    state: GameState,
    last_action: Optional["Action"],
) -> list[str]:
    """Return header lines: separator, turn, hand counts, life totals, last action, separator."""
    p1       = state.p1_avatar
    p2       = state.p2_avatar
    p1_door  = _c(" [DOOR]", BOLD_YELLOW) if p1.at_deaths_door else ""
    p2_door  = _c(" [DOOR]", BOLD_YELLOW) if p2.at_deaths_door else ""

    grid_w   = ROW_LABEL_W + 5 * CELL_W   # matches grid line width
    sep      = _c("═" * grid_w, GRAY)

    # line 1: turn / phase / mana / active player
    active_label = (
        _c("P1", BOLD_CYAN)    if state.active_player == "p1"
        else _c("P2", BOLD_MAGENTA)
    )
    turn_line = (
        _c(f" Turn {state.turn:>2}", WHITE)
        + _c(f" [{state.phase.value.upper()}]", GRAY)
        + "   "
        + _c(f"P1 mana:{state.p1_mana}", CYAN)
        + "  "
        + _c(f"P2 mana:{state.p2_mana}", MAGENTA)
        + "   Active: " + active_label
    )

    # line 2: hand counts
    hand_line = (
        "  "
        + _c(f"P1 hand:{len(state.p1_zones.hand)}", CYAN)
        + "    "
        + _c(f"P2 hand:{len(state.p2_zones.hand)}", MAGENTA)
    )

    # line 3: avatar life totals
    life_line = (
        "  "
        + _c(f"P1 {p1.card.name}  {p1.life}/{p1.max_life} hp", CYAN) + p1_door
        + "    "
        + _c(f"P2 {p2.card.name}  {p2.life}/{p2.max_life} hp", MAGENTA) + p2_door
    )

    # line 4: last action
    if last_action is not None:
        ap_str = (
            _c("P1", CYAN) if last_action.player == "p1"
            else _c("P2", MAGENTA)
        ) + " "
    else:
        ap_str = ""
    action_line = "  Last: " + ap_str + _c(_action_desc(state, last_action), WHITE)

    return [sep, turn_line, hand_line, life_line, action_line, sep]

# ─────────────────────────────── avatar bar ──────────────────────────────────

def _render_avatar_bar(avatar, player_id: str, total_width: int) -> str:
    """
    Return a single line showing an avatar's name, HP, and status,
    centred within *total_width* visible characters.
    """
    color     = BOLD_CYAN if player_id == "p1" else BOLD_MAGENTA
    pid_label = "P1" if player_id == "p1" else "P2"
    door_tag  = _c(" [DOOR]", BOLD_YELLOW) if avatar.at_deaths_door else ""

    inner = f" {pid_label} · {avatar.card.name}  {avatar.life}/{avatar.max_life} HP "
    bar_color = BOLD_CYAN if player_id == "p1" else BOLD_MAGENTA

    # Build: ╠══[ inner ]══╣  centred in total_width
    bracket_l = "╠══[ "
    bracket_r = " ]══╣"
    inner_vis  = len(inner)
    brackets   = len(bracket_l) + len(bracket_r)
    pad_total  = max(0, total_width - inner_vis - brackets)
    pad_l      = pad_total // 2
    pad_r      = pad_total - pad_l

    bar = (
        _c("═" * pad_l + bracket_l, bar_color)
        + _c(inner, color)
        + door_tag
        + _c(bracket_r + "═" * pad_r, bar_color)
    )
    return bar


# ─────────────────────────────── grid rendering ──────────────────────────────

def _render_grid(
    state: GameState,
    highlighted: set[Position],
) -> list[str]:
    """Return all lines for the 5×4 board grid (top row = y=3, P2 side)."""
    total_w = ROW_LABEL_W + 5 * CELL_W
    lines: list[str] = []

    # Column labels
    col_hdr = " " * ROW_LABEL_W
    for x in range(5):
        col_hdr += f" x={x} ".center(CELL_W)
    lines.append(_c(col_hdr, GRAY))

    # P2 avatar bar (above P2's rows)
    lines.append(_render_avatar_bar(state.p2_avatar, "p2", total_w))

    for y in range(3, -1, -1):
        # Build 7-line representation for each of the 5 cells in this row
        row_cells = [
            _build_cell(
                state.board.get_square(Position(x, y)),
                state,
                Position(x, y) in highlighted,
            )
            for x in range(5)
        ]

        # Emit one row-line at a time (interleave across columns)
        for li in range(7):
            prefix = _c(f"y={y} ", GRAY) if li == 0 else "    "
            lines.append(prefix + "".join(cell[li] for cell in row_cells))

    # P1 avatar bar (below P1's rows)
    lines.append(_render_avatar_bar(state.p1_avatar, "p1", total_w))

    return lines


# ─────────────────────────────── public API ──────────────────────────────────

def render_frame(
    state: GameState,
    last_action: Optional["Action"] = None,
) -> str:
    """
    Render the complete game state as an ANSI-coloured ASCII string.

    Parameters
    ----------
    state:
        Current game state.  **Never modified.**
    last_action:
        The action that was just executed.  Cells involved in this action
        receive a highlighted yellow border (``╔ ═ ╗ / ║ / ╚ ═ ╝``).
        Pass ``None`` to render without any highlight.

    Returns
    -------
    str
        A multi-line string ready for ``print()``.  Contains ANSI escape
        codes; the layout remains readable if colours are stripped.

    Legend
    ------
    Cell line 1 — site name + elemental threshold: [A]=air [E]=earth
                                                   [F]=fire [W]=water
    Cell line 3 — units: ``Aaa X/Y`` (abbrev · eff.attack / rem.defence)
                  suffix ``v``=underground  ``~``=underwater
                  parens ``(Aaa)``=uncarried artifact
    Cell line 4 — flags: T=tapped  S=summ.sick  W=ward  A=airborne
                         B=burrowing  Sb=submerge  L=lethal  SF=strike-first
                         R[n]=ranged  Vw=voidwalk  St=stealth  Ln=lance
                         -N=N damage taken
    Colours     — P1 cyan / P2 magenta  ·  highlighted border yellow
    """
    highlighted = _highlighted_positions(state, last_action)
    out: list[str] = []
    out.extend(_render_header(state, last_action))
    out.extend(_render_grid(state, highlighted))
    return "\n".join(out)

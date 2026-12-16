
### 1.3 Combat Mechanics
- **Status:** DEBT IDENTIFIED (Immediate execution)
- **Findings:** Combat declarations (attackers/defenders) and damage steps are implemented accurately, including Strike First, lethal checks, and defense windows. However, similar to spells, `ATTACK_UNIT` is dispatched to the Storyline but combat resolves synchronously right after. The system lacks a true "pause" to allow the non-active player to intercept or respond to the attack declaration before damage is dealt.

### 1.4 Effects Engine
- **Status:** DEBT IDENTIFIED (Interrupts missing)
- **Findings:** The Storyline queue is purely FIFO right now. The rulebook strictly specifies that new triggered events should "interrupt" the Storyline (LIFO behavior for new triggers). Additionally, simultaneous triggers do not order inactive player first then active player as dictated by the rulebook.

### 1.5 State-Based Actions
- **Status:** DEBT IDENTIFIED (Ad-hoc checking)
- **Findings:** `check_minion_deaths` and `check_win_conditions` are state-based actions. Currently, they are called manually at the end of combat functions and damage helpers. They are not checked systematically within the Storyline resolution loop. State-based actions must evaluate continuously between event resolutions to fully comply with standard card game engine architectures.

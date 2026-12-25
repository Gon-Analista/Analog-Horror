class_name EntityWits
extends RefCounted
## What La Visita learns during the night (host only), and how it gets
## round someone who is waiting for it with the camcorder up (Entity
## Mode.FLANK). It does not cheat: it works from how it last SAW them
## standing (where, facing where, camcorder up), from the hum of a running
## camcorder close by, and from having heard a flash go off.
##   wariness  how likely it is to see through someone waiting for it: some
##             from the start, more with each flash that burns it. Never
##             certain: sometimes it still comes head on.
##   trust     the way of coming at them that got it burned, it uses less
##   hides     finding people in hiding places, it looks into more of them
## Everything is forgotten with the night.

const NO_CELL := Vector3i(-1, -1, -1)

var entity: Entity
## Dev/tests: false, it always comes head on, as it did before it learned.
var cunning := true
## Flashes that have burned it tonight, and what it was doing (Mode -> times).
var burns := 0
var burned_in := {}
## Hiding places it has found someone in, by HideSpot.Kind.
var hides := {}
## Cells the last route() crosses in view of the one it goes round.
var exposed_steps := 0
var _looks := {}     # Player -> {eye, fwd, up, at}: how it last saw them
var _spent := {}     # Player -> clock at which their flash is ready again
var _cost := {}      # cell -> extra cost, for route()
var _cost_for := []  # [eye, fwd] _cost was worked out for


func _init(p_entity: Entity) -> void:
	entity = p_entity


func wariness() -> float:
	return minf(Tuning.WARY_MAX, Tuning.WARY_BASE + Tuning.WARY_PER_BURN * burns)


func burned(mode: int) -> void:
	burns += 1
	burned_in[mode] = int(burned_in.get(mode, 0)) + 1


## 1 for a way of hunting that never got it burned, less each time it did.
func trust(mode: int) -> float:
	if not cunning:
		return 1.0
	return 1.0 / (1.0 + Tuning.WARY_DISTRUST * float(burned_in.get(mode, 0)))


## Seconds it dares to stand staring at someone (`base` until it is burned).
func stare(base: float) -> float:
	if not cunning:
		return base
	return maxf(minf(base, Tuning.WARY_STARE_MIN), base - Tuning.WARY_STARE_CUT * burns)


func found_hiding(kind: int) -> void:
	hides[kind] = int(hides.get(kind, 0)) + 1


## How many hiding places it looks into in a search.
func hides_to_check() -> int:
	var found := 0
	for k: int in hides:
		found += int(hides[k])
	return mini(4, 2 + found)


# --- what it knows of them ---------------------------------------------------------

## It has `p` in sight: how they stand.
func saw(p: Player) -> void:
	var view := entity._view_of(p)
	_looks[p] = {"eye": view.origin, "fwd": -view.basis.z, "up": p.camcorder.filming, "at": entity._clock}


## `p` is out of its sight, `steps` away: close by it hears their camcorder
## running, or stop.
func listen(p: Player, steps: int) -> void:
	if _looks.has(p) and steps <= Tuning.HEAR_CAMCORDER:
		_looks[p].up = p.camcorder.filming
		if p.camcorder.filming:
			_looks[p].at = entity._clock


## It heard `p`'s flash go off: for a moment they have nothing.
func flash_spent(p: Player) -> void:
	_spent[p] = entity._clock + (Tuning.FLASH_COOLDOWN if Net.is_solo() else Tuning.FLASH_COOLDOWN_COOP)


func has_flash(p: Player) -> bool:
	return entity._clock >= float(_spent.get(p, -1.0))


## As far as it knows, `p` has the camcorder up, flash ready, pointed at `at`.
func aims_at(p: Player, at: Vector3) -> bool:
	var look: Dictionary = _looks.get(p, {})
	if look.is_empty() or not look.up or entity._clock - float(look.at) > Tuning.WARY_MEMORY or not has_flash(p):
		return false
	var to := at - (look.eye as Vector3)
	return absf(to.y) < Level.FLOOR_H and _in_cone(look.fwd, to) and to.length() < Tuning.FLASH_RANGE + 2.0


## As it last saw them (just now), `p` is looking towards `at`, camcorder or not.
func faces(p: Player, at: Vector3) -> bool:
	var look: Dictionary = _looks.get(p, {})
	return not look.is_empty() and entity._clock - float(look.at) < 1.0 and _in_cone(look.fwd, at - (look.eye as Vector3))


## `p` is waiting for it: aiming at where it is, or at where the way it is
## going comes into their view.
func awaits(p: Player, path: Array[Vector3i]) -> bool:
	if in_line(p, entity.global_position):
		return aims_at(p, entity.global_position)
	var at := entry(p, path)
	return at >= 0 and aims_at(p, entity.level.center(path[at]))


## The first step of `path` in `p`'s line of sight (-1: none).
func entry(p: Player, path: Array[Vector3i]) -> int:
	for i in path.size():
		if in_line(p, entity.level.center(path[i])):
			return i
	return -1


## Nothing between where `p` was last seen (whichever way they face) and its
## body standing at `at`.
func in_line(p: Player, at: Vector3) -> bool:
	return _looks.has(p) and _open(_looks[p].eye, at)


func distance_from(p: Player) -> float:
	return entity.global_position.distance_to((_looks[p].eye as Vector3) + Vector3.DOWN * 1.5) if _looks.has(p) else INF


# --- getting round them -------------------------------------------------------------

## The nearest cell to it out of `p`'s line of sight, not towards them
## (NO_CELL: none near enough).
func cover(p: Player) -> Vector3i:
	if not _looks.has(p):
		return NO_CELL
	var level := entity.level
	var here := level.nearest_walkable(level.cell_of(entity.global_position))
	var eye: Vector3 = _looks[p].eye
	var mine := Vector2(eye.x - level.center(here).x, eye.z - level.center(here).z).length()
	var dist := level.layout.distances(here)
	var best := NO_CELL
	var best_score := INF
	for c: Vector3i in dist:
		var n := int(dist[c])
		if n > Tuning.FLANK_COVER_STEPS or c.y != here.y or level.char_at(c) == "D":
			continue
		var at := level.center(c)
		var off := Vector2(eye.x - at.x, eye.z - at.z).length()
		if off < mine - 1.5 or off < Tuning.FLANK_COVER_KEEP or _open(eye, at):
			continue
		var score := n - off * 0.2
		if score < best_score:
			best_score = score
			best = c
	return best


## A way from `from` to `to` that keeps out of where `p` is looking,
## however long. `exposed_steps`: how much of it does not.
func route(p: Player, from: Vector3i, to: Vector3i) -> Array[Vector3i]:
	_work_out_cost(p)
	var path := entity.level.layout.path_costed(from, to, _cost)
	exposed_steps = 0
	for c in path:
		if int(_cost.get(c, 0)) >= Tuning.FLANK_SEEN_COST and c != to:
			exposed_steps += 1
	return path


func _work_out_cost(p: Player) -> void:
	var look: Dictionary = _looks.get(p, {})
	if look.is_empty():
		_cost = {}
		_cost_for = []
		return
	var eye: Vector3 = look.eye
	var fwd: Vector3 = look.fwd
	if _cost_for.size() == 2 and eye.distance_to(_cost_for[0]) < 0.5 and fwd.dot(_cost_for[1]) > 0.95:
		return
	_cost_for = [eye, fwd]
	_cost = {}
	var level := entity.level
	for c: Vector3i in level.layout.distances(level.nearest_walkable(level.cell_of(eye))):
		var at := level.center(c)
		if at.distance_to(eye) > Tuning.FLASH_RANGE + 2.0 or absf(at.y + 1.5 - eye.y) > 1.5:
			continue
		if _in_cone(fwd, at + Vector3.UP * 1.2 - eye) and _open(eye, at):
			_cost[c] = Tuning.FLANK_SEEN_COST


func _in_cone(fwd: Vector3, to: Vector3) -> bool:
	return Vector2(fwd.x, fwd.z).normalized().dot(Vector2(to.x, to.z).normalized()) > Tuning.WARY_CONE


func _open(eye: Vector3, at: Vector3) -> bool:
	var space := entity.get_world_3d().direct_space_state
	return entity._clear(space, eye, at + Vector3.UP * 1.0) or entity._clear(space, eye, at + Vector3.UP * Entity.EYE)

class_name Tuning
extends RefCounted
## Feel and balance numbers of the prototype, in one place so they are not
## scattered through the logic (dev_guidelines §4).

# Physics layers (bit values).
const LAYER_WORLD := 1
const LAYER_PLAYER := 2
const LAYER_INTERACT := 4
## The boards nailed across doorways (you crouch under) and the footprint
## of the furniture: bodies bump into them, but eyes, cameras and flashes
## go through (between the boards, under a table, past a dress form). What
## of a piece of furniture blocks a look is on LAYER_WORLD.
const LAYER_BOARDS := 8
## Loose things on the floor (Clutter): they collide with the house and each
## other only; bodies walk through them, looks pass them.
const LAYER_PROPS := 16

# Player
const WALK_SPEED := 2.6
const SPRINT_SPEED := 4.2
const FILM_SPEED := 1.7
const CROUCH_SPEED := 1.3
const STAND_HEIGHT := 1.55
const CROUCH_HEIGHT := 0.9       # passes under the boarded doorways (boards from 1.0 m)
const CROUCH_EYE := 0.7
const JUMP_VELOCITY := 3.4       # a little hop (a step, a doorstep)
const ACCEL := 18.0
const DECEL := 22.0
const MOUSE_SENS := 0.0022
const FOV := 75.0
const FILM_FOV := 52.0
const ZOOM_MAX := 3.0             # the camcorder's lens, all the way in: this many times closer
const ZOOM_STEP := 0.2           # of its whole travel, per notch of the wheel
const ZOOM_TIME := 0.45          # seconds the motor takes from one end to the other
const ZOOM_WHEEL_REST := 0.2     # after letting go of the wheel's button, its notches do nothing for this long
const INTERACT_RANGE := 2.0
const SEAT_FOV := 22.0            # sat watching the TV, the view narrows onto it
const SEAT_EYE := 1.0             # eye height sat on the sofa
const READ_RANGE := 2.5          # walking further closes the broadcast

# Camcorder
const CAMCORDER_RAISE_TIME := 0.22
const BATTERY_DRAIN := 2.8       # % per second while filming (a full battery: ~36 s)
const BATTERY_PICKUP := 45.0     # % restored by a battery
const ROOMS_PER_BATTERY := 5     # one more battery in the house for every this many rooms
const FILM_RANGE := 22.0         # metres at which the camcorder still sees it
const FLASH_RANGE := 12.0        # metres the camcorder's flash reaches
const FLASH_SLACK := 1.3         # the flash lights a bit beyond the frame
const DOOR_CHANCE := 0.75         # doorways that get a door
const TRANSOM_CHANCE := 0.85     # of those, with a broken window over them (the entity goes through it)
const DOOR_OPEN_CHANCE := 0.45   # doors that start open
const FLASH_BLIND_TIME := 2.2    # a friend's flash in your eyes: white for this long
const ENTITY_SONG := false        # its music box tune near it (off for now: user 2026-10-26; the code stays)
# Its soot (EntitySoot): an aura only the camcorder sees, and marks on the floor.
## The marks on the floor are seen with the naked eye too: the one trace it
## leaves in the real world, like the bodies (a proposal: false keeps them
## for the camcorder only).
const SOOT_NAKED_EYE := true
const SOOT_SETTLE := 1.4          # a print shows this long after it passed (where it was, not where it is)...
const SOOT_LIFE := 50.0           # ...and is gone after this long
const SOOT_MARKS := 56            # prints on the floor at once (the oldest go first)
const SOOT_STEP := 0.62           # one footprint every this many metres walking...
const SOOT_HAND_STEP := 0.8       # ...one handprint on all fours
const SOOT_AURA := 128            # smoke puffs alive at once around it
const VOICE_THROW_CHANCE := 0.0   # its voice coming from another room (off: it was confusing)
const HIDDEN_VOICE_RAW := 22      # hidden, a voice this loud (mic RMS x1000) gives you away; quieter does not
const PEEK_TIME := 2.0           # found hiding: it shows its face this long before it takes you
const AMBUSH_TIME := 14.0        # a director's ambush waits this long at most
const CAMP_MAX := 24.0           # lying in wait more than this lately: it goes looking instead
const RAGE_SNIFF_EVERY := 7.0    # enraged: it goes to sniff around somebody this often
const RAGE_HEARING := 1.5        # enraged: it hears this much further
const FLASH_COST := 20.0         # % of battery per flash
const FLASH_COST_COOP := 30.0    # ...in company (several camcorders between you)
const FLASH_COOLDOWN := 3.0      # seconds to recharge between flashes
const FLASH_COOLDOWN_COOP := 6.0 # ...in company
const FLASH_IMMUNE := 1.5        # after a flash, another one does nothing for this long
const FLASH_IMMUNE_PER_FRIEND := 4.0  # ...plus this per other player alive (no chain-flashing)
const FLASH_STAGGER := 1.2       # enraged, a flash only stuns it this long
const FLEE_TIME := 6.0           # it runs from the flash at most this long...
const FLEE_SPEED_MULT := 3.6     # ...on all fours, very fast...
const RECOVER_MIN := 6.0         # ...then lies low, silent, this long before it comes back
const RECOVER_MAX := 12.0
# Flashed, it comes apart and is put far away (user 2026-12-13: it came back
# right by you: 8-15 steps / 7 m, gone 4-8 s, then round the nearest corner)
const COMEBACK_STEPS_MIN := 14    # this many steps from the nearest of you at least...
const COMEBACK_STEPS_MAX := 24    # ...and at most...
const COMEBACK_STRAIGHT := 11.0   # ...and this far in a straight line
const COMEBACK_GONE_MIN := 10.0   # gone this long before it comes back...
const COMEBACK_GONE_MAX := 16.0
const COMEBACK_CROWD_MULT := 0.7  # ...(this much sooner with 4 of you)
const COMEBACK_NEAR := 6.0        # coming back it waits no nearer than this to anyone
const GALLOP_SPEED_MULT := 1.35  # (on all fours: only fleeing the flash now)
const CHASE_MIN_SPEED := 3.25     # ...but never slower than this (a little faster than you walk; 3.0 until 2026-12-23)
const CHASE_SPEED_MULT := 1.9    # chasing you it runs, upright (faster than filming, slower than sprinting; 1.75 until 2026-12-11)

# Entity
const ENTITY_SPEED := 1.35         # (1.25 until 2026-12-23)
const ENTITY_SPEED_PER_TAPE := 0.3
const ENTITY_UNSEEN_MULT := 1.6  # nobody even looks its way
const ENTITY_WAKE_TIME := 120.0  # the alert cuts in by itself after this
const TV_DISTURB_AT := 2.5       # seconds watching the show before it starts going wrong
const TV_DISTURB_TIME := 6.0     # ...and how long it takes to go wrong before the alert
const ALERT_GRACE := 20.0        # time to read the alert before it wakes (if you keep reading)
const ENTITY_KILL_RANGE := 0.95
const WAKE_GRACE := 10.0         # after it wakes (far from everyone): this long without a sound
const FLICKER_RANGE := 6.0       # lamps start failing this close to it
const FLASHLIGHT_FAIL_RANGE := 4.0
const STATIC_RANGE := 9.0        # viewfinder interference

# Solo (playing alone is harder: nobody films it while you search)
const SOLO_BATTERY_MULT := 0.5   # drain multiplier: twice the battery life
const SOLO_ENTITY_SPEED_MULT := 0.9
const SOLO_PICKUP_RADIUS := 1.4  # E picks up what you stand next to, without aiming

# Entity behaviour
const FOLLOW_FAR := 6.0          # following: catches up from further than this...
const FOLLOW_STRIKE := 2.2       # ...and lunges from closer than this
const LONE_RANGE := 7.0          # nobody else this close: "alone"

# Entity senses: it only knows where you are if it sees or hears you
const SIGHT_DARK := 6.0          # metres it sees you with your flashlight off...
const SIGHT_LIGHT := 14.0        # ...and on (it sees the light)
const SIGHT_CROUCH_MULT := 0.6   # crouched, you are harder to make out
const SIGHT_CONE := 0.34         # cos of half its field of view (~140 degrees)...
const SIGHT_FEEL := 2.5          # ...but this close it notices you from any side
const TABLE_SIGHT := 2.5         # under a table, it sees you from this close (or by your light)
const HEAR_RUN := 11.0           # steps through the house (along corridors, not through walls)
const HEAR_WALK := 4.5
const HEAR_CROUCH := 1.2
const HEAR_VOICE := 9.0          # talking (proximity voice)
const NOISE_PICKUP := 7.0        # taking a tape or a battery
const NOISE_CAMERA := 4.0        # dropping or picking up the camcorder
const MEMORY := 12.0             # seconds a clue stays worth following
const LOSE_AFTER := 2.5          # out of its sight this long, the chase becomes a search
const SEARCH_TIME := 25.0
const WANDER_SPEED_MULT := 0.75
const SEARCH_SPEED_MULT := 0.85
const DIRECTOR_PATIENCE := 9.0  # seconds without it near anyone before the director steps in...
const DIRECTOR_PATIENCE_MIN := 5.0  # ...down to this with the last tapes
const CORNER_PATIENCE := 7.0
# Letting them breathe (Director.menace, Entity Mode.RETREAT, user 2026-12-22):
# after a while on top of the team it goes away for real, silent, to the far
# end of the house, and leaves only traces.
const MENACE_FULL := 30.0        # this many seconds near someone (a chase counts double) and it retreats
const MENACE_STEPS := 8          # "near": within this many steps through the house
const MENACE_EASE := 0.15        # far from everyone, it goes down this much a second
const RETREAT_MIN := 30.0        # it stays away this long, from when it gets there...
const RETREAT_MAX := 45.0
const RETREAT_BOLD_MULT := 0.65  # ...(this much of it with the last tapes)
const RETREAT_WALK_MAX := 40.0   # getting there takes this long at most
const RETREAT_KEEP_OFF := 9      # someone comes this near (steps) its lair: it moves on
const RETREAT_CORNERED := 4.0    # ...but walked in on, this close and in sight, it hunts again
const TRACE_FIRST := 7.0         # meanwhile: the first trace after this long...
const TRACE_MIN := 9.0           # ...and then one every this long
const TRACE_MAX := 15.0
const HIDE_MIN_DIST := 3.5       # it never sets up to wait closer than this to anyone
const CEILING_WALK_CHANCE := 0.3 # each stretch it roams, the chance it does it on the ceiling     # lying in wait this long with nobody coming: it moves closer
const FOUND_OUT_STARE := 2.0     # caught on camera lying in wait: it stares this long, then shrieks...
const SCREAMER_TIME := 1.9       # taken: its face at your lens this long (as long as its sound, caught.wav)
const FOUND_OUT_DUCK := 0.6      # ...or, if it has learned, this long, and back out of sight
# Its wits (EntityWits, Mode.FLANK, user 2026-12-23): it learns that you
# wait for it with the camcorder up, stops short of your view and comes
# another way. It must stay fair: never certain, never for ever, and always
# a scream and a moment before it runs at you.
const WARY_BASE := 0.7           # the chance it sees through you waiting for it, before any flash...
const WARY_PER_BURN := 0.1       # ...this much more for each flash that burned it...
const WARY_MAX := 0.9            # ...up to this (it always might come head on)
const WARY_CONE := 0.62          # cos of half the width it takes your camcorder to cover (~52 degrees)
const WARY_MEMORY := 10.0        # it trusts how it last saw you standing this long
const WARY_DISTRUST := 0.5       # each flash while hunting in one way: it hunts that way this much less
const WARY_STARE_CUT := 0.3      # each flash: it stares at you (found out, at your door) this much less...
const WARY_STARE_MIN := 1.1      # ...down to this
const HEAR_CAMCORDER := 8        # steps at which it hears a camcorder running
const HEAR_FLASH := 14           # ...and a flash going off
const FLANK_TOO_NEAR := 4.5      # in your picture this close, it comes anyway
const FLANK_FOUND_NEAR := 2.5    # ...(found behind its corner, it is out of it in a step: this close)
const FLANK_MAX := 2             # turns away from you this often in one hunt, then it comes
const FLANK_COMMIT := 8.0        # it decided to come: it does not think again for this long
const FLANK_COOLDOWN := 10.0     # ...nor after going round you
const FLANK_COVER_STEPS := 6     # it hides within this many steps...
const FLANK_COVER_KEEP := 1.6    # ...no nearer to you than this...
const FLANK_COVER_TIME := 2.5    # ...taking this long at most
const FLANK_HOLD_MIN := 0.6      # still there this long...
const FLANK_HOLD_MAX := 1.4
const FLANK_DECOY := 0.5         # ...sometimes with a giggle (you know it is up to something)
const FLANK_SPEED_MULT := 1.5    # round you at this pace, its steps low but there to be heard...
const FLANK_MIN_SPEED := 2.6
const FLANK_STEPS_MAX := 34      # ...by a way no longer than this
const FLANK_SEEN_COST := 40      # (what a step in your picture costs it: how far round it will go instead)
const FLANK_STRIKE := 5.0        # this close with you looking elsewhere, it comes out...
const FLANK_TELL := 0.6          # ...screaming on the spot this long before it runs...
const FLANK_TELL_NEAR := 1.4     # ...up to this long if it came out right by you
const FLANK_WAIT_MIN := 2.0      # no other way: quite still this long, then a trap
const FLANK_WAIT_MAX := 4.0
const FLANK_AWAY := 4.0          # hidden, it stays hidden this long at least (user 2026-12-25: it turned back at once)
const FLANK_SLIPS := 3           # seen again meanwhile this often, it loses patience (if you are near; FLANK_FACED_NEAR)
const FLANK_FACED := 0.8         # you see it coming (no camcorder up): it hides and goes round this likely...
const FLANK_FACED_NEAR := 2.8    # ...unless it is this close
const POUNCE_RANGE := 3.2        # lying in wait, it jumps out at you this close, looking elsewhere...
const POUNCE_FACED := 1.8        # ...or this close, looking at it...
const POUNCE_TELL := 0.6         # ...with a scream, this long before it runs
const HIDE_FROM_NOISE := 0.85    # hearing someone, it lies in wait for them this likely (or goes to look)
const DIRECTOR_AMBUSH := 0.75    # the director's nudge is an ambush this likely (or a vague hint)
const DIRECTOR_AMBUSH_AGAIN := 0.5  # ...and after a search or an ambush that came to nothing
const FLANK_TIME := 30.0         # all of it, at most
const FACE_TIME := 0.6            # on camera, just before it strikes, the picture clears and its face is seen, this long...
const FACE_REACH := 7.0          # ...from no further than this...
const FACE_BEND := 2.6           # ...(nearer than this it bends down, its face level with yours)...
const FACE_COOLDOWN := 4.0       # ...and not again before this
const FACE_STATIC := 0.1         # how much of the interference is left meanwhile
const FURY_TIME := 8.0           # ...and comes for you this long...
const FURY_SPEED_MULT := 1.35    # ...this much faster
const BURST_TIME := 1.5          # and the first moments of that charge...
const BURST_SPEED_MULT := 2.4    # ...far faster still, to catch you off guard
# Shut in a room with one way out (Entity Mode.CORNER):
const CORNER_REACH := 9          # it notices from this many steps from that doorway...
const CORNER_CLUE_AGE := 3.0     # ...seeing them, or chasing them this fresh...
const CORNER_PEEK := 0.8         # ...leans in peering this long...
const CORNER_STARE := 2.0        # ...its neck growing and smiling until here, then the lunge (BURST)
const CORNER_COOLDOWN := 25.0    # not again before this
# Hunting with its neck (Entity Mode.NECK, user 2026-12-11): not knowing
# where anyone is, it stands still and, without a sound, lets its neck out;
# the head goes along the ceiling and through doorways, rooms away, looking
# about. This is how it looks for you most of the time.
const NECK_FIRST := 15.0         # not before this after waking...
const NECK_COOLDOWN_MIN := 18.0  # ...then again every this long (7-12 was too often, 45-75 hardly ever: user 2026-12-13, 12-25)...
const NECK_COOLDOWN_MAX := 30.0
const NECK_MOVE_ON := 6.0        # (and only this far from where it last did it)
const NECK_CHANCE := 0.85        # ...this likely (wandering, searching, investigating)
const NECK_HUNT := 0.6           # hidden from someone it cannot get round: its head goes to look this likely...
const NECK_HUNT_EARLY := 12.0    # ...even this long before it would again
const NECK_ROOMS := 2            # at most this many rooms beyond its own...
const NECK_MIN_STEPS := 5        # ...this many cells away at least...
const NECK_MAX_STEPS := 16       # ...and at most
const NECK_SPEED := 2.3          # m/s the head goes out...
const NECK_DOOR_PAUSE := 0.5     # ...stopping to look round each doorway...
const NECK_LINGER := 2.2         # ...looking about at the end this long...
const NECK_BACK_SPEED := 4.0     # ...and back, faster
const NECK_SIGHT_MULT := 0.6     # its head sees this much less far than it does (never from right across the house)
const NECK_LUNGE_SPEED := 4.5    # its head finds you: it comes down at your face (m/s)...
const NECK_LUNGE_GAP := 0.9      # ...to this far in front of it...
const NECK_LUNGE_MAX := 2.5      # ...(at most this long getting there)...
const NECK_STARE := 1.2          # ...and stays there quite still this long from when you see it, grinning at you...
const NECK_UNSEEN_MAX := 5.0     # ...(looking away from it: at most this long, counted from when it found you)...
const NECK_NAKED_EYE := true     # ...seen without the camcorder too, only then and only by you (false: camcorder only)
const NECK_SNAP_SPEED := 22.0    # ...the neck whips back into it (m/s)...
const NECK_CHARGE_SPEED := 6.0   # ...and it comes from its body at you, grinning, this fast (its top speed; sprint is 4.2)...
const NECK_CHARGE_TIME := 6.0    # ...for this long at most (then a furious chase)
const STALK_SPEED_MULT := 2.6    # stealth: silent and fast up behind you...
const STALK_DISTANCE := 0.9      # ...this far behind your back...
const STALK_REACTION := 0.35     # ...turn round and see it: this long, then it has you...
const STALK_LIMIT := 5.0         # ...don't turn round: it has you anyway after this

# The building's own frights (Frights, user 2026-12-24): rare, with calm in
# between, so that the entity's still count.
const FRIGHT_FIRST_MIN := 60.0   # none before this much of the night (it varies: never on cue)...
const FRIGHT_FIRST_MAX := 170.0
const FRIGHT_REST_MIN := 100.0   # ...then this long without another after each...
const FRIGHT_REST_MAX := 210.0
const FRIGHT_CHANCE := 0.5       # ...and then, going by a place where the next can happen, this likely
const FRIGHT_PATIENCE := 40.0    # nobody goes by a place for that kind in this long: another kind
const FRIGHT_MAX := 5            # in a night at most...
const FRIGHT_MAX_KIND := 2       # ...and of one kind
const FRIGHT_ENTITY_NEAR := 9.0  # none with the entity this close (or hunting)...
const FRIGHT_SETTLE := 25.0      # ...nor for this long after
const FRIGHT_STEAM := 3.6        # a burst pipe blows this long
const WINDOW_OPEN_CHANCE := 0.3  # windows someone left open (those can slam)

# Voice
const VOICE_LURE_TIME := 1.5     # it goes for whoever spoke in the last seconds...
const VOICE_LURE_MULT := 0.55    # ...as if they were this much closer

# Run
const TAPES_DEFAULT := 5         # the host picks 5-12 in the lobby (HouseGenerator)
const TV_CORRUPT_AT := 3         # tapes taken when the notice comes back with a false rule
const RAGE_HOLD := 1.2           # with all the tapes taken, filming only holds it this long
const RAGE_SPEED_MULT := 1.2     # ...and then it comes a little faster
const BLACKOUT_AT := 2           # tapes taken when the power goes (all but the exit's lamp)
const CAMCORDER_COOLDOWN := 0.35
## One camcorder per two players (true) or one each (false, for now: the
## user wants everyone to have one in co-op while the game is tested).
const SCARCE_CAMERAS := false  # after lowering the camcorder, before it can go up again

# "La Visita es un jugador" (versus): one player controls it (EntityPilot).
# Balance: in a straight line the crew outruns it (4.2 against a 3.5 s
# burst of 4.8 and a lunge); it wins by stealth, the ceiling, dead ends and
# doors; the flash and hiding are the crew's answers.
const PILOT_WALK := 2.3
const PILOT_SNEAK := 1.1          # C, crouched: silent steps, under the boards (and the breath on your neck)
const PILOT_SPRINT := 4.6         # SHIFT, running: fast, loud steps, but no scream (that is the charge)...
const PILOT_STAMINA := 3.5        # ...for this many seconds...
const PILOT_STAMINA_REGEN := 0.45 # ...back at this much a second (~8 s empty to full)
const PILOT_SPEED_PER_TAPE := 0.03  # each tape taken: this much faster (fraction)
const PILOT_CEILING_SPEED := 2.0
const PILOT_CLIMB_TIME := 0.6     # up to (or down from) the ceiling, not moving
const PILOT_CEILING_COOLDOWN := 0.8
const PILOT_CHARGE_TIME := 1.3    # the attack: a screaming charge, this long...
const PILOT_CHARGE_SPEED := 5.4   # ...this fast (it steers with the view)...
const PILOT_ATTACK_COOLDOWN := 3.0  # ...then this long before the next
const PILOT_GRAB_RANGE := 1.6     # ...and whoever is this close in front at the end is taken
const PILOT_DROP_RANGE := 1.5     # dropping from the ceiling onto someone below
const PILOT_MISS_TIME := 1.3      # a missed grab: this long slowed...
const PILOT_MISS_SLOW := 0.3      # ...to this
const PILOT_AFTER_MEAL := 1.5     # after a catch: this long slowed (on top of the catch itself)
const PILOT_STUN := 2.5           # the flash: blinded and crawling this long...
const PILOT_STUN_ENRAGED := 1.2
const PILOT_STUN_SLOW := 0.35
const PILOT_FLASH_IMMUNE := 8.0   # ...then the next flashes do nothing for this long
const PILOT_SENSE_COOLDOWN := 35.0  # Q: it feels where everyone is...
const PILOT_SENSE_TIME := 3.0       # ...for this long (the hidden only if they talk)
const PILOT_SENSE_RANGE := 22.0
const PILOT_SCREAM_COOLDOWN := 8.0  # its shriek when it breaks into a run
const PILOT_SEARCH_RANGE := 2.2
const PILOT_SEARCH_COOLDOWN := 2.5
const PILOT_EYE := 1.85
const PILOT_SNEAK_EYE := 0.85
const PILOT_FOV := 85.0
const PILOT_FOG := 0.14           # its sight fades into red past ~6 m (it saw too much)
const PILOT_HEAR_RUN := 14.0      # it hears (a red ring, through walls) running this far...
const PILOT_HEAR_VOICE := 12.0    # ...talking...
const PILOT_HEAR_SOUND := 18.0    # ...and things (tapes, doors, flashes, camcorders)

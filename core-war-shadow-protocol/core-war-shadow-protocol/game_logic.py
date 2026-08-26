from config import (
    FIXED_CORE,
    POLICE_CORRECT,
    POLICE_WRONG,
    THIEF_ESCAPE,
    ROLE_POLICE,
    ROLE_THIEF,
    WIN_CORE,
)


def calculate_round(roles, votes):
    deltas = {}
    results = {}

    thieves = [int(uid) for uid, role in roles.items() if role == ROLE_THIEF]
    police = [int(uid) for uid, role in roles.items() if role == ROLE_POLICE]

    # Fixed role rewards.
    for uid, role in roles.items():
        if role in FIXED_CORE:
            deltas[int(uid)] = FIXED_CORE[role]

    # Each police officer is calculated independently.
    for police_id in police:
        target = votes.get(str(police_id))

        if target is None:
            results[police_id] = "timeout"
            deltas[police_id] = deltas.get(police_id, 0) + POLICE_WRONG

            # The missed thief reward is the direct +8 counterpart
            # of the police officer's -8 penalty.
            for thief_id in thieves:
                deltas[thief_id] = deltas.get(thief_id, 0) + THIEF_ESCAPE

        elif target in thieves:
            results[police_id] = "correct"
            deltas[police_id] = deltas.get(police_id, 0) + POLICE_CORRECT

            # A correctly caught thief receives no +8.
            for thief_id in thieves:
                deltas.setdefault(thief_id, 0)

        else:
            results[police_id] = "wrong"
            deltas[police_id] = deltas.get(police_id, 0) + POLICE_WRONG

            for thief_id in thieves:
                deltas[thief_id] = deltas.get(thief_id, 0) + THIEF_ESCAPE

    return deltas, results, thieves, police


def apply_deltas(scores, deltas):
    for uid, delta in deltas.items():
        scores[str(uid)] = int(scores.get(str(uid), 0)) + int(delta)


def find_winners(scores, active_ids):
    reached = [
        uid for uid in active_ids
        if int(scores.get(str(uid), 0)) >= WIN_CORE
    ]

    if not reached:
        return []

    highest = max(int(scores[str(uid)]) for uid in reached)
    return [uid for uid in reached if int(scores[str(uid)]) == highest]

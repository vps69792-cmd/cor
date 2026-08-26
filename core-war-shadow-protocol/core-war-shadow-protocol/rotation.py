import random
from collections import defaultdict

from config import ROLES


def start_new_cycle_if_needed(history, active_ids):
    # A six-round cycle is complete only when every active player has
    # received all six roles once.
    if all(len(history.get(str(uid), [])) >= 6 for uid in active_ids):
        for uid in active_ids:
            history[str(uid)] = []


def generate_roles(active_ids, mode, history, previous_partners):
    if mode not in (6, 12) or len(active_ids) != mode:
        raise ValueError("Invalid mode/player count.")

    start_new_cycle_if_needed(history, active_ids)

    # Never repeat a role before a player's six-role cycle is complete.
    if mode == 6:
        candidates = []
        for _ in range(500):
            ids = active_ids[:]
            random.shuffle(ids)
            roles = ROLES[:]
            random.shuffle(roles)
            assignment = {str(uid): role for uid, role in zip(ids, roles)}
            if all(
                role not in history.get(str(uid), [])
                for uid, role in assignment.items()
            ):
                return assignment
        raise RuntimeError("Could not generate a valid six-player rotation.")

    # Mode 12: two players per role, with the same-role pair randomized.
    best = None
    best_penalty = 10**9

    for _ in range(1000):
        ids = active_ids[:]
        random.shuffle(ids)
        role_pool = [role for role in ROLES for _ in range(2)]
        random.shuffle(role_pool)

        assignment = {str(uid): role for uid, role in zip(ids, role_pool)}

        if any(
            role in history.get(str(uid), [])
            for uid, role in assignment.items()
        ):
            continue

        groups = defaultdict(list)
        for uid, role in assignment.items():
            groups[role].append(int(uid))

        penalty = 0
        for uid, role in assignment.items():
            old_partners = set(previous_partners.get(str(uid), []))
            penalty += len(old_partners.intersection(groups[role]))

        if penalty < best_penalty:
            best_penalty = penalty
            best = assignment

        if penalty == 0:
            break

    if best is None:
        raise RuntimeError("Could not generate a valid twelve-player rotation.")

    return best


def update_history(history, assignment):
    for uid, role in assignment.items():
        history.setdefault(str(uid), []).append(role)


def update_previous_partners(previous_partners, assignment):
    groups = defaultdict(list)
    for uid, role in assignment.items():
        groups[role].append(int(uid))

    for uid, role in assignment.items():
        previous_partners[str(uid)] = [
            x for x in groups[role] if x != int(uid)
        ]

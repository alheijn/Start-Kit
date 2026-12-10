"""
pyExecutor.py - Python Executor using a Temporal Dependency Graph (Assignment 1, Exercise 2).

Main ideas from the lecture slides:
1. Temporal Dependency Graph (TPG): each grid cell keeps a queue of robot IDs
   in the planned visiting order.
2. Tick-level execution in next_command() (slides 20, 69):
   - Pop robots from their old cell once they actually finish moving.
   - Let rotations (CR/CCR) run immediately since they stay in place.
   - For forward moves (FW), only send GO if the robot is at the front of the
     target cell's queue (and not delayed), otherwise STOP.
3. Short-window staging and state prediction in process_new_plan() (slides 19, 25, 69):
   - Stage only a short prefix matching one planning interval so robots stay flexible.
   - Simulate that window from actual system_states (accounting for delay.inDelay)
     to trim staged_actions in-place and predict accurate end states for the planner.
"""
from collections import defaultdict, deque
import MAPF


class pyExecutor:
    def __init__(self):
        self.env = None
        self.moves = (1, 0, -1, 0)     # 0: E (+1), 1: S (+cols), 2: W (-1), 3: N (-cols) (slide 18)
        self.window_size = 1           # how many actions fit in one planning interval
        self.tpg = defaultdict(deque)  # cell -> queue of robot IDs in planned visiting order (slide 26)
        self.prev_locations = []       # last observed actual location per robot
        self.predicted_states = []     # predicted end state per robot for the next planning call (slide 19)

    def initialize(self, preprocess_time_limit: int):
        cols = self.env.cols
        self.moves = (1, cols, -1, -cols)

        # Stage only as many actions as fit in one planning interval (slides 20, 22, 69)
        action_ms = max(1, self.env.action_time * self.env.max_counter)
        self.window_size = max(1, (self.env.min_planner_communication_time // action_ms) + 1)

        self.tpg = defaultdict(deque)
        self.prev_locations = [-1] * self.env.num_of_agents
        self.predicted_states = []

    def _sync_tpg(self):
        """
        Update the TPG whenever a robot finishes moving to a new cell in system_states.
        """
        sys_states = self.env.system_states
        for i in range(self.env.num_of_agents):
            prev_loc = self.prev_locations[i]
            curr_loc = sys_states[i].location
            if prev_loc != curr_loc:
                q = self.tpg.get(prev_loc)
                if q and q[0] == i:
                    q.popleft()
                self.prev_locations[i] = curr_loc

    def process_new_plan(self, sync_time_limit: int, plan, staged_actions) -> list:
        """
        Stage a short prefix of the new plan (modifying staged_actions in-place to keep
        the prefix rule valid, slide 25) and return predicted end states (slides 19, 69).
        """
        n = self.env.num_of_agents
        moves = self.moves
        sys_states = self.env.system_states
        FW, CR, CCR = MAPF.Action.FW, MAPF.Action.CR, MAPF.Action.CCR

        # 1. Initialize TPG on the first call, or clear moves that finished on the last tick
        if not self.predicted_states:
            self.tpg = defaultdict(deque)
            self.prev_locations = [sys_states[i].location for i in range(n)]
            self.predicted_states = [
                MAPF.State(sys_states[i].location, sys_states[i].timestep, sys_states[i].orientation)
                for i in range(n)
            ]
            for i in range(n):
                self.tpg[self.prev_locations[i]].append(i)
        else:
            self._sync_tpg()

        # 2. Append up to window_size non-wait actions from the new plan and add their visits to TPG
        pred_loc = [s.location for s in self.predicted_states]
        pred_ori = [s.orientation for s in self.predicted_states]
        plan_actions = plan.actions

        if len(plan_actions) > 0:
            steps = min(len(plan_actions[0]), self.window_size)
            for t in range(steps):
                for i in range(n):
                    if t >= len(plan_actions[i]):
                        continue
                    act = plan_actions[i][t]
                    if act == FW:
                        pred_loc[i] += moves[pred_ori[i]]
                        self.tpg[pred_loc[i]].append(i)
                        staged_actions[i].append(act)
                    elif act == CR:
                        pred_ori[i] = (pred_ori[i] + 1) % 4
                        staged_actions[i].append(act)
                    elif act == CCR:
                        pred_ori[i] = (pred_ori[i] + 3) % 4
                        staged_actions[i].append(act)
                    # skip W and NA so we don't stage unnecessary waits

        # 3. Simulate window_size steps from actual system_states to trim staged_actions,
        #    rebuild a clean TPG, and predict end states for the next plan (slides 19, 23, 69)
        curr_loc = [sys_states[i].location for i in range(n)]
        curr_ori = [sys_states[i].orientation for i in range(n)]
        in_delay = [sys_states[i].delay.inDelay for i in range(n)]
        in_progress = [sys_states[i].counter.count > 0 for i in range(n)]

        action_idx = [0] * n
        new_tpg = defaultdict(deque)
        for i in range(n):
            new_tpg[curr_loc[i]].append(i)

        for t in range(self.window_size):
            prev_step_loc = curr_loc[:]
            for i in range(n):
                # If a robot is currently delayed (and not mid-action), pause it on step 0 (slides 22-23, 69)
                if t == 0 and self.window_size > 1 and in_delay[i] and not in_progress[i]:
                    continue
                if action_idx[i] >= len(staged_actions[i]):
                    continue

                act = staged_actions[i][action_idx[i]]
                if act == FW:
                    nxt = curr_loc[i] + moves[curr_ori[i]]
                    q = self.tpg.get(nxt)
                    if not q or q[0] == i:
                        curr_loc[i] = nxt
                        action_idx[i] += 1
                elif act == CR:
                    curr_ori[i] = (curr_ori[i] + 1) % 4
                    action_idx[i] += 1
                elif act == CCR:
                    curr_ori[i] = (curr_ori[i] + 3) % 4
                    action_idx[i] += 1

            # Release old cells in TPG for robots that advanced in this simulated step
            for i in range(n):
                if curr_loc[i] != prev_step_loc[i]:
                    q = self.tpg.get(prev_step_loc[i])
                    if q and q[0] == i:
                        q.popleft()
                    new_tpg[curr_loc[i]].append(i)

        # 4. Trim staged_actions in-place to the simulated prefix and save new TPG/predictions (slide 25)
        for i in range(n):
            if action_idx[i] < len(staged_actions[i]):
                del staged_actions[i][action_idx[i]:]

        self.tpg = new_tpg
        self.predicted_states = [MAPF.State(curr_loc[i], -1, curr_ori[i]) for i in range(n)]
        return self.predicted_states

    def next_command(self, exec_time_limit: int) -> list:
        """
        Called every execution tick (must stay under actionMoveTimeLimit, slides 20, 24, 69).
        Returns GO or STOP per robot based on the TPG visiting order.
        """
        self._sync_tpg()

        n = self.env.num_of_agents
        sys_states = self.env.system_states
        staged_actions = self.env.staged_actions
        moves = self.moves
        FW = MAPF.Action.FW
        GO, STOP = MAPF.ExecutionCommand.GO, MAPF.ExecutionCommand.STOP

        commands = [STOP] * n
        for i in range(n):
            if len(staged_actions[i]) == 0:
                continue

            # Rotations happen in place, so they are always safe
            if staged_actions[i][0] != FW:
                commands[i] = GO
            else:
                s = sys_states[i]
                if s.delay.inDelay:
                    continue
                # Only enter the next cell when it is this robot's turn in the TPG (slides 26, 69)
                nxt = s.location + moves[s.orientation]
                q = self.tpg.get(nxt)
                if not q or q[0] == i:
                    commands[i] = GO

        return commands
